from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import os
import sys
import secrets
from datetime import datetime

# Определение базовой директории до использования
basedir = os.path.abspath(os.path.dirname(__file__))

def resource_path(relative_path):
    """ Получает абсолютный путь к ресурсам """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', secrets.token_hex(16))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'comics.db')
app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'uploads')

# Создаем папку uploads, если её нет
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Модели базы данных
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    avatar_path = db.Column(db.String(200), default='default_avatar.png')
    banner_path = db.Column(db.String(200), default='default_banner.png')
    bio = db.Column(db.String(500), default='')
    is_verified = db.Column(db.Boolean, default=False)
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)
    chat_bg_path = db.Column(db.String(200), default='')

    def is_online(self):
        if not self.last_seen:
            return False
        return (datetime.utcnow() - self.last_seen).total_seconds() < 300 # Онлайн, если был активен последние 5 минут

class Follow(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    follower_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    followed_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    recipient_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    content = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sender = db.relationship('User', foreign_keys=[sender_id], backref='sent_messages')
    recipient = db.relationship('User', foreign_keys=[recipient_id], backref='received_messages')

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    image_path = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    author = db.relationship('User', backref=db.backref('posts', lazy=True))
    likes = db.relationship('PostLike', backref='post', lazy=True)

class PostLike(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'))

class PostComment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'))
    user = db.relationship('User', backref='post_comments')
    post = db.relationship('Post', backref=db.backref('comments', lazy=True))

class PostRepost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    comic_id = db.Column(db.Integer, db.ForeignKey('comic.id'), nullable=True)
    content = db.Column(db.Text, default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='reposts')
    comic = db.relationship('Comic')

class Comic(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    genre = db.Column(db.String(50))
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    cover_path = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    author = db.relationship('User', backref=db.backref('comics', lazy=True))
    likes = db.relationship('Like', backref='comic', lazy=True)
    comments = db.relationship('Comment', backref='comic', lazy=True)
    pages = db.relationship('Page', backref='comic', lazy=True, order_by="Page.page_number")

class Page(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    comic_id = db.Column(db.Integer, db.ForeignKey('comic.id'), nullable=False)
    image_path = db.Column(db.String(200), nullable=False)
    page_number = db.Column(db.Integer, nullable=False)

class Like(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    comic_id = db.Column(db.Integer, db.ForeignKey('comic.id'))

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    comic_id = db.Column(db.Integer, db.ForeignKey('comic.id'))
    user = db.relationship('User', backref='comments')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Маршруты
@app.route('/')
def index():
    query = request.args.get('query')
    if query:
        comics = Comic.query.filter(Comic.title.contains(query)).all()
        authors = User.query.filter(User.username.contains(query)).all()
    else:
        comics = Comic.query.all()
        authors = []
    
    # Общая статистика
    stats = {
        'total_comics': Comic.query.count(),
        'total_users': User.query.count(),
        'total_likes': Like.query.count()
    }
    
    return render_template('index.html', comics=comics, authors=authors, query=query, stats=stats)

@app.route('/user/<username>')
def profile(username):
    user = User.query.filter_by(username=username).first_or_404()
    user_comics = Comic.query.filter_by(author_id=user.id).all()
    
    # Личная статистика
    total_likes = 0
    for comic in user_comics:
        total_likes += len(comic.likes)
    
    followers_count = Follow.query.filter_by(followed_id=user.id).count()
    is_following = False
    if current_user.is_authenticated:
        is_following = Follow.query.filter_by(follower_id=current_user.id, followed_id=user.id).first() is not None

    user_stats = {
        'comics_count': len(user_comics),
        'total_likes_received': total_likes,
        'comments_count': Comment.query.filter_by(user_id=user.id).count(),
        'followers_count': followers_count,
        'is_following': is_following
    }
    
    return render_template('profile.html', user=user, comics=user_comics, stats=user_stats)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if User.query.filter_by(username=username).first():
            flash('Имя пользователя уже занято')
            return redirect(url_for('register'))
        if User.query.filter_by(email=email).first():
            flash('Эта почта уже зарегистрирована')
            return redirect(url_for('register'))
            
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, email=email, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('index'))
        flash('Неверный логин или пароль')
    return render_template('login.html')

@app.route('/delete_comic/<int:comic_id>', methods=['POST'])
@login_required
def delete_comic(comic_id):
    comic = Comic.query.get_or_404(comic_id)
    if comic.author_id != current_user.id:
        flash('Вы не можете удалить чужой комикс')
        return redirect(url_for('index'))
    
    # Удаляем файлы страниц
    for page in comic.pages:
        try:
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], page.image_path))
        except:
            pass
        db.session.delete(page)
    
    # Удаляем обложку
    try:
        os.remove(os.path.join(app.config['UPLOAD_FOLDER'], comic.cover_path))
    except:
        pass
    
    # Удаляем лайки и комментарии
    Like.query.filter_by(comic_id=comic.id).delete()
    Comment.query.filter_by(comic_id=comic.id).delete()
    
    db.session.delete(comic)
    db.session.commit()
    return redirect(url_for('profile', username=current_user.username))

@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        title = request.form.get('title')
        genre = request.form.get('genre')
        cover = request.files.get('cover')
        pages = request.files.getlist('pages')
        
        if cover:
            cover_filename = "cover_" + cover.filename
            cover.save(os.path.join(app.config['UPLOAD_FOLDER'], cover_filename))
            
            new_comic = Comic(title=title, genre=genre, author_id=current_user.id, cover_path=cover_filename)
            db.session.add(new_comic)
            db.session.flush() # Получаем ID нового комикса
            
            for i, page_file in enumerate(pages):
                if page_file.filename != '':
                    page_filename = f"page_{new_comic.id}_{i}_{page_file.filename}"
                    page_file.save(os.path.join(app.config['UPLOAD_FOLDER'], page_filename))
                    new_page = Page(comic_id=new_comic.id, image_path=page_filename, page_number=i+1)
                    db.session.add(new_page)
            
            db.session.commit()
            return redirect(url_for('index'))
    return render_template('upload.html')

@app.before_request
def before_request():
    if current_user.is_authenticated:
        current_user.last_seen = datetime.utcnow()
        db.session.commit()

@app.route('/follow/<username>')
@login_required
def follow(username):
    user_to_follow = User.query.filter_by(username=username).first_or_404()
    if user_to_follow == current_user:
        flash('Вы не можете подписаться на самого себя')
        return redirect(url_for('profile', username=username))
    
    follow = Follow.query.filter_by(follower_id=current_user.id, followed_id=user_to_follow.id).first()
    if follow:
        db.session.delete(follow)
    else:
        new_follow = Follow(follower_id=current_user.id, followed_id=user_to_follow.id)
        db.session.add(new_follow)
    
    db.session.commit()
    
    # Проверка на галочку (например, если больше 5 подписчиков)
    followers_count = Follow.query.filter_by(followed_id=user_to_follow.id).count()
    if followers_count >= 5:
        user_to_follow.is_verified = True
    else:
        user_to_follow.is_verified = False
    db.session.commit()
    
    return redirect(url_for('profile', username=username))

@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        bio = request.form.get('bio')
        avatar = request.files.get('avatar')
        banner = request.files.get('banner')
        chat_bg = request.files.get('chat_bg')

        current_user.bio = bio

        if avatar and avatar.filename != '':
            avatar_filename = f"avatar_{current_user.id}_{avatar.filename}"
            avatar.save(os.path.join(app.config['UPLOAD_FOLDER'], avatar_filename))
            current_user.avatar_path = avatar_filename

        if banner and banner.filename != '':
            banner_filename = f"banner_{current_user.id}_{banner.filename}"
            banner.save(os.path.join(app.config['UPLOAD_FOLDER'], banner_filename))
            current_user.banner_path = banner_filename

        if chat_bg and chat_bg.filename != '':
            chat_bg_filename = f"chatbg_{current_user.id}_{chat_bg.filename}"
            chat_bg.save(os.path.join(app.config['UPLOAD_FOLDER'], chat_bg_filename))
            current_user.chat_bg_path = chat_bg_filename

        db.session.commit()
        flash('Профиль обновлен!')
        return redirect(url_for('profile', username=current_user.username))
    return render_template('settings.html')

@app.route('/feed')
@login_required
def feed():
    # Получаем ID тех, на кого подписан текущий пользователь
    followed_ids = [f.followed_id for f in Follow.query.filter_by(follower_id=current_user.id).all()]
    # Добавляем самого себя, чтобы видеть свои посты
    followed_ids.append(current_user.id)
    
    posts = Post.query.filter(Post.author_id.in_(followed_ids)).order_by(Post.created_at.desc()).all()
    return render_template('feed.html', posts=posts)

@app.route('/create_post', methods=['POST'])
@login_required
def create_post():
    content = request.form.get('content')
    image = request.files.get('image')
    
    image_filename = None
    if image and image.filename != '':
        image_filename = f"post_{current_user.id}_{datetime.utcnow().timestamp()}_{image.filename}"
        image.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))
    
    new_post = Post(content=content, image_path=image_filename, author_id=current_user.id)
    db.session.add(new_post)
    db.session.commit()
    return redirect(request.referrer or url_for('feed'))

@app.route('/api/messages/<username>')
@login_required
def get_messages_api(username):
    recipient = User.query.filter_by(username=username).first_or_404()
    messages = Message.query.filter(
        ((Message.sender_id == current_user.id) & (Message.recipient_id == recipient.id)) |
        ((Message.sender_id == recipient.id) & (Message.recipient_id == current_user.id))
    ).order_by(Message.created_at.asc()).all()
    
    # Помечаем как прочитанные
    unread = Message.query.filter_by(sender_id=recipient.id, recipient_id=current_user.id, is_read=False).all()
    for m in unread: m.is_read = True
    db.session.commit()

    return {"messages": [{
        "content": m.content, 
        "sent": m.sender_id == current_user.id, 
        "time": m.created_at.strftime('%H:%M')
    } for m in messages]}

@app.route('/messages')
@login_required
def messages():
    chat_with = request.args.get('chat_with')
    active_chat = None
    chat_messages = []
    
    if chat_with:
        active_chat = User.query.filter_by(username=chat_with).first()
        if active_chat:
            # Помечаем как прочитанные
            unread = Message.query.filter_by(sender_id=active_chat.id, recipient_id=current_user.id, is_read=False).all()
            for m in unread: m.is_read = True
            db.session.commit()
            
            chat_messages = Message.query.filter(
                ((Message.sender_id == current_user.id) & (Message.recipient_id == active_chat.id)) |
                ((Message.sender_id == active_chat.id) & (Message.recipient_id == current_user.id))
            ).order_by(Message.created_at.asc()).all()

    # Список всех пользователей для сайдбара
    users = User.query.filter(User.id != current_user.id).all()
    return render_template('messages.html', users=users, active_chat=active_chat, chat_messages=chat_messages)

@app.route('/chat/<username>', methods=['GET', 'POST'])
@login_required
def chat(username):
    recipient = User.query.filter_by(username=username).first_or_404()
    
    # Помечаем сообщения как прочитанные при открытии чата
    unread_messages = Message.query.filter_by(sender_id=recipient.id, recipient_id=current_user.id, is_read=False).all()
    for msg in unread_messages:
        msg.is_read = True
    db.session.commit()

    if request.method == 'POST':
        content = request.form.get('content')
        if content:
            msg = Message(sender_id=current_user.id, recipient_id=recipient.id, content=content)
            db.session.add(msg)
            db.session.commit()
            return redirect(url_for('chat', username=username))
    
    messages = Message.query.filter(
        ((Message.sender_id == current_user.id) & (Message.recipient_id == recipient.id)) |
        ((Message.sender_id == recipient.id) & (Message.recipient_id == current_user.id))
    ).order_by(Message.created_at.asc()).all()
    
    return render_template('chat.html', recipient=recipient, messages=messages)

# ===== API для ленты (JSON) =====

@app.route('/api/like_post/<int:post_id>', methods=['POST'])
@login_required
def api_like_post(post_id):
    like = PostLike.query.filter_by(user_id=current_user.id, post_id=post_id).first()
    liked = False
    if like:
        db.session.delete(like)
    else:
        new_like = PostLike(user_id=current_user.id, post_id=post_id)
        db.session.add(new_like)
        liked = True
    db.session.commit()
    count = PostLike.query.filter_by(post_id=post_id).count()
    return {'liked': liked, 'count': count}

@app.route('/api/comments/<int:post_id>')
def api_get_comments(post_id):
    post = Post.query.get_or_404(post_id)
    comments = PostComment.query.filter_by(post_id=post_id).order_by(PostComment.created_at.asc()).all()
    return {'comments': [{
        'id': c.id,
        'content': c.content,
        'author': c.user.username,
        'author_avatar': c.user.avatar_path,
        'author_id': c.user.id,
        'is_verified': c.user.is_verified,
        'time': c.created_at.strftime('%d.%m.%Y %H:%M'),
    } for c in comments]}

@app.route('/api/comment_post/<int:post_id>', methods=['POST'])
@login_required
def api_comment_post(post_id):
    content = request.form.get('content', '').strip()
    if not content:
        return {'error': 'Комментарий не может быть пустым'}, 400
    post = Post.query.get_or_404(post_id)
    comment = PostComment(content=content, user_id=current_user.id, post_id=post_id)
    db.session.add(comment)
    db.session.commit()
    return {
        'id': comment.id,
        'content': comment.content,
        'author': current_user.username,
        'author_avatar': current_user.avatar_path,
        'author_id': current_user.id,
        'is_verified': current_user.is_verified,
        'time': comment.created_at.strftime('%d.%m.%Y %H:%M'),
    }

@app.route('/repost', methods=['POST'])
@login_required
def repost():
    comic_id = request.form.get('comic_id', type=int)
    content = request.form.get('content', '').strip()
    repost = PostRepost(user_id=current_user.id, comic_id=comic_id, content=content)
    db.session.add(repost)
    db.session.commit()
    return redirect(url_for('feed'))

@app.route('/api/feed')
@login_required
def api_feed():
    page = request.args.get('page', 1, type=int)
    per_page = 10
    followed_ids = [f.followed_id for f in Follow.query.filter_by(follower_id=current_user.id).all()]
    followed_ids.append(current_user.id)
    
    posts = Post.query.filter(Post.author_id.in_(followed_ids)).order_by(Post.created_at.desc()).offset((page-1)*per_page).limit(per_page).all()
    
    return {'posts': [{
        'id': p.id,
        'content': p.content,
        'image_path': p.image_path,
        'created_at': p.created_at.strftime('%d.%m.%Y %H:%M'),
        'author': p.author.username,
        'author_avatar': p.author.avatar_path,
        'author_id': p.author.id,
        'is_verified': p.author.is_verified,
        'likes_count': len(p.likes),
        'comments_count': PostComment.query.filter_by(post_id=p.id).count(),
        'liked_by_me': bool(PostLike.query.filter_by(user_id=current_user.id, post_id=p.id).first()),
    } for p in posts], 'page': page, 'has_more': len(posts) == per_page}

@app.route('/like_post/<int:post_id>')
@login_required
def like_post(post_id):
    like = PostLike.query.filter_by(user_id=current_user.id, post_id=post_id).first()
    if like:
        db.session.delete(like)
    else:
        new_like = PostLike(user_id=current_user.id, post_id=post_id)
        db.session.add(new_like)
    db.session.commit()
    return redirect(request.referrer or url_for('feed'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/like/<int:comic_id>')
@login_required
def like_comic(comic_id):
    like = Like.query.filter_by(user_id=current_user.id, comic_id=comic_id).first()
    if like:
        db.session.delete(like)
    else:
        new_like = Like(user_id=current_user.id, comic_id=comic_id)
        db.session.add(new_like)
    db.session.commit()
    return redirect(request.referrer or url_for('index'))

@app.route('/comment/<int:comic_id>', methods=['POST'])
@login_required
def add_comment(comic_id):
    content = request.form.get('content')
    if content:
        new_comment = Comment(content=content, user_id=current_user.id, comic_id=comic_id)
        db.session.add(new_comment)
        db.session.commit()
    return redirect(url_for('reader', comic_id=comic_id))

@app.route('/reader/<int:comic_id>')
def reader(comic_id):
    comic = Comic.query.get_or_404(comic_id)
    return render_template('reader.html', comic=comic)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.context_processor
def inject_unread_count():
    if current_user.is_authenticated:
        count = Message.query.filter_by(recipient_id=current_user.id, is_read=False).count()
        return dict(unread_count=count)
    return dict(unread_count=0)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=False, host='0.0.0.0')
