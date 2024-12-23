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
    role = db.Column(db.String(50), default='user')
    auth_type = db.Column(db.String(20), nullable=False, default='google')
    created_games = db.relationship('Game', backref='creator', lazy=True, foreign_keys='Game.creator_id')
    game_sessions = db.relationship('GameSession', backref='player', lazy=True)
    
    @property
    def completed_games_count(self):
        """Get count of completed games for this user"""
        return GameSession.query.filter_by(
            user_id=self.id,
            completed=True
        ).count()
    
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
    max_attempts = db.Column(db.Integer, nullable=False, default=10)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    games = db.relationship('Game', backref='subject', lazy=True)

class Game(db.Model):
    __tablename__ = 'games'
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    creator_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    categories = db.relationship('Category', backref='game', lazy=True)
    game_sessions = db.relationship('GameSession', backref='game', lazy=True)
    share_code = db.Column(db.String(20), nullable=True)  # Remove unique=True
    share_type = db.Column(db.String(20), nullable=False, default='private')
    original_game_id = db.Column(db.Integer, db.ForeignKey('games.id'), nullable=True)
    shared_games = db.relationship('Game', backref=db.backref('original_game', remote_side=[id]), lazy=True)
    difficulty = db.Column(db.String(10), nullable=False, default='medium')

    __table_args__ = (
        db.UniqueConstraint('share_code', 'creator_id', name='uq_games_share_code_creator'),
        db.CheckConstraint(
            difficulty.in_(['easy', 'medium', 'hard']), 
            name='valid_difficulty'
        ),
    )
    
    @property
    def difficulty_config(self):
        """Get difficulty-specific configuration"""
        configs = {
            'easy': {
                'point_deduction': 10,
                'multiplier': 0.8
            },
            'medium': {
                'point_deduction': 20,
                'multiplier': 1.0
            },
            'hard': {
                'point_deduction': 30,
                'multiplier': 1.5
            }
        }
        return configs.get(self.difficulty, configs['medium'])

class Category(db.Model):
    __tablename__ = 'categories'
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey('games.id'), nullable=False)
    name = db.Column(db.String(500), nullable=False)
    question = db.Column(db.String(500), nullable=False)
    answer = db.Column(db.String(500), nullable=False)
    answer_choices = db.Column(db.JSON, nullable=False)
    order = db.Column(db.Integer, nullable=False)
    attempts = db.relationship('CategoryAttempt', backref='category', lazy=True)
    
    __table_args__ = (
        db.UniqueConstraint('game_id', 'order', name='unique_category_order'),
    )

class GameSession(db.Model):
    __tablename__ = 'game_sessions'
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey('games.id'), nullable=False)
    user_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    total_points = db.Column(db.Integer, default=0)
    completed = db.Column(db.Boolean, default=False, index=True)
    started_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    completed_at = db.Column(DateTime, nullable=True)
    attempts = db.relationship('CategoryAttempt', backref='session', lazy=True)
    
    __table_args__ = (
        db.Index('idx_game_user', game_id, user_id),
    )

class CategoryAttempt(db.Model):
    __tablename__ = 'category_attempts'
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('game_sessions.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=False)
    selected_answer = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, default=False)
    points_earned = db.Column(db.Integer, default=0)
    attempt_number = db.Column(db.Integer, nullable=False)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    
    __table_args__ = (
        db.Index('idx_session_category', session_id, category_id),
        db.CheckConstraint('attempt_number >= 1 AND attempt_number <= 6', name='valid_attempt_number'),
    )

    @property
    def points_deducted(self):
        """Calculate points deducted for this attempt"""
        if self.is_correct:
            return 0
        
        game = self.category.game
        return (self.attempt_number - 1) * game.difficulty_config['point_deduction']

    @property
    def remaining_attempts(self):
        """Calculate remaining attempts after this one"""
        return 6 - self.attempt_number

class GamePlay(db.Model):
    __tablename__ = 'game_plays'
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey('games.id'), nullable=False)
    player_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    played_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    
    game = db.relationship('Game', backref='plays')
    player = db.relationship('User', backref='game_plays')