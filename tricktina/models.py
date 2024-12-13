from . import db, login_manager
from flask_login import UserMixin
from sqlalchemy import DateTime
import datetime

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(user_id)

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.String(255), primary_key=True)
    name = db.Column(db.String(100), nullable=True)
    email = db.Column(db.String(100), nullable=False, unique=True)
    profile_pic = db.Column(db.String(200), nullable=True)
    last_login = db.Column(DateTime, default=datetime.datetime.utcnow)
    role = db.Column(db.String(50), default='user')  # 'admin' or 'user'
    auth_type = db.Column(db.String(20), nullable=False, default='google')
    attempts = db.relationship('Attempt', backref='user', lazy=True)

class DailyWord(db.Model):
    __tablename__ = 'daily_words'
    id = db.Column(db.Integer, primary_key=True)
    word = db.Column(db.String(100), nullable=False)
    banned_words = db.Column(db.String(200), nullable=True)
    date = db.Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    winner_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=True)
    winning_time = db.Column(DateTime, nullable=True)
    max_attempts = db.Column(db.Integer, nullable=False, default=10)
    attempts = db.relationship('Attempt', backref='daily_word', lazy=True)
    winner = db.relationship('User', foreign_keys=[winner_id])

class Attempt(db.Model):
    __tablename__ = 'attempts'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    daily_word_id = db.Column(db.Integer, db.ForeignKey('daily_words.id'), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    response = db.Column(db.Text, nullable=False)
    is_winner = db.Column(db.Boolean, default=False)
    mode = db.Column(db.String(20), default='normal')  # 'normal' or 'cheeky'
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    
class MagicLink(db.Model):
    __tablename__ = 'magic_links'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    token = db.Column(db.String(64), nullable=False, unique=True)
    expiry = db.Column(DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)