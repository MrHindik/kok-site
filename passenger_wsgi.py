import os
import sys

# Переходим в папку с сайтом
site_dir = os.path.join(os.path.dirname(__file__), 'МОЙ САЙТ')
os.chdir(site_dir)
sys.path.insert(0, site_dir)

from app import app as application

# Для Passenger нужно переопределить путь к uploads на сервере
import app as app_module

# Создаём папку uploads, если её нет
if not os.path.exists(app_module.app.config['UPLOAD_FOLDER']):
    os.makedirs(app_module.app.config['UPLOAD_FOLDER'])

# Создаём БД при первом запуске
with app_module.app.app_context():
    app_module.db.create_all()
