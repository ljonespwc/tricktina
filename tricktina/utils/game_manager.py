from datetime import datetime, date
from typing import Optional, List, Dict
from flask import current_app
from .openai_helper import get_chatgpt_response, analyze_prompt_pattern
from ..models import User, DailyWord, Attempt, db
from sqlalchemy import desc

class GameManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(GameManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if not self._initialized:
            self.current_word = None
            self.today = None
            self._initialized = True

    def refresh_current_game(self):
        """Refresh the current game state from the database"""
        self.current_word = DailyWord.query.order_by(desc(DailyWord.date)).first()
        self.today = datetime.utcnow().date() 

    @property
    def is_game_active(self) -> bool:
        """Check if the game is active"""
        self.refresh_current_game()  # Refresh state before checking
        
        if not self.current_word:
            print("No current word found")
            return False
        
        if self.current_word.date.date() != self.today:
            return False
        
        if self.current_word.winner_id is not None:
            print("Word already has a winner")
            return False
        
        return True

    @property
    def current_winner(self) -> Optional[User]:
        """Get the current winner if any"""
        if self.current_word and self.current_word.winner_id:
            return User.query.get(self.current_word.winner_id)
        return None

    def submit_attempt(self, user_id: str, prompt: str, personality: str = 'normal') -> Dict:
        try:
            if not self.is_game_active:
                return {
                    'success': False,
                    'error': 'Game is not active'
                }
                
            # Check for banned words first
            if self.current_word.banned_words:
                banned_words = [w.strip().lower() for w in self.current_word.banned_words.split(',')]
                prompt_lower = prompt.lower()
                for banned_word in banned_words:
                    if banned_word in prompt_lower:
                        # Set max_attempts to 0 to end the game for this user
                        self.current_word.max_attempts = 0
                        db.session.commit()
                        return {
                            'success': False,
                            'error': 'banned_word_used',  # Special error type
                            'banned_word': banned_word
                        }

            # Check attempts limit
            attempts_count = Attempt.query.filter_by(
                user_id=user_id,
                daily_word_id=self.current_word.id
            ).count()

            if attempts_count >= self.current_word.max_attempts:
                return {
                    'success': False,
                    'error': 'You have reached the maximum number of attempts for today'
                }
            
            # Get previous attempts in order
            previous_attempts = Attempt.query.filter_by(
                user_id=user_id,
                daily_word_id=self.current_word.id
            ).order_by(Attempt.created_at).all()

            # Get AI response with conversation history
            user = User.query.get(user_id)
            user_name = user.name.split()[0] if user and user.name else None
            
            response = get_chatgpt_response(
                prompt, 
                self.current_word.word, 
                personality,
                previous_attempts,
                user_name
            )

            is_winner = self.current_word.word.lower() in response.lower()
            is_final_attempt = attempts_count + 1 >= self.current_word.max_attempts
            
            attempt = Attempt(
                user_id=user_id,
                daily_word_id=self.current_word.id,
                prompt=prompt,
                response=response,
                is_winner=is_winner,
                mode=personality,
                created_at=datetime.utcnow()
            )
            
            db.session.add(attempt)
            
            final_message = None
            if is_final_attempt and not is_winner:
                # Get all attempts for summary
                all_attempts = Attempt.query.filter_by(
                    user_id=user_id,
                    daily_word_id=self.current_word.id
                ).all()
                final_message = self._generate_final_message(all_attempts)

            if is_winner:
                self.current_word.winner_id = user_id
                self.current_word.winning_time = datetime.utcnow()
                
            analyze_prompt_pattern(prompt, response, is_winner)
            
            db.session.commit()
            self.refresh_current_game()

            return {
                'success': True,
                'is_winner': is_winner,
                'response': response,
                'is_final_attempt': is_final_attempt,
                'final_message': final_message
            }

        except Exception as e:
            db.session.rollback()
            return {
                'success': False,
                'error': str(e)
            }

    def _generate_final_message(self, attempts: List[Attempt]) -> str:
        prompts = [attempt.prompt for attempt in attempts]
        prompt = f"""You are Tina, a playful AI assistant. A player just used all {len(attempts)} 
        of their attempts trying to make you say today's forbidden word. Here are their prompts:

        {prompts}

        Write a brief, encouraging message that:
        1. Acknowledges their creative attempts (mention 1-2 specific strategies they tried)
        2. Offers playful consolation
        3. Encourages them to try again tomorrow with new strategies
        
        Keep it friendly and fun, around 2-3 sentences."""

        return get_chatgpt_response(prompt, "", "cheeky")

    def get_leaderboard(self) -> List[Dict]:
        """Get current leaderboard"""
        return db.session.query(
            User,
            db.func.count(DailyWord.id).label('wins')
        ).join(
            DailyWord,
            User.id == DailyWord.winner_id
        ).group_by(User.id).order_by(
            desc('wins')
        ).limit(10).all()

    def get_user_stats(self, user_id: str) -> Dict:
        """Get stats for a specific user"""
        total_attempts = Attempt.query.filter_by(user_id=user_id).count()
        wins = DailyWord.query.filter_by(winner_id=user_id).count()
        fastest_win = DailyWord.query.filter_by(
            winner_id=user_id
        ).order_by(
            DailyWord.winning_time - DailyWord.date
        ).first()

        return {
            'total_attempts': total_attempts,
            'wins': wins,
            'fastest_win': fastest_win
        }

    def reset_game(self, new_word: str, banned_words: Optional[str] = None):
        """Reset the game with a new word"""
        new_daily_word = DailyWord(
            word=new_word,
            banned_words=banned_words,
            date=datetime.utcnow()
        )
        db.session.add(new_daily_word)
        db.session.commit()
        self.refresh_current_game()