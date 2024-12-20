from datetime import datetime
from typing import Optional, List, Dict
from flask import current_app
from .openai_helper import generate_clue, generate_categories, validate_answer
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

    def create_game(self, subject_id: int, creator_id: str, original_game_id: Optional[int] = None) -> Game:
        """Create a new game, either fresh or based on an existing one"""
        if original_game_id:
            original_game = Game.query.get(original_game_id)
            if not original_game:
                raise ValueError("Original game not found")

            game = Game(
                subject_id=original_game.subject_id,
                creator_id=creator_id,
                original_game_id=original_game_id,
                share_type='private',
                created_at=datetime.utcnow()
            )
            db.session.add(game)
            db.session.flush()

            # Copy categories
            for cat in original_game.categories:
                category = Category(
                    game_id=game.id,
                    name=cat.name,
                    answer=cat.answer,
                    order=cat.order
                )
                db.session.add(category)
        else:
            subject = Subject.query.get(subject_id)
            if not subject:
                raise ValueError("Invalid subject")

            # Create game
            game = Game(
                subject_id=subject_id,
                creator_id=creator_id,
                created_at=datetime.utcnow()
            )
            db.session.add(game)
            db.session.flush()  # Get game ID without committing

            # Generate categories
            categories = generate_categories(subject.name)
            for i, cat in enumerate(categories, 1):
                category = Category(
                    game_id=game.id,
                    name=cat['name'],
                    answer=cat['answer'],
                    order=i
                )
                db.session.add(category)

        db.session.commit()
        return game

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
            
        game.share_type = share_type
        db.session.commit()
        return game

    def get_global_games(self, limit: int = 10) -> List[Game]:
        """Get list of globally shared games"""
        return Game.query.filter_by(
            share_type='global',
            original_game_id=None  # Only get original games
        ).order_by(Game.created_at.desc()).limit(limit).all()

    def get_session(self, game_id: int, user_id: str) -> Optional[GameSession]:
        """Get existing game session"""
        print(f"\nChecking for existing session: game_id={game_id}, user_id={user_id}")
        game = Game.query.get(game_id)
        if not game:
            print("No game found")
            return None
                
        print(f"Game found: share_type={game.share_type}, original_game_id={game.original_game_id}")
        if game.share_type == 'global':
            # For global games, just check the specific game_id
            session = GameSession.query.filter_by(
                game_id=game_id,
                user_id=user_id
            ).first()
            print(f"Global game session check result: {session}")
            return session
        else:
            # For private games, only check games that are actually related
            query = GameSession.query.join(Game).filter(
                GameSession.user_id == user_id,
                Game.subject_id == game.subject_id,  # Same subject
                db.or_(
                    # Either it's exactly this game
                    Game.id == game_id,
                    # Or it shares the same original game
                    db.and_(
                        Game.original_game_id.isnot(None),
                        Game.original_game_id == game.id
                    )
                )
            )
            print(f"Private game query: {query}")
            session = query.first()
            print(f"Private game session check result: {session}")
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

    def submit_attempt(self, session_id: int, category_id: int, guess: str, 
                    difficulty: str, clue: str) -> Dict:
        try:
            session = GameSession.query.get(session_id)
            category = Category.query.get(category_id)
            
            if not all([session, category]):
                return {
                    'success': False,
                    'error': 'Invalid session or category'
                }
                
            # Check max attempts BEFORE processing the attempt
            current_attempts = CategoryAttempt.query.filter_by(
                session_id=session_id,
                category_id=category_id
            ).count()
            
            # Check if we're AT the max attempts (prior to final attempt)
            if current_attempts >= category.game.subject.max_attempts - 1:
                # Create a "defeated" attempt record
                defeat_attempt = CategoryAttempt(
                    session_id=session_id,
                    category_id=category_id,
                    difficulty='1',  # Default value
                    guess='[MAX ATTEMPTS]',
                    clue='[MAX ATTEMPTS]',
                    is_correct=False,
                    is_defeated=True,
                    points_earned=0,
                    created_at=datetime.utcnow()
                )
                db.session.add(defeat_attempt)
                db.session.commit()

                return {
                    'success': True,
                    'is_correct': False,
                    'max_attempts_reached': True,
                    'category_id': category_id,
                    'answer': category.answer
                }

            # If we haven't reached max attempts, proceed with normal attempt...
            is_correct = validate_answer(guess, category.answer)
            points = self._calculate_points(session, category, difficulty) if is_correct else 0

            # Create attempt record
            attempt = CategoryAttempt(
                session_id=session_id,
                category_id=category_id,
                difficulty=difficulty,
                guess=guess,
                clue=clue,
                is_correct=is_correct,
                points_earned=points,
                created_at=datetime.utcnow()
            )
            
            db.session.add(attempt)
            
            if is_correct:
                session.total_points += points
                completed_categories = self.get_completed_categories(session.id)
                game_completed = len(completed_categories) == 5

                # if game_completed:
                #     session.completed = True
                #     session.completed_at = datetime.utcnow()

                # Calculate attempt stats
                all_attempts = CategoryAttempt.query.filter_by(
                    session_id=session_id,
                    category_id=category_id
                ).all()
                
                difficulties = [int(a.difficulty) for a in all_attempts]
                avg_difficulty = sum(difficulties) / len(difficulties)

            db.session.commit()

            response_data = {
                'success': True,
                'is_correct': is_correct,
                'points': points,
                'category_id': category_id,
                'game_completed': game_completed if is_correct else False,
                'total_points': session.total_points,
                'guess': guess,
                'difficulty': difficulty,
                'formatted_time': timeago(attempt.created_at)
            }

            # Add attempt stats if correct answer
            if is_correct:
                response_data.update({
                    'attempts': len(all_attempts),
                    'avg_difficulty': round(avg_difficulty, 1)
                })

            return response_data

        except Exception as e:
            db.session.rollback()
            return {
                'success': False,
                'error': str(e)
            }

    def generate_clue(self, category_id: int, difficulty: str) -> str:
        """Generate a clue for the category"""
        category = Category.query.get(category_id)
        if not category:
            raise ValueError("Invalid category")
            
        return generate_clue(category.name, category.answer, difficulty)
    
    def _calculate_points(self, session: GameSession, category: Category, current_difficulty: str) -> int:
        """Calculate points for a correct answer using average difficulty"""
        previous_attempts = CategoryAttempt.query.filter_by(
            session_id=session.id,
            category_id=category.id
        ).all()
        
        # Include all difficulties including current attempt
        difficulties = [int(attempt.difficulty) for attempt in previous_attempts]
        difficulties.append(int(current_difficulty))  # Add current attempt's difficulty
        
        avg_difficulty = sum(difficulties) / len(difficulties)
        
        # Base points (100) minus 10 for each previous attempt (not counting current one)
        remaining_points = max(100 - (len(previous_attempts) * 10), 10)
        
        return int(remaining_points * avg_difficulty)

    def get_completed_categories(self, session_id: int) -> List[int]:
        """Get list of completed category IDs for a session"""
        return [
            attempt.category_id for attempt in 
            CategoryAttempt.query.filter_by(
                session_id=session_id,
                is_correct=True
            ).distinct(CategoryAttempt.category_id).all()
        ]

    def handle_give_up(self, session_id: int, category_id: int) -> Dict:
        """Handle giving up on a category"""
        try:
            category = Category.query.get(category_id)
            if not category:
                return {'success': False, 'error': 'Invalid category'}

            # Create a "give up" attempt
            attempt = CategoryAttempt(
                session_id=session_id,
                category_id=category_id,
                difficulty='easy',
                guess='[GAVE UP]',
                clue='[GAVE UP]',
                is_correct=False,
                points_earned=0,
                is_defeated=True  # Add this field to your CategoryAttempt model
            )
            
            db.session.add(attempt)
            db.session.commit()

            return {
                'success': True,
                'answer': category.answer,
                'category_id': category_id,
                'is_defeated': True
            }
        except Exception as e:
            db.session.rollback()
            return {'success': False, 'error': str(e)}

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