import os, sys

# Переходим в папку с сайтом
site_dir = os.path.join(os.path.dirname(__file__), 'МОЙ САЙТ')
os.chdir(site_dir)
sys.path.insert(0, site_dir)

from app import app as application

if __name__ == '__main__':
    application.run()
