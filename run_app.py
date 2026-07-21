import webview
import threading
import time
import sys
import os

# Добавляем путь к папке с сайтом
sys.path.append(os.path.join(os.path.dirname(__file__), 'МОЙ САЙТ'))
from app import app, db

def run_flask():
    with app.app_context():
        db.create_all()
    app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)

if __name__ == '__main__':
    # Запускаем Flask в фоне
    flask_thread = threading.Thread(target=run_flask)
    flask_thread.daemon = True
    flask_thread.start()

    time.sleep(1)

    # Создаем окно приложения
    webview.create_window(
        'KoK - Читалка комиксов',
        'http://127.0.0.1:5000',
        width=1200,
        height=800,
        background_color='#0a0a0a'
    )
    
    webview.start()
