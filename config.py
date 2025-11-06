# config.py
SECRET_KEY = 'your_secret_key_here'  # Change this to a random secret key
SQLALCHEMY_DATABASE_URI = 'mysql+pymysql://root:your_password@localhost/pfo'  # Update with your MySQL credentials and DB name
SQLALCHEMY_TRACK_MODIFICATIONS = False