# Launcher script
import os, sys

# Change to the site directory
site_dir = os.path.join(os.path.dirname(__file__), 'МОЙ САЙТ')
os.chdir(site_dir)
sys.path.insert(0, site_dir)

from app import app, db

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=5000, debug=False)
