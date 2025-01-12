import os
from datetime import timedelta

def get_database_url():
    url = os.environ.get('DATABASE_URL')
    if url and url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY')
    SQLALCHEMY_DATABASE_URI = get_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID')
    GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET')

    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', True)
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER')
    
    # Session configurations
    PERMANENT_SESSION_LIFETIME = timedelta(days=365)  # Keep sessions for a year
    REMEMBER_COOKIE_DURATION = timedelta(days=365)    # Keep remember cookie for a year
    REMEMBER_COOKIE_SECURE = True                     # Only send cookie over HTTPS
    REMEMBER_COOKIE_HTTPONLY = True                   # Prevent JavaScript access to cookie
    SESSION_COOKIE_SECURE = True                      # Only send session cookie over HTTPS
    SESSION_COOKIE_HTTPONLY = True                    # Prevent JavaScript access to session cooki