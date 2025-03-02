from . import db, login_manager
from flask_login import UserMixin
from sqlalchemy import DateTime, func
import datetime
import secrets
from typing import Optional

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
    referral_code = db.Column(db.String(8), unique=True, nullable=True)
    created_games = db.relationship('Game', backref='creator', lazy=True, foreign_keys='Game.creator_id')
    game_sessions = db.relationship('GameSession', backref='player', lazy=True)
    votes = db.relationship('Vote', backref='voter', lazy=True)
    share_profile = db.Column(db.Boolean, nullable=True, default=True)
    available_votes = db.Column(db.Integer, nullable=True, default=0)
    
    def award_completion_votes(self, is_first_completion: bool = False):
        """Award votes for completing a challenge"""
        # Standard completion vote
        self.available_votes += 1
        
        # If this is their first completion and they were referred
        if is_first_completion:
            referral = TriviaTeam.query.filter_by(referred_id=self.id).first()
            if referral:
                # Award bonus votes to both referrer and referee
                self.available_votes += 4  # +4 more for referee (5 total)
                referrer = User.query.get(referral.referrer_id)
                if referrer:
                    referrer.available_votes += 5
                    db.session.add(referrer)
        
        db.session.add(self)
        db.session.commit()

    def get_vote_stats(self):
        """Get user's voting statistics"""
        return {
            'available_votes': self.available_votes,
            'total_votes_cast': db.session.query(func.sum(Vote.vote_count)).filter_by(user_id=self.id).scalar() or 0,
            'challenges_voted_on': Vote.query.filter_by(user_id=self.id).count()
        }
    
    @property
    def next_challenge_available_at(self) -> Optional[datetime.datetime]:
        """Get timestamp when user can play their next challenge"""
        last_challenge = ChallengeProgress.query.filter_by(
            user_id=self.id
        ).order_by(ChallengeProgress.started_at.desc()).first()
        
        if not last_challenge:
            return None
            
        # Set eligibility time to 3AM local time the next day
        next_day = last_challenge.started_at.date() + datetime.timedelta(days=1)
        return datetime.datetime.combine(next_day, datetime.time(hour=3, minute=0))

    @property
    def can_start_new_challenge(self) -> bool:
        """Check if user can start a new challenge"""
        next_available = self.next_challenge_available_at
        if not next_available:
            return True
        return datetime.datetime.utcnow() >= next_available
    
    @property
    def completed_games_count(self):
        """Get count of completed games for this user"""
        return GameSession.query.filter_by(
            user_id=self.id,
            completed=True
        ).count()

    def generate_referral_code(self):
        """Generate a unique referral code for the user"""
        while True:
            code = secrets.token_urlsafe(6)[:8].upper()
            if not User.query.filter_by(referral_code=code).first():
                return code

    def get_team_network(self):
        """Get all connected players (both directions)"""
        connected_users = set()
        
        # Get users this player has referred
        referred = TriviaTeam.query.filter_by(referrer_id=self.id).all()
        for connection in referred:
            connected_users.add(connection.referred_id)
            
        # Get users who have referred this player
        referred_by = TriviaTeam.query.filter_by(referred_id=self.id).all()
        for connection in referred_by:
            connected_users.add(connection.referrer_id)
            
        return list(connected_users)
    
    def __init__(self, **kwargs):
        super(User, self).__init__(**kwargs)
        if self.referral_code is None:
            self.referral_code = self.generate_referral_code()
            
class VotableChallenge(db.Model):
    __tablename__ = 'votable_challenges'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.String(500))
    created_by = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    status = db.Column(db.String(20), default='active')  # active, selected, expired
    votes = db.relationship('Vote', backref='challenge', lazy=True)
    
    __table_args__ = (
        db.CheckConstraint(
            status.in_(['active', 'selected', 'expired']), 
            name='valid_challenge_status'
        ),
    )
    
    @property
    def votes_count(self):
        """Get total votes for this challenge"""
        return db.session.query(func.sum(Vote.vote_count)).filter_by(challenge_id=self.id).scalar() or 0
    
    @staticmethod
    def get_next_monday() -> datetime.datetime:
        """Get next Monday at 7:00 AM UTC (11:00 PM PT Sunday)"""
        today = datetime.datetime.utcnow().date()
        days_ahead = (7 - today.weekday()) % 7  # 0 = Monday, so this gives days until next Monday
        if days_ahead == 0:  # If today is Monday, go to next Monday
            days_ahead = 7
        next_monday = today + datetime.timedelta(days=days_ahead)
        return datetime.datetime.combine(next_monday, datetime.time(8, 0))  # 8:00 AM UTC
    
    @property
    def is_voting_open(self) -> bool:
        """Check if voting is still open"""
        return (
            self.status == 'active' and 
            datetime.datetime.utcnow() < self.get_next_monday()
        )
    
    @classmethod
    def get_active_challenges(cls):
        """Get all active challenges available for voting"""
        return cls.query.filter_by(status='active')\
            .outerjoin(Vote)\
            .group_by(
                cls.id,
                cls.title,
                cls.description,
                cls.created_by,
                cls.created_at,
                cls.status
            )\
            .order_by(func.coalesce(func.sum(Vote.vote_count), 0).desc())\
            .all()
        
class Vote(db.Model):
    __tablename__ = 'votes'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    challenge_id = db.Column(db.Integer, db.ForeignKey('votable_challenges.id'), nullable=False)
    vote_count = db.Column(db.Integer, default=1)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('user_id', 'challenge_id', name='unique_user_challenge_vote'),
        db.CheckConstraint('vote_count > 0', name='positive_vote_count'),
    )
    
class TriviaTeam(db.Model):
    __tablename__ = 'trivia_teams'
    id = db.Column(db.Integer, primary_key=True)
    referrer_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    referred_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    status = db.Column(db.String(20), default='active')  # active, blocked, etc.
    
    # Relationships
    referrer = db.relationship('User', foreign_keys=[referrer_id], backref='referrals_made')
    referred = db.relationship('User', foreign_keys=[referred_id], backref='referrals_received')
    
    __table_args__ = (
        db.UniqueConstraint('referrer_id', 'referred_id', name='unique_team_connection'),
    )
    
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
    description = db.Column(db.String(500), nullable=True)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    games = db.relationship('Game', backref='subject', lazy=True)
    challenges = db.relationship('Challenge', backref='subject', lazy=True)

    @property
    def total_plays(self):
        """Get count of unique players who have started challenges for this subject"""
        return db.session.query(User.id)\
            .join(ChallengeProgress)\
            .join(Challenge)\
            .filter(Challenge.subject_id == self.id)\
            .distinct()\
            .count()

class Game(db.Model):
    __tablename__ = 'games'
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    creator_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    categories = db.relationship('Category', backref='game', lazy=True)
    game_sessions = db.relationship('GameSession', backref='game', lazy=True)
    share_code = db.Column(db.String(20), nullable=True)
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
    hint = db.Column(db.String(500), nullable=True)
    
    __table_args__ = (
        db.UniqueConstraint('game_id', 'order', name='unique_category_order'),
    )

class GameSession(db.Model):
    __tablename__ = 'game_sessions'
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey('games.id'), nullable=False)
    user_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    challenge_progress_id = db.Column(db.Integer, db.ForeignKey('challenge_progress.id'), nullable=True)
    difficulty = db.Column(db.String(10))
    total_points = db.Column(db.Integer, default=0)
    completed = db.Column(db.Boolean, default=False, index=True)
    started_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    completed_at = db.Column(DateTime, nullable=True)
    attempts = db.relationship('CategoryAttempt', backref='session', lazy=True)

    # New timing fields
    first_attempt_at = db.Column(DateTime, nullable=True)  # When first answer was submitted
    
    # New bonus fields
    perfect_score_bonus = db.Column(db.Integer, default=0)
    speed_bonus = db.Column(db.Integer, default=0)
    total_bonus_points = db.Column(db.Integer, default=0)

    # Add completion time calculation property
    @property
    def completion_time(self):
        """Calculate total completion time in seconds"""
        if self.first_attempt_at and self.completed_at:
            return (self.completed_at - self.first_attempt_at).total_seconds()
        return None
    
    # Add helper method for speed bonus calculation
    def calculate_speed_bonus(self):
        """Calculate speed bonus based on difficulty and completion time"""
        if not self.completion_time:
            return 0
            
        time_thresholds = {
            'easy': {'max': 30, 'partial': 60},    # 30 secs / 1 min
            'medium': {'max': 60, 'partial': 120},  # 1 mins / 2 mins
            'hard': {'max': 120, 'partial': 180}     # 2 mins / 3 mins
        }
        
        thresholds = time_thresholds.get(self.difficulty, {'max': 300, 'partial': 480})
        
        if self.completion_time <= thresholds['max']:
            return 150  # Max bonus
        elif self.completion_time <= thresholds['partial']:
            # Proportional bonus between max and partial time
            ratio = (thresholds['partial'] - self.completion_time) / (thresholds['partial'] - thresholds['max'])
            return int(150 * ratio)
        return 0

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
    
class Challenge(db.Model):
    __tablename__ = 'challenges'
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    publish_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default='draft')
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    
    # Each challenge will have three games (easy, medium, hard)
    games = db.relationship('ChallengeGame', backref='challenge', lazy=True)
    progress = db.relationship('ChallengeProgress', backref='challenge', lazy=True)

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('draft', 'published', 'private')", 
            name='valid_challenge_status'
        ),
    )

class ChallengeGame(db.Model):
    __tablename__ = 'challenge_games'
    id = db.Column(db.Integer, primary_key=True)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenges.id'), nullable=False)
    game_id = db.Column(db.Integer, db.ForeignKey('games.id'), nullable=False)  # Link to existing Game model
    difficulty = db.Column(db.String(10), nullable=False)
    created_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    
    # Reference to the actual game
    game = db.relationship('Game', backref='challenge_game', lazy=True)

    __table_args__ = (
        # Update unique constraint to include game's creator_id
        db.UniqueConstraint('challenge_id', 'difficulty', 'game_id', name='unique_challenge_game_difficulty'),
        db.CheckConstraint(
            difficulty.in_(['easy', 'medium', 'hard']), 
            name='valid_challenge_difficulty'
        ),
    )

class TempGeneratedCategories(db.Model):
    __tablename__ = 'temp_generated_categories'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(255), nullable=False)
    difficulty = db.Column(db.String(10), nullable=False)
    categories = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

class ChallengeProgress(db.Model):
    __tablename__ = 'challenge_progress'
    id = db.Column(db.Integer, primary_key=True)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenges.id'), nullable=False)
    user_id = db.Column(db.String(255), db.ForeignKey('users.id'), nullable=False)
    current_difficulty = db.Column(db.String(10), default='easy')
    completed = db.Column(db.Boolean, default=False)
    started_at = db.Column(DateTime, default=datetime.datetime.utcnow)
    completed_at = db.Column(DateTime, nullable=True)
    hints_remaining = db.Column(db.Integer, default=3)
    hints_used = db.Column(db.JSON, default=lambda: {
        'easy': False,
        'medium': False,
        'hard': False
    })
    # New bonus field
    no_hints_bonus = db.Column(db.Integer, default=0)
    
    # Track scores and progress through existing GameSessions
    easy_session_id = db.Column(db.Integer, db.ForeignKey('game_sessions.id', ondelete='SET NULL'), nullable=True)
    medium_session_id = db.Column(db.Integer, db.ForeignKey('game_sessions.id', ondelete='SET NULL'), nullable=True)
    hard_session_id = db.Column(db.Integer, db.ForeignKey('game_sessions.id', ondelete='SET NULL'), nullable=True)
    
    # Relationships to GameSessions
    easy_session = db.relationship(
        'GameSession', 
        foreign_keys=[easy_session_id],
        overlaps="medium_session,hard_session"
    )
    medium_session = db.relationship(
        'GameSession', 
        foreign_keys=[medium_session_id],
        overlaps="easy_session,hard_session"
    )
    hard_session = db.relationship(
        'GameSession', 
        foreign_keys=[hard_session_id],
        overlaps="easy_session,medium_session"
    )
    
    user = db.relationship('User', backref='challenge_progress', lazy=True)

    def get_session(self, difficulty: str) -> Optional[GameSession]:
        """Get game session for a specific difficulty level"""
        if difficulty == 'easy':
            return self.easy_session
        elif difficulty == 'medium':
            return self.medium_session
        elif difficulty == 'hard':
            return self.hard_session
        return None
    
    @property
    def can_advance(self):
        """Check if player can advance to next difficulty"""
        if self.current_difficulty == 'easy' and self.easy_session:
            correct_count = CategoryAttempt.query.join(Category).filter(
                CategoryAttempt.session_id == self.easy_session_id,
                CategoryAttempt.is_correct == True
            ).count()
            return correct_count >= 4
        elif self.current_difficulty == 'medium' and self.medium_session:
            correct_count = CategoryAttempt.query.join(Category).filter(
                CategoryAttempt.session_id == self.medium_session_id,
                CategoryAttempt.is_correct == True
            ).count()
            return correct_count >= 4
        return False

    @property
    def total_score(self):
        """Calculate total score across all difficulties"""
        scores = []
        if self.easy_session:
            scores.append(self.easy_session.total_points or 0)
        if self.medium_session:
            scores.append(self.medium_session.total_points or 0)
        if self.hard_session:
            scores.append(self.hard_session.total_points or 0)
        # Add no-hints bonus to total
        return sum(scores) + (self.no_hints_bonus or 0)

    @property
    def total_bonus_points(self):
        """Calculate total bonus points across all difficulties plus no-hints bonus"""
        bonus = self.no_hints_bonus
        if self.easy_session:
            bonus += self.easy_session.total_bonus_points
        if self.medium_session:
            bonus += self.medium_session.total_bonus_points
        if self.hard_session:
            bonus += self.hard_session.total_bonus_points
        return bonus
    
    @property
    def grand_total_points(self):
        """Calculate total points including all bonuses"""
        return self.total_score + self.total_bonus_points