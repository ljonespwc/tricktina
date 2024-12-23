from datetime import datetime
from typing import Optional, List, Dict
from flask import current_app
from .openai_helper import generate_categories
from ..models import User, Game, GameSession, Category, CategoryAttempt, Subject, db
from ..utils.filters import timeago
from sqlalchemy import desc
import random
import string

class GameManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(GameManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if not self._initialized:
            self._initialized = True

    def create_game(self, subject_id: int, creator_id: str, difficulty: str, original_game_id: Optional[int] = None) -> Game:
        try:
            if original_game_id:
                original_game = Game.query.get(original_game_id)
                if not original_game:
                    raise ValueError("Original game not found")

                # First check if user already has a game instance
                existing_game = Game.query.filter_by(
                    original_game_id=original_game_id,
                    creator_id=creator_id
                ).first()
                
                if existing_game:
                    return existing_game

                game = Game(
                    subject_id=original_game.subject_id,
                    creator_id=creator_id,
                    difficulty=original_game.difficulty,
                    original_game_id=original_game_id,
                    share_type='private',
                    share_code=original_game.share_code,  # Use original share code
                    created_at=datetime.utcnow()
                )
                db.session.add(game)
                db.session.flush()

                # Copy categories - now including the question field
                for cat in original_game.categories:
                    category = Category(
                        game_id=game.id,
                        name=cat.name,
                        question=cat.question,  # Add this line
                        answer=cat.answer,
                        answer_choices=cat.answer_choices,
                        order=cat.order
                    )
                    db.session.add(category)
            else:
                subject = Subject.query.get(subject_id)
                if not subject:
                    raise ValueError("Invalid subject")
                
                # Validate difficulty
                if difficulty not in ['easy', 'medium', 'hard']:
                    raise ValueError("Invalid difficulty level")

                # Create game
                game = Game(
                    subject_id=subject_id,
                    creator_id=creator_id,
                    difficulty=difficulty,
                    created_at=datetime.utcnow(),
                    share_type='private',
                    share_code=self.generate_share_code()
                )
                db.session.add(game)
                db.session.flush()

                # Generate categories
                categories = generate_categories(subject.name, difficulty=game.difficulty)
                
                for i, cat in enumerate(categories, 1):
                    try:
                        category = Category(
                            game_id=game.id,
                            name=cat['name'],
                            question=cat['question'],  # Add this line
                            answer=cat['answer'],
                            answer_choices=cat['answer_choices'],
                            order=i
                        )
                        db.session.add(category)
                    except Exception as e:
                        raise

            db.session.commit()
            return game

        except Exception as e:
            db.session.rollback()
            raise

    def cleanup_abandoned_sessions(self, user_id: str):
        """Clean up any abandoned game sessions"""
        abandoned_sessions = GameSession.query.filter_by(
            user_id=user_id,
            completed=False
        ).all()
        
        for session in abandoned_sessions:
            # Check if no attempts were made
            if not session.attempts:
                db.session.delete(session)
        
        db.session.commit()
    
    def set_share_type(self, game_id: int, share_type: str) -> Game:
        """Set the sharing type for a game"""
        if share_type not in ['private', 'global']:
            raise ValueError("Invalid share type")
            
        game = Game.query.get(game_id)
        if not game:
            raise ValueError("Game not found")
            
        # No changes needed here - difficulty is already copied when shared
        game.share_type = share_type
        db.session.commit()
        return game

    def get_global_games(self, limit: int = 10) -> List[Game]:
        """Get list of globally shared games with difficulty info"""
        return Game.query.filter_by(
            share_type='global',
            original_game_id=None  # Only get original games
        ).order_by(Game.created_at.desc()).limit(limit).all()

    def get_session(self, game_id: int, user_id: str) -> Optional[GameSession]:
        """Get existing game session - now includes difficulty check"""
        game = Game.query.get(game_id)
        if not game:
            return None

        # Get the root game (either this game or its original)
        root_game_id = game.original_game_id or game.id

        if game.share_type == 'global':
            # For global games, just check the specific game_id
            session = GameSession.query.filter_by(
                game_id=game_id,
                user_id=user_id
            ).first()
            return session
        else:
            # For private games, check games that are related AND have same difficulty
            query = GameSession.query.join(Game).filter(
                GameSession.user_id == user_id,
                Game.difficulty == game.difficulty,  # Keep difficulty check
                db.or_(
                    Game.id == root_game_id,
                    Game.original_game_id == root_game_id
                )
            )
            session = query.first()
            return session

    def start_session(self, game_id: int, user_id: str) -> GameSession:
        """Start or resume a game session"""
        # First, check for any existing incomplete session
        existing_session = GameSession.query.filter_by(
            game_id=game_id,
            user_id=user_id,
            completed=False
        ).first()
        
        if existing_session:
            # If there's an existing incomplete session, return it
            return existing_session
        
        # Check if there are any completed sessions for this game
        completed_session_exists = GameSession.query.filter_by(
            game_id=game_id,
            user_id=user_id,
            completed=True
        ).first()
        
        if completed_session_exists:
            # Don't create a new session if the game was already completed
            raise ValueError("This game has already been completed")

        # If no existing session, create a new one
        session = GameSession(
            game_id=game_id,
            user_id=user_id,
            started_at=datetime.utcnow(),
            total_points=0,  # Explicitly set initial points
            completed=False  # Explicitly set initial completion status
        )
        db.session.add(session)
        db.session.commit()

        return session

    def submit_attempt(self, category_id: int, selected_answer: str, attempt_number: int) -> Dict:
        """Handle a multiple-choice answer attempt"""
        try:
            # Get category and validate
            category = Category.query.get(category_id)
            if not category:
                return {'success': False, 'error': 'Invalid category'}

            # Get current session
            session = GameSession.query.filter_by(
                game_id=category.game_id,
                completed=False
            ).first()
            if not session:
                return {'success': False, 'error': 'No active session found'}

            # Check if category is already completed
            existing_correct = CategoryAttempt.query.filter_by(
                session_id=session.id,
                category_id=category_id,
                is_correct=True
            ).first()
            if existing_correct:
                return {'success': False, 'error': 'Category already completed'}

            # Get difficulty configuration
            difficulty_config = {
                'easy': {'deduction': 10, 'multiplier': 0.8},
                'medium': {'deduction': 20, 'multiplier': 1.0},
                'hard': {'deduction': 30, 'multiplier': 1.5}
            }[category.game.difficulty]

            # Calculate points based on attempt number and difficulty
            base_points = max(100 - ((attempt_number - 1) * difficulty_config['deduction']), 0)
            is_correct = (selected_answer == category.answer)
            points_earned = int(base_points * difficulty_config['multiplier']) if is_correct else 0

            # Create attempt record
            attempt = CategoryAttempt(
                session_id=session.id,
                category_id=category_id,
                selected_answer=selected_answer,
                is_correct=is_correct,
                points_earned=points_earned,
                attempt_number=attempt_number
            )
            
            db.session.add(attempt)

            # Update session points if correct
            if is_correct:
                session.total_points += points_earned

            db.session.commit()

            return {
                'success': True,
                'is_correct': is_correct,
                'points': points_earned,
                'total_points': session.total_points,
                'category_id': category_id,
                'attempts': attempt_number,
                'game_completed': len(self.get_completed_categories(session.id)) == 5,
                'session_id': session.id,
                'difficulty': category.game.difficulty,
                'point_deduction': difficulty_config['deduction'],
                'multiplier': difficulty_config['multiplier'],
                'correct_answer': category.answer if attempt_number >= 3 and not is_correct else None
            }

        except Exception as e:
            print(f"Error in submit_attempt: {str(e)}")
            db.session.rollback()
            return {'success': False, 'error': str(e)}

    def get_completed_categories(self, session_id: int) -> List[int]:
        """Get list of completed category IDs for a session"""
        return [
            attempt.category_id for attempt in 
            CategoryAttempt.query.filter_by(
                session_id=session_id,
                is_correct=True
            ).distinct(CategoryAttempt.category_id).all()
        ]


    def generate_share_code(self) -> str:
        """Generate a unique share code"""
        while True:
            code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
            if not Game.query.filter_by(share_code=code).first():
                return code

    def get_leaderboard(self, game_id: int) -> List[tuple]:
        """Get leaderboard for a specific game and its shared instances"""
        try:
            game = Game.query.get(game_id)
            if not game:
                return []
            
            # If this is a shared game, get the original game ID
            original_game_id = game.original_game_id if game.original_game_id else game.id
            
            # Get all related game IDs (original + shared instances)
            related_games = Game.query.filter(
                db.or_(
                    Game.id == original_game_id,
                    Game.original_game_id == original_game_id
                )
            ).with_entities(Game.id).all()
            
            game_ids = [g.id for g in related_games]
            
            # Get leaderboard entries for all related games
            results = db.session.query(
                User,
                GameSession.total_points.label('points'),
                GameSession.completed_at
            ).join(
                GameSession
            ).filter(
                GameSession.game_id.in_(game_ids),
                GameSession.completed == True
            ).order_by(
                desc('points')
            ).limit(10).all()
            
            return results
        except Exception as e:
            print(f"Error getting leaderboard: {str(e)}")
            return []

    def get_user_stats(self, user_id: str) -> Dict:
        """Get stats for a specific user"""
        total_games = GameSession.query.filter_by(user_id=user_id).count()
        completed_games = GameSession.query.filter_by(
            user_id=user_id,
            completed=True
        ).count()
        total_points = db.session.query(
            db.func.sum(GameSession.total_points)
        ).filter_by(user_id=user_id).scalar() or 0

        return {
            'total_games': total_games,
            'completed_games': completed_games,
            'total_points': total_points
        }