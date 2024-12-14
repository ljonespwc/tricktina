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
    created_games = db.relationship('Game', backref='creator', lazy=True, foreign_keys='Game.creator_id')
    game_sessions = db.relationship('GameSession', backref='player', lazy=True)
    
class MagicLink(db.Model):
    __tablename__ = 'magic_links'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    token = db.Column(db.String(64), nullable=False, unique=True)
    expiry = db.Column(DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)

class Subject(db.Model):
    __tablename__ = 'subjects'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    games = db.relationship('Game', backref='subject', lazy=True)

class Game(db.Model):
    __tablename__ = 'games'
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    creator_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    max_attempts = db.Column(db.Integer, nullable=False, default=10)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    categories = db.relationship('Category', backref='game', lazy=True)
    game_sessions = db.relationship('GameSession', backref='game', lazy=True)
    share_code = db.Column(db.String(20), unique=True, nullable=True)

class Category(db.Model):
    __tablename__ = 'categories'
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey('games.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    answer = db.Column(db.String(100), nullable=False)
    order = db.Column(db.Integer, nullable=False)  # 1-5 for the 5 categories
    attempts = db.relationship('CategoryAttempt', backref='category', lazy=True)

class GameSession(db.Model):
    __tablename__ = 'game_sessions'
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey('games.id'), nullable=False)
    user_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    total_points = db.Column(db.Integer, default=0)
    completed = db.Column(db.Boolean, default=False)
    started_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    completed_at = db.Column(DateTime, nullable=True)
    attempts = db.relationship('CategoryAttempt', backref='session', lazy=True)

class CategoryAttempt(db.Model):
    __tablename__ = 'category_attempts'
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('game_sessions.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False)  # 'easy', 'medium', 'hard'
    guess = db.Column(db.Text, nullable=False)
    clue = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, default=False)
    points_earned = db.Column(db.Integer, default=0)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)