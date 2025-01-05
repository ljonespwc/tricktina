from datetime import datetime
from typing import Optional, List, Dict
from flask import current_app
from flask_login import current_user
from .openai_helper import generate_categories
from ..models import User, Game, GameSession, Category, CategoryAttempt, Subject, Challenge, ChallengeGame, ChallengeProgress, db
from ..utils.filters import timeago
from datetime import datetime, timedelta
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
                        question=cat.question,
                        answer=cat.answer,
                        answer_choices=cat.answer_choices,
                        hint=cat.hint,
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
                            question=cat['question'],
                            answer=cat['answer'],
                            answer_choices=cat['answer_choices'],
                            hint=cat['hint'],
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
        try:
            # Find abandoned sessions (no attempts and created more than 1 hour ago)
            abandoned_sessions = GameSession.query.filter(
                GameSession.user_id == user_id,
                GameSession.completed == False,
                GameSession.started_at < datetime.utcnow() - timedelta(hours=1),
                ~GameSession.attempts.any()  # No attempts made
            ).all()
            
            for session in abandoned_sessions:
                db.session.delete(session)
            
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error cleaning up sessions: {str(e)}")
    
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
        
        # Verify challenge progress exists
        challenge_game = ChallengeGame.query.filter_by(game_id=game_id).first()
        if not challenge_game:
            raise ValueError("Invalid game access - no challenge context")
            
        progress = ChallengeProgress.query.filter_by(
            challenge_id=challenge_game.challenge_id,
            user_id=user_id
        ).first()
        
        if not progress:
            raise ValueError("No valid challenge progress found")
        
        # Check for existing incomplete session
        existing_session = GameSession.query.filter_by(
            game_id=game_id,
            user_id=user_id,
            completed=False
        ).first()
        
        if existing_session:
            return existing_session
        
        # Check for completed sessions
        completed_session_exists = GameSession.query.filter_by(
            game_id=game_id,
            user_id=user_id,
            completed=True
        ).first()
        
        if completed_session_exists:
            raise ValueError("This game has already been completed")

        # Get the game to get difficulty
        game = Game.query.get(game_id)
        
        # Create new session with additional fields
        session = GameSession(
            game_id=game_id,
            user_id=user_id,
            challenge_progress_id=progress.id,
            difficulty=game.difficulty,
            started_at=datetime.utcnow(),
            total_points=0,
            completed=False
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

            # ADDED: Set first attempt timestamp if this is the first attempt for the session
            if not session.first_attempt_at and not CategoryAttempt.query.filter_by(session_id=session.id).first():
                session.first_attempt_at = datetime.utcnow()

            # Check if category is already completed
            existing_correct = CategoryAttempt.query.filter_by(
                session_id=session.id,
                category_id=category_id,
                is_correct=True
            ).first()
            if existing_correct:
                return {'success': False, 'error': 'Category already completed'}
            
            # If this is the last category, calculate and award bonuses
            completed_categories = self.get_completed_categories(session.id)
            defeated_categories = self.get_defeated_categories(session.id)
            
            # if len(completed_categories) + len(defeated_categories) == 5:
            #     self.calculate_and_award_bonuses(session)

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

            # Get challenge context
            challenge_game = ChallengeGame.query.filter_by(
                game_id=category.game_id
            ).first()
            
            # Get current progress
            progress = None
            if challenge_game:
                progress = ChallengeProgress.query.filter_by(
                    challenge_id=challenge_game.challenge_id,
                    user_id=session.user_id
                ).first()

            db.session.commit()

            # Calculate completion and advancement status
            completed_categories = self.get_completed_categories(session.id)
            correct_count = len(completed_categories)
            is_game_complete = (correct_count + len(self.get_defeated_categories(session.id))) == 5
            
            # Determine if player can advance to next difficulty
            can_advance = False
            next_difficulty = None
            if progress and is_game_complete:
                if correct_count >= 4:  # Need 4/5 correct to advance
                    if progress.current_difficulty == 'easy':
                        can_advance = True
                        next_difficulty = 'medium'
                    elif progress.current_difficulty == 'medium':
                        can_advance = True
                        next_difficulty = 'hard'

            # Build response with challenge context
            response = {
                'success': True,
                'is_correct': is_correct,
                'points': points_earned,
                'total_points': session.total_points,
                'category_id': category_id,
                'attempts': attempt_number,
                'game_completed': is_game_complete,
                'session_id': session.id,
                'difficulty': category.game.difficulty,
                'point_deduction': difficulty_config['deduction'],
                'multiplier': difficulty_config['multiplier'],
                'correct_answer': category.answer if attempt_number >= 3 and not is_correct else None,
                'bonus_data': {
                    'perfect_score_bonus': session.perfect_score_bonus,
                    'speed_bonus': session.speed_bonus,
                    'total_bonus_points': session.total_bonus_points
                },
                # ADDED: Timing data
                'timing_data': {
                    'first_attempt_at': session.first_attempt_at.isoformat() if session.first_attempt_at else None,
                    'completion_time': (datetime.utcnow() - session.first_attempt_at).total_seconds() if session.first_attempt_at else None
                },
                
                # Challenge-specific data
                'challenge_data': {
                    'correct_count': correct_count,
                    'can_advance': can_advance,
                    'next_difficulty': next_difficulty,
                    'challenge_total': progress.total_score if progress else None,
                    'current_difficulty': progress.current_difficulty if progress else None
                } if progress else None
            }

            # If game is complete, update challenge progress
            if is_game_complete and progress:
                if progress.current_difficulty == 'easy':
                    progress.easy_score = session.total_points
                    progress.easy_correct = correct_count
                elif progress.current_difficulty == 'medium':
                    progress.medium_score = session.total_points
                    progress.medium_correct = correct_count
                elif progress.current_difficulty == 'hard':
                    progress.hard_score = session.total_points
                    progress.hard_correct = correct_count
                    progress.completed = True
                    progress.completed_at = datetime.utcnow()
                db.session.commit()

            return response

        except Exception as e:
            print(f"Error in submit_attempt: {str(e)}")
            db.session.rollback()
            return {'success': False, 'error': str(e)}

    def calculate_and_award_bonuses(self, session: GameSession) -> None:
        """Calculate and award all applicable bonuses for a completed game"""
        try:
            print(f"\nDEBUG - Before bonus calculation:")
            print(f"Current total_points: {session.total_points}")
            print(f"Current total_bonus_points: {session.total_bonus_points}")
            print(f"Current perfect_score_bonus: {session.perfect_score_bonus}")
            print(f"Current speed_bonus: {session.speed_bonus}")
            
            # Mark completion time
            session.completed_at = datetime.utcnow()
            
            # 1. Perfect Score Bonus (100 points)
            correct_categories = self.get_completed_categories(session.id)
            if len(correct_categories) == 5:  # All categories correct
                session.perfect_score_bonus = 100
                    
            # 2. Speed Bonus (up to 150 points)
            session.speed_bonus = session.calculate_speed_bonus()
            
            # Calculate total bonus points
            session.total_bonus_points = (session.perfect_score_bonus + 
                                        session.speed_bonus)
            
            print(f"\nDEBUG - After bonus calculation, before adding to total:")
            print(f"New perfect_score_bonus: {session.perfect_score_bonus}")
            print(f"New speed_bonus: {session.speed_bonus}")
            print(f"New total_bonus_points: {session.total_bonus_points}")
            print(f"Current total_points before adding bonus: {session.total_points}")
            
            # Add bonus points to total
            session.total_points += session.total_bonus_points
            
            print(f"\nDEBUG - After adding bonus:")
            print(f"Final total_points: {session.total_points}")
            
            # If this completes the challenge, check for no-hints bonus
            progress = ChallengeProgress.query.get(session.challenge_progress_id)
            if progress and progress.current_difficulty == 'hard':
                self.check_and_award_no_hints_bonus(progress)
            
            db.session.commit()
            
        except Exception as e:
            db.session.rollback()
            raise

    def check_and_award_no_hints_bonus(self, progress: ChallengeProgress) -> None:
        """Check and award the no-hints bonus if applicable"""
        # Check if any hints were used across all difficulties
        hints_used = any(used for used in progress.hints_used.values())
        
        if not hints_used:
            progress.no_hints_bonus = 250  # No hints bonus
            db.session.commit()

    def get_session_stats(self, session_id: int) -> Dict:
        """Get detailed stats for a game session including bonuses"""
        session = GameSession.query.get(session_id)
        if not session:
            return None

        return {
            'base_points': session.total_points - session.total_bonus_points,
            'perfect_score_bonus': session.perfect_score_bonus,
            'speed_bonus': session.speed_bonus,
            'total_bonus_points': session.total_bonus_points,
            'total_points': session.total_points,
            'completion_time': session.completion_time,
            'completed_categories': len(self.get_completed_categories(session_id)),
            'difficulty': session.difficulty
        }

    def get_challenge_stats(self, progress_id: int) -> Dict:
        """Get comprehensive challenge stats including all bonuses"""
        progress = ChallengeProgress.query.get(progress_id)
        if not progress:
            return None

        stats = {
            'total_score': progress.total_score,
            'no_hints_bonus': progress.no_hints_bonus,
            'total_bonus_points': progress.total_bonus_points,
            'grand_total': progress.grand_total_points,
            'difficulties': {}
        }

        # Add stats for each difficulty level
        for difficulty in ['easy', 'medium', 'hard']:
            session = getattr(progress, f'{difficulty}_session')
            if session:
                stats['difficulties'][difficulty] = self.get_session_stats(session.id)

        return stats

    def get_completed_categories(self, session_id: int) -> List[int]:
        """Get list of completed category IDs for a session"""
        return [
            attempt.category_id for attempt in 
            CategoryAttempt.query.filter_by(
                session_id=session_id,
                is_correct=True
            ).distinct(CategoryAttempt.category_id).all()
        ]

    def get_defeated_categories(self, session_id: int) -> List[int]:
        """Get list of category IDs that have reached max attempts without success"""
        # Get all attempts grouped by category
        category_attempts = db.session.query(
            CategoryAttempt.category_id,
            db.func.count(CategoryAttempt.id).label('attempt_count'),
            db.func.bool_or(CategoryAttempt.is_correct).label('has_correct')
        ).filter(
            CategoryAttempt.session_id == session_id
        ).group_by(
            CategoryAttempt.category_id
        ).having(
            db.and_(
                db.func.count(CategoryAttempt.id) >= 3,  # Max attempts reached
                db.func.bool_or(CategoryAttempt.is_correct) == False  # No correct answers
            )
        ).all()
        
        return [cat.category_id for cat in category_attempts]

    def generate_share_code(self) -> str:
        """Generate a unique share code"""
        while True:
            code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
            if not Game.query.filter_by(share_code=code).first():
                return code

    def get_challenge_leaderboard(self, challenge_id: int, filter_type: str = 'global', user_id: str = None, limit: int = 10) -> List[tuple]:
        """Get challenge-wide leaderboard with optional team filtering"""
        try:
            base_query = db.session.query(
                User,
                (db.func.sum(GameSession.total_points) + 
                db.func.max(ChallengeProgress.no_hints_bonus)  # Using max since it's a single value per challenge
                ).label('total_points')
            ).join(
                ChallengeProgress,
                ChallengeProgress.user_id == User.id
            ).join(
                GameSession,
                db.or_(
                    GameSession.id == ChallengeProgress.easy_session_id,
                    GameSession.id == ChallengeProgress.medium_session_id,
                    GameSession.id == ChallengeProgress.hard_session_id
                )
            ).filter(
                ChallengeProgress.challenge_id == challenge_id
            )

            if filter_type == 'team' and user_id:
                user = User.query.get(user_id)
                if user:
                    team_members = user.get_team_network()
                    team_members.append(user_id)
                    base_query = base_query.filter(User.id.in_(team_members))

            results = base_query.group_by(
                User.id
            ).order_by(
                db.desc('total_points')
            ).limit(limit).all()

            # Add is_current_user flag to results
            return [(player, points, current_user.is_authenticated and player.id == current_user.id) 
                for player, points in results]

        except Exception as e:
            print(f"Error getting challenge leaderboard: {str(e)}")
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
        
    def get_challenge_progress(self, challenge_id: int, user_id: str) -> Optional[ChallengeProgress]:
        """Get or create challenge progress for a user"""
        progress = ChallengeProgress.query.filter_by(
            challenge_id=challenge_id,
            user_id=user_id
        ).first()
        
        if not progress:
            progress = ChallengeProgress(
                challenge_id=challenge_id,
                user_id=user_id,
                current_difficulty='easy'
            )
            db.session.add(progress)
            db.session.commit()
        
        return progress

    def check_advancement_eligibility(self, session_id: int) -> bool:
        """Check if player can advance to next difficulty (4/5 correct needed)"""
        correct_count = CategoryAttempt.query.join(Category).filter(
            CategoryAttempt.session_id == session_id,
            CategoryAttempt.is_correct == True
        ).distinct(CategoryAttempt.category_id).count()
        
        return correct_count >= 4

    def advance_difficulty(self, progress_id: int) -> Dict:
        """Advance to next difficulty level"""
        progress = ChallengeProgress.query.get_or_404(progress_id)
        
        difficulty_progression = {
            'easy': 'medium',
            'medium': 'hard'
        }
        
        next_difficulty = difficulty_progression.get(progress.current_difficulty)
        if not next_difficulty:
            return {'success': False, 'error': 'Already at maximum difficulty'}
        
        progress.current_difficulty = next_difficulty
        db.session.commit()
        
        return {'success': True, 'difficulty': next_difficulty}

    def update_challenge_progress(self, progress_id: int, session_id: int) -> None:
        """Update challenge progress after completing a difficulty level"""
        progress = ChallengeProgress.query.get(progress_id)
        session = GameSession.query.get(session_id)
        
        if not progress or not session:
            return
        
        # Update scores and correct counts
        if session.game.difficulty == 'easy':
            progress.easy_score = session.total_points
            progress.easy_correct = len(self.get_completed_categories(session_id))
        elif session.game.difficulty == 'medium':
            progress.medium_score = session.total_points
            progress.medium_correct = len(self.get_completed_categories(session_id))
        elif session.game.difficulty == 'hard':
            progress.hard_score = session.total_points
            progress.hard_correct = len(self.get_completed_categories(session_id))
            progress.completed = True
            progress.completed_at = datetime.utcnow()
        
        db.session.commit()