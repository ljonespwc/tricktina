from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, session
from flask_login import login_required, current_user
from datetime import datetime, timedelta, date, time
import pytz
from .models import db, User, Game, GameSession, Category, Subject, CategoryAttempt, GamePlay, Challenge, ChallengeGame, ChallengeProgress, TriviaTeam, TempGeneratedCategories, VotableChallenge
from .utils.game_manager import GameManager
from .utils.openai_helper import generate_categories, generate_difficulty_framework
from .utils.sendgrid_helper import send_email
from .utils.filters import timeago
import os
from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
from flask import send_file, send_from_directory

bp = Blueprint('main', __name__)
game_manager = GameManager()

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

def validate_api_key(key: str) -> bool:
    if not key:
        return False
    if key == 'your-api-key-here':
        return False
    return True

if not validate_api_key(os.getenv('OPENAI_API_KEY')):
    raise ValueError(
        'Invalid or missing OpenAI API key. Please set a valid API key in your .env file as OPENAI_API_KEY.'
    )

@bp.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404

@bp.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html'), 500

@bp.route('/manifest.json')
def manifest():
    return send_from_directory('static', 'manifest.json')

@bp.route('/')
def home():
    if current_user.is_authenticated:
        # Get Pacific timezone
        pacific = pytz.timezone('America/Los_Angeles')
        
        # Get current time in Pacific
        now_pacific = datetime.now(pacific)
        
        # If it's before 11 PM Pacific, use today's date
        # If it's after 11 PM Pacific, use tomorrow's date
        cutoff_time = now_pacific.replace(hour=23, minute=0, second=0, microsecond=0)
        
        if now_pacific < cutoff_time:
            published_date = now_pacific.date()
        else:
            published_date = (now_pacific + timedelta(days=1)).date()
        
        # Get today's published challenge (just one)
        todays_challenge = Challenge.query.filter(
            Challenge.publish_date == published_date,
            Challenge.status == 'published'
        ).order_by(
            Challenge.created_at  # Get earliest created one first
        ).first()  # Only get one
        
        # Wrap in list to maintain template compatibility
        todays_challenges = [todays_challenge] if todays_challenge else []
        
        # Get user's challenges
        active_challenges = ChallengeProgress.query.filter_by(
            user_id=current_user.id,
            completed=False
        ).order_by(ChallengeProgress.started_at.desc()).all()

        completed_challenges = ChallengeProgress.query.filter_by(
            user_id=current_user.id,
            completed=True
        ).order_by(ChallengeProgress.completed_at.desc()).limit(7).all()

        # Check if user has already started/completed today's challenge
        has_challenge_today = False
        if todays_challenge:
            has_challenge_today = any(
                c.challenge_id == todays_challenge.id
                for c in active_challenges + completed_challenges
            )

        return render_template('home.html',
                             todays_challenges=todays_challenges,
                             active_challenges=active_challenges,
                             completed_challenges=completed_challenges,
                             has_challenge_today=has_challenge_today)

    return render_template('home.html')

@bp.route('/privacy-policy')
def privacy_policy():
    return render_template('privacy_policy.html', now=datetime.utcnow)

@bp.route('/data-deletion')
def data_deletion():
    return render_template('data_deletion.html', now=datetime.utcnow)

@bp.route('/challenge/<int:challenge_id>/start')
def start_challenge(challenge_id):
    print(f"\n[DEBUG] Starting challenge {challenge_id} with referral: {request.args.get('ref')}")
    
    # Store referral code if present
    referral_code = request.args.get('ref')
    if referral_code:
        session['pending_referral'] = referral_code
        
    if not current_user.is_authenticated:
        print("[DEBUG] User not authenticated, redirecting to login")
        session['next'] = request.url
        return redirect(url_for('auth.login'))
    
    try:
        # Process referral if pending
        if 'pending_referral' in session:
            process_referral(current_user.id, session.pop('pending_referral'))
            print("[DEBUG] Processed referral code")
            
        challenge = Challenge.query.get_or_404(challenge_id)
        
        # Check if user already has this challenge in progress
        existing_progress = ChallengeProgress.query.filter_by(
            challenge_id=challenge_id,
            user_id=current_user.id
        ).first()
        
        if existing_progress:
            return redirect(url_for('main.continue_challenge', 
                                  progress_id=existing_progress.id))
        
        # Create new progress record
        progress = ChallengeProgress(
            challenge_id=challenge_id,
            user_id=current_user.id,
            current_difficulty='easy'
        )
        db.session.add(progress)
        
        # Get template game from challenge
        template_challenge_game = ChallengeGame.query.filter_by(
            challenge_id=challenge_id,
            difficulty='easy'
        ).first_or_404()
        
        # Create unique game instance for this user
        new_game = game_manager.create_game(
            subject_id=template_challenge_game.game.subject_id,
            creator_id=current_user.id,
            difficulty='easy',
            original_game_id=template_challenge_game.game_id
        )

        # Create a new ChallengeGame entry for this user's instance
        new_challenge_game = ChallengeGame(
            challenge_id=challenge_id,
            game_id=new_game.id,
            difficulty='easy'
        )
        db.session.add(new_challenge_game)
        
        db.session.commit()
        
        return redirect(url_for('main.continue_challenge', 
                              progress_id=progress.id))
        
    except Exception as e:
        db.session.rollback()
        import traceback
        print(traceback.format_exc())
        flash(f'Error starting challenge: {str(e)}', 'error')
        return redirect(url_for('main.home'))

@bp.route('/challenge/progress/<int:progress_id>/continue')
@login_required
def continue_challenge(progress_id):
    try:
        # Find progress
        progress = ChallengeProgress.query.filter_by(
            id=progress_id,
            user_id=current_user.id
        ).first_or_404()
        
        # Get the challenge game
        challenge_game = ChallengeGame.query.filter_by(
            challenge_id=progress.challenge_id,
            difficulty=progress.current_difficulty
        ).first_or_404()
        
        # Get template game details
        template_game = Game.query.get(challenge_game.game_id)
        
        # Find user's game instance
        user_games = Game.query.filter_by(
            creator_id=current_user.id
        ).all()
        for game in user_games:
            print(f"  - Game ID: {game.id}, Original ID: {game.original_game_id}")

        # Revert to original query with slight modification
        user_game = Game.query.filter_by(
            creator_id=current_user.id,
            original_game_id=challenge_game.game_id
        ).first()

        if not user_game:
            # If not found, try finding by template's original game ID
            user_game = Game.query.filter_by(
                creator_id=current_user.id,
                original_game_id=template_game.original_game_id
            ).first_or_404()
        
        # Before redirect, let's verify the game exists
        game_exists = Game.query.get(user_game.id)
        if not game_exists:
            raise ValueError(f"Game {user_game.id} not found")

        return redirect(url_for('main.play_game', 
                              game_id=user_game.id))
        
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        print(f"  - Progress ID: {progress_id}")
        print(f"  - User ID: {current_user.id}")
        if 'progress' in locals():
            print(f"  - Challenge ID: {progress.challenge_id}")
            print(f"  - Difficulty: {progress.current_difficulty}")
        if 'challenge_game' in locals():
            print(f"  - Challenge Game ID: {challenge_game.id}")
            print(f"  - Template Game ID: {challenge_game.game_id}")
        flash(f'Error continuing challenge: {str(e)}', 'error')
        return redirect(url_for('main.home'))

@bp.route('/challenge/progress/<int:progress_id>')
@login_required
def view_challenge_summary(progress_id):
    try:
        progress = ChallengeProgress.query.get_or_404(progress_id)
        
        # Verify ownership
        if progress.user_id != current_user.id:
            flash('Unauthorized access', 'error')
            return redirect(url_for('main.home'))
        
        # Get all game sessions for this challenge progress
        sessions = []
        if progress.easy_session_id:
            easy_session = GameSession.query.get(progress.easy_session_id)
            if easy_session:
                sessions.append(easy_session)
        if progress.medium_session_id:
            medium_session = GameSession.query.get(progress.medium_session_id)
            if medium_session:
                sessions.append(medium_session)
        if progress.hard_session_id:
            hard_session = GameSession.query.get(progress.hard_session_id)
            if hard_session:
                sessions.append(hard_session)

        # Get challenge leaderboard
        challenge_leaderboard = db.session.query(
            User,
            db.func.sum(GameSession.total_points).label('total_points')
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
            ChallengeProgress.challenge_id == progress.challenge_id,
            db.or_(
                User.share_profile == True,
                User.id == current_user.id
            )
        ).group_by(
            User.id
        ).order_by(
            db.desc('total_points')
        ).limit(20).all()
        
        filter_type = request.args.get('filter', 'global')
        challenge_leaderboard = game_manager.get_challenge_leaderboard(
            progress.challenge_id,
            filter_type=filter_type
        )
        
        return render_template('challenge_summary.html',
                            progress=progress,
                            sessions=sessions,
                            challenge_leaderboard=challenge_leaderboard)
        
    except Exception as e:
        flash(f'Error viewing challenge summary: {str(e)}', 'error')
        return redirect(url_for('main.home'))

@bp.route('/game/<int:game_id>')
@login_required
def play_game(game_id):
    
    # First, verify this game is being accessed through a valid challenge
    game = Game.query.get_or_404(game_id)
    challenge_game = ChallengeGame.query.filter_by(game_id=game_id).first()
    
    if not challenge_game:
        flash('Invalid access. Please start from the challenge page.', 'error')
        return redirect(url_for('main.home'))
    
    challenge = challenge_game.challenge
    
    # Verify user has a valid challenge progress
    challenge_progress = ChallengeProgress.query.filter_by(
        challenge_id=challenge.id,
        user_id=current_user.id
    ).first()
    
    if not challenge_progress:
        flash('Please start this challenge from the home page.', 'error')
        return redirect(url_for('main.home'))
    
    # Get or create session
    try:
        session = GameSession.query.filter_by(
            game_id=game_id,
            user_id=current_user.id
        ).order_by(GameSession.started_at.desc()).first()
        
        if not session:
            session = game_manager.start_session(game_id, current_user.id)
    
    except ValueError as e:
        print(f"[SESSION ERROR] {str(e)}")
        flash(str(e), 'error')
        return redirect(url_for('main.home'))
    
    # Get completed categories
    completed_categories = [
        attempt.category_id 
        for attempt in session.attempts 
        if attempt.is_correct
    ]
    
    # Get defeated categories
    defeated_categories = [
        category.id
        for category in game.categories
        if CategoryAttempt.query.filter_by(
            session_id=session.id,
            category_id=category.id
        ).count() >= 3 and category.id not in completed_categories
    ]
    
    # Calculate total progress
    total_progress = len(completed_categories) + len(defeated_categories)
    
    # Get stats for completed and defeated categories
    category_stats = {}
    
    # Stats for completed categories
    for category_id in completed_categories:
        attempts = CategoryAttempt.query.filter_by(
            session_id=session.id,
            category_id=category_id
        ).all()
        
        correct_attempt = next(a for a in attempts if a.is_correct)
        
        category_stats[category_id] = {
            'points': correct_attempt.points_earned,
            'attempts': len(attempts),
            'avg_attempt': sum(a.attempt_number for a in attempts) / len(attempts)
        }
    
    # Stats for defeated categories
    for category_id in defeated_categories:
        attempts = CategoryAttempt.query.filter_by(
            session_id=session.id,
            category_id=category_id
        ).all()
        
        category_stats[category_id] = {
            'points': 0,
            'attempts': len(attempts),
            'avg_attempt': sum(a.attempt_number for a in attempts) / len(attempts)
        }
    
    # Calculate if user can advance
    can_advance = False
    next_difficulty = None
    if session.completed and len(completed_categories) >= 4:  # 4/5 correct needed
        if game.difficulty == 'easy':
            can_advance = True
            next_difficulty = 'medium'
        elif game.difficulty == 'medium':
            can_advance = True
            next_difficulty = 'hard'
    
    filter_type = request.args.get('filter', 'global')
    challenge_leaderboard = game_manager.get_challenge_leaderboard(
        challenge.id,
        filter_type=filter_type
    )

    return render_template('game.html',
                         game=game,
                         session=session,
                         challenge=challenge,
                         challenge_progress=challenge_progress,
                         completed_categories=completed_categories,
                         defeated_categories=defeated_categories,
                         total_progress=total_progress,
                         category_stats=category_stats,
                         correct_categories=len(completed_categories),
                         can_advance=can_advance,
                         next_difficulty=next_difficulty,
                         challenge_leaderboard=challenge_leaderboard,
                         active_category_id=None)

# ADDED: Anti-spoofing changes for the above route (Isaac's hack)
@bp.route('/game/attempt', methods=['POST'])
@login_required
def make_attempt():
    try:
        data = request.get_json()
        category_id = data.get('category_id')
        selected_answer = data.get('selected_answer')
        # We no longer need attempt_number from client
        
        if not all([category_id, selected_answer]):
            return jsonify({
                'success': False,
                'error': 'Missing required fields'
            }), 400

        # Get category and validate
        category = Category.query.get(category_id)
        if not category:
            return jsonify({
                'success': False,
                'error': 'Invalid category'
            }), 400

        # Get current session
        session = GameSession.query.filter_by(
            game_id=category.game_id,
            user_id=current_user.id,
            completed=False
        ).first()
        
        if not session:
            return jsonify({
                'success': False,
                'error': 'No active session found'
            }), 400

        # Count existing attempts and validate
        existing_attempts = CategoryAttempt.query.filter_by(
            session_id=session.id,
            category_id=category_id
        ).count()
        
        if existing_attempts >= 3:
            return jsonify({
                'success': False, 
                'error': 'Maximum attempts reached'
            }), 400
            
        # Calculate real attempt number
        attempt_number = existing_attempts + 1

        result = game_manager.submit_attempt(
            category_id=category_id,
            selected_answer=selected_answer,
            attempt_number=attempt_number  # Server-calculated number
        )
        
        # If this was the final category, calculate bonuses and include timing data
        if result.get('game_completed'):
            session = GameSession.query.get(result['session_id'])
            game_manager.calculate_and_award_bonuses(session)
            
            # Refresh bonus data after calculation
            result['bonus_data'] = {
                'perfect_score_bonus': session.perfect_score_bonus,
                'speed_bonus': session.speed_bonus,
                'total_bonus_points': session.total_bonus_points
            }
            
            # Add timing data if available
            if session and session.first_attempt_at:
                result['timing_data'] = {
                    'first_attempt': session.first_attempt_at.isoformat(),
                    'completion_time': (datetime.utcnow() - session.first_attempt_at).total_seconds()
                }
            
        return jsonify(result)
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@bp.route('/game/<int:game_id>/leaderboard')
def game_leaderboard(game_id):
    filter_type = request.args.get('filter', 'global')
    
    try:
        game = Game.query.get_or_404(game_id)
        
        # Get base leaderboard with optional team filter
        if filter_type == 'team' and current_user.is_authenticated:
            team_members = current_user.get_team_network()
            team_members.append(current_user.id)
            leaderboard = game_manager.get_leaderboard(game_id, user_ids=team_members)
        else:
            leaderboard = game_manager.get_leaderboard(game_id)
        
        # Ensure current user's completed session is included
        if current_user.is_authenticated:
            current_session = GameSession.query.filter_by(
                game_id=game_id,
                user_id=current_user.id,
                completed=True
            ).first()
            
            if current_session:
                # Check if user is already in leaderboard
                user_in_leaderboard = any(player.id == current_user.id for player, _, _ in leaderboard)
                
                if not user_in_leaderboard:
                    leaderboard.append((current_user, current_session.total_points, current_session.completed_at))
                    # Sort leaderboard by points
                    leaderboard.sort(key=lambda x: x[1], reverse=True)
        
        leaderboard_data = [{
            'name': player.name,
            'profile_pic': player.profile_pic,
            'points': points,
            'rank': idx + 1,
            'completed_at': completed_at.isoformat() if completed_at else None
        } for idx, (player, points, completed_at) in enumerate(leaderboard)]
        
        return jsonify(leaderboard_data)
    except Exception as e:
        return jsonify([]), 200

@bp.route('/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        flash('Unauthorized access', 'error')
        return redirect(url_for('main.home'))
    
    subjects = db.session.query(
        Subject,
        db.func.max(Challenge.publish_date).label('latest_publish_date')
    ).outerjoin(
        Challenge
    ).group_by(
        Subject
    ).order_by(
        db.func.max(Challenge.publish_date).desc().nullslast()
    ).all()
    
    # Get votable challenges for the admin interface
    votable_challenges = VotableChallenge.query.order_by(VotableChallenge.created_at.desc()).all()
    
    # Get upcoming challenges with their original template games only
    upcoming_challenges = db.session.query(Challenge)\
        .filter(Challenge.publish_date >= date.today())\
        .all()

    # For each challenge, get only the original template games
    for challenge in upcoming_challenges:
        challenge.template_games = db.session.query(ChallengeGame)\
            .join(Game)\
            .filter(
                ChallengeGame.challenge_id == challenge.id,
                Game.creator_id == current_user.id,  # Admin-created template games
                Game.original_game_id.is_(None)  # Only original games, not player copies
            )\
            .all()
    
    # Get private challenges
    private_challenges = Challenge.query.filter_by(status='private').all()
    
    return render_template('admin.html',
                         subjects=subjects,
                         upcoming_challenges=upcoming_challenges,
                         private_challenges=private_challenges,
                         votable_challenges=votable_challenges)

@bp.route('/stats')
@login_required
def user_stats():
    stats = game_manager.get_user_stats(current_user.id)
    return jsonify(stats)

@bp.route('/game/<int:game_id>/share', methods=['POST'])
@login_required
def create_share_code(game_id):
    """Generate or retrieve share code for a game"""
    game = Game.query.get_or_404(game_id)
    share_type = request.json.get('share_type', 'private')
    
    if share_type not in ['private', 'global']:
        share_type = 'private'
    
    try:
        if not game.share_code:
            game.share_code = game_manager.generate_share_code()
        
        game.share_type = share_type
        db.session.commit()
        
        return jsonify({
            'success': True,
            'share_code': game.share_code,
            'share_type': game.share_type
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
    
@bp.route('/game/<int:game_id>/category/<int:category_id>')
@login_required
def get_category_details(game_id, category_id):
    try:
        category = Category.query.get_or_404(category_id)
        session = GameSession.query.filter_by(
            game_id=game_id,
            user_id=current_user.id
        ).first()
        
        # Get difficulty config
        difficulty_config = {
            'easy': {'deduction': 10},
            'medium': {'deduction': 20},
            'hard': {'deduction': 30}
        }[category.game.difficulty]
        
        if not session:
            return jsonify({
                'success': False,
                'error': 'No active session found'
            }), 404

        # Get previous attempts
        category_attempts = [
            {
                'selected_answer': attempt.selected_answer,
                'is_correct': attempt.is_correct,
                'points_earned': attempt.points_earned,
                'attempt_number': attempt.attempt_number,
                'created_at': attempt.created_at.isoformat(),
                'formatted_time': timeago(attempt.created_at),
                'point_deduction': difficulty_config['deduction']
            }
            for attempt in session.attempts 
            if attempt.category_id == category_id
        ]

        return jsonify({
            'success': True,
            'category': {
                'id': category.id,
                'name': category.name,
                'question': category.question,  # Include the question
                'answer': category.answer,
                'answer_choices': category.answer_choices,
                'attempts': category_attempts,
                'point_deduction': difficulty_config['deduction']
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@bp.route('/game/<int:game_id>/complete', methods=['POST'])
@login_required
def complete_game(game_id):
    try:
        session = GameSession.query.filter_by(
            game_id=game_id,
            user_id=current_user.id
        ).order_by(GameSession.started_at.desc()).first_or_404()
        
        if not session.completed:
            # Calculate and award bonuses before marking complete
            # game_manager.calculate_and_award_bonuses(session) LANCE
            session.completed = True
            session.completed_at = datetime.utcnow()
            db.session.commit()
        
        return jsonify({
            'success': True,
            'progressId': session.challenge_progress_id,
            'difficulty': session.difficulty,
            'bonus_data': {
                'perfect_score_bonus': session.perfect_score_bonus,
                'speed_bonus': session.speed_bonus,
                'total_bonus_points': session.total_bonus_points
            },
            'message': 'Game completed successfully!'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
    
@bp.route('/game/shared/<share_code>')
def play_shared_game(share_code):
    """Handle playing a shared game"""
    try:
        game = Game.query.filter_by(share_code=share_code).first_or_404()
        
        if not current_user.is_authenticated:
            from flask import session as flask_session
            flask_session['next'] = url_for('main.play_shared_game', share_code=share_code)
            return redirect(url_for('auth.login'))
        
        # Check if user has already started this game
        existing_session = game_manager.get_session(game.id, current_user.id)
        if existing_session:
            flash('You have already started this game!', 'warning')
            return redirect(url_for('main.play_game', game_id=existing_session.game_id))

        # If no existing session, proceed with game creation/session
        if game.share_type == 'global':
            game_session = game_manager.start_session(game.id, current_user.id)
            new_game_id = game.id
        else:
            new_game = game_manager.create_game(
                subject_id=game.subject_id,
                creator_id=current_user.id,
                difficulty=game.difficulty,
                original_game_id=game.id
            )
            game_session = game_manager.start_session(new_game.id, current_user.id)
            new_game_id = new_game.id
            
        return redirect(url_for('main.play_game', game_id=new_game_id))
        
    except Exception as e:
        print(f"Exception type: {type(e)}")
        import traceback
        print(traceback.format_exc())
        flash('Error starting shared game. Please try again.', 'error')
        return redirect(url_for('main.home'))

@bp.route('/game/<int:game_id>/share-settings', methods=['POST'])
@login_required
def update_share_settings(game_id):
    """Update game sharing settings"""
    game = Game.query.get_or_404(game_id)
    
    # Only creator can change share settings
    if game.creator_id != current_user.id:
        return jsonify({
            'success': False,
            'error': 'Unauthorized'
        }), 403
    
    share_type = request.json.get('share_type')
    if share_type not in ['private', 'global']:
        return jsonify({
            'success': False,
            'error': 'Invalid share type'
        }), 400
    
    try:
        game = game_manager.set_share_type(game_id, share_type)
        return jsonify({
            'success': True,
            'share_type': game.share_type
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
        
@bp.route('/game/<int:game_id>/played', methods=['POST'])
@login_required
def track_shared_game_played(game_id):
    try:
        game = Game.query.get_or_404(game_id)
        
        # Record play event
        play = GamePlay(
            game_id=game_id,
            player_id=current_user.id,
            played_at=datetime.utcnow()
        )
        db.session.add(play)
        db.session.commit()

        return jsonify({'success': True})

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@bp.route('/leaderboard')
def global_leaderboard():
    """Get global or team leaderboard"""
    try:
        filter_type = request.args.get('filter', 'global')
        time_span = request.args.get('span', 'all-time')
        
        base_query = db.session.query(
            User,
            (db.func.sum(GameSession.total_points) + 
            db.func.coalesce(
                db.session.query(db.func.sum(ChallengeProgress.no_hints_bonus))
                .filter(
                    ChallengeProgress.user_id == User.id,
                    ChallengeProgress.completed == True
                ).scalar_subquery(),
                0
            )
            ).label('points')
        ).join(
            GameSession
        )
        
        base_query = base_query.filter(
            db.or_(
                User.share_profile == True,
                User.id == current_user.id if current_user.is_authenticated else False
            )
        )

        # Add time span filter
        if time_span == '7-day':
            seven_days_ago = datetime.utcnow() - timedelta(days=7)
            base_query = base_query.filter(GameSession.completed_at >= seven_days_ago)

        # Add team filtering if requested
        if filter_type == 'team' and current_user.is_authenticated:
            team_members = current_user.get_team_network()
            team_members.append(current_user.id)
            base_query = base_query.filter(User.id.in_(team_members))

        # Group by after all filters
        base_query = base_query.group_by(
            User.id, User.name, User.email, User.profile_pic, 
            User.last_login, User.role, User.auth_type, User.referral_code
        ).order_by(
            # Order by the complete points calculation
            (db.func.sum(GameSession.total_points) + 
            db.func.coalesce(
                db.session.query(db.func.sum(ChallengeProgress.no_hints_bonus))
                .filter(
                    ChallengeProgress.user_id == User.id,
                    ChallengeProgress.completed == True
                ).scalar_subquery(),
                0
            )).desc()
        )

        # Get top 10 BEFORE checking user rank
        leaderboard = base_query.limit(10).all()
        
        leaderboard_data = [{
            'name': player.name,
            'profile_pic': player.profile_pic,
            'points': int(points or 0),
            'rank': idx + 1,
            'is_current_user': current_user.is_authenticated and player.id == current_user.id
        } for idx, (player, points) in enumerate(leaderboard)]

        # If authenticated user isn't in top 20, get their rank from the UNLIMITED query
        if current_user.is_authenticated and not any(d['is_current_user'] for d in leaderboard_data):
            user_rank_query = base_query.having(User.id == current_user.id)  # No limit here
            user_rank = user_rank_query.first()
            
            if user_rank:
                # Count how many scores are higher than the user's
                rank_count = base_query.having(
                    (db.func.sum(GameSession.total_points) + 
                    db.func.coalesce(
                        db.session.query(db.func.sum(ChallengeProgress.no_hints_bonus))
                        .filter(
                            ChallengeProgress.user_id == User.id,
                            ChallengeProgress.completed == True
                        ).scalar_subquery(),
                        0
                    )) > user_rank[1]
                ).count()
                
                leaderboard_data.append({
                    'name': current_user.name,
                    'profile_pic': current_user.profile_pic,
                    'points': int(user_rank[1] or 0),
                    'rank': rank_count + 1,
                    'is_current_user': True
                })
        
        return jsonify(leaderboard_data)
        
    except Exception as e:
        print(f"Leaderboard error: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return jsonify({'error': str(e)}), 500

@bp.route('/admin/challenge/questions/<difficulty>', methods=['POST'])
@login_required
def generate_difficulty_questions(difficulty):
    try:
        # Get stored challenge data
        pending_challenge = session.get('pending_challenge')
        if not pending_challenge:
            return jsonify({'success': False, 'error': 'No pending challenge found'}), 400

        # Get previously generated categories
        previous_categories = TempGeneratedCategories.query.filter_by(
            user_id=current_user.id
        ).order_by(TempGeneratedCategories.created_at).all()
        
        # Build previous content
        used_content = []
        for prev in previous_categories:
            if prev.difficulty == difficulty:
                break
            for cat in prev.categories:
                used_content.append(f"{cat['answer']} ({cat['name']})")

        previous_content = ""
        if used_content:
            previous_content = "\nPreviously used topics/answers (AVOID THESE):\n" + \
                "\n".join(f"- {item}" for item in used_content)

        # Generate categories
        categories = generate_categories(
            subject=pending_challenge['title'],
            subject_description=pending_challenge['description'],
            difficulty=difficulty,
            count=5,
            difficulty_framework=pending_challenge['framework'],
            previous_content=previous_content
        )

        # Store in database instead of session
        temp_cats = TempGeneratedCategories(
            user_id=current_user.id,
            difficulty=difficulty,
            categories=categories
        )
        db.session.add(temp_cats)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error generating {difficulty} questions: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/admin/challenge', methods=['POST'])
@login_required
def create_challenge():
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        # Get stored challenge data
        pending_challenge = session.pop('pending_challenge', None)
        if not pending_challenge:
            return jsonify({'success': False, 'error': 'Missing challenge data'}), 400
        
        # Get stored categories from database
        temp_categories = TempGeneratedCategories.query.filter_by(
            user_id=current_user.id
        ).order_by(TempGeneratedCategories.created_at).all()
        
        generated_categories = {
            cat.difficulty: cat.categories 
            for cat in temp_categories
        }
        
        if not pending_challenge or not generated_categories:
            return jsonify({'success': False, 'error': 'Missing challenge data'}), 400
        
        title = pending_challenge['title']
        description = pending_challenge['description']
        publish_date = pending_challenge['publish_date']
        
        # Create subject and challenge
        subject = Subject(name=title, description=description)
        db.session.add(subject)
        db.session.flush()
        
        challenge = Challenge(
            subject_id=subject.id,
            publish_date=date.fromisoformat(publish_date),
            status='draft'
        )
        db.session.add(challenge)
        db.session.flush()
        
        # Create games for each difficulty
        difficulties = ['easy', 'medium', 'hard']
        for difficulty in difficulties:
            if difficulty not in generated_categories:
                raise ValueError(f"Missing categories for {difficulty} difficulty")
                
            game = Game(
                subject_id=subject.id,
                creator_id=current_user.id,
                difficulty=difficulty
            )
            db.session.add(game)
            db.session.flush()
            
            # Create categories
            categories = generated_categories[difficulty]
            for i, cat_data in enumerate(categories, 1):
                category = Category(
                    game_id=game.id,
                    name=cat_data['name'],
                    question=cat_data['question'],
                    answer=cat_data['answer'],
                    answer_choices=cat_data['answer_choices'],
                    hint=cat_data['hint'],
                    order=i
                )
                db.session.add(category)
            
            # Create ChallengeGame record
            challenge_game = ChallengeGame(
                challenge_id=challenge.id,
                game_id=game.id,
                difficulty=difficulty
            )
            db.session.add(challenge_game)
        
        # Clean up temp categories
        TempGeneratedCategories.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error creating challenge: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/admin/challenge/framework', methods=['POST'])
@login_required
def create_challenge_framework():
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        data = request.get_json()
        title = data.get('title')
        description = data.get('description')
        
        if not title:
            return jsonify({'success': False, 'error': 'Challenge title is required'}), 400

        # Generate framework using OpenAI
        framework = generate_difficulty_framework(
            subject_title=title,
            subject_description=description
        )
        
        # Store in session for use in question generation
        session['pending_challenge'] = {
            'title': title,
            'description': description,
            'publish_date': data.get('publish_date'),
            'framework': framework
        }
        
        return jsonify({
            'success': True,
            'framework': framework
        })
        
    except Exception as e:
        print(f"Error creating framework: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/admin/challenge/<int:challenge_id>')
@login_required
def preview_challenge(challenge_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
    challenge = Challenge.query.get_or_404(challenge_id)
    games = ChallengeGame.query.filter_by(challenge_id=challenge_id).all()
    
    return jsonify({
        'success': True,
        'challenge': {
            'id': challenge.id,
            'subject': challenge.subject.name,
            'publish_date': challenge.publish_date.isoformat(),
            'status': challenge.status,
            'games': [{
                'id': game.id,
                'difficulty': game.difficulty,
                'categories': game.categories
            } for game in games]
        }
    })

@bp.route('/admin/challenge/<int:challenge_id>/regenerate', methods=['POST'])
@login_required
def regenerate_challenge_game(challenge_id):
    if current_user.role != 'admin':
        flash('Unauthorized access', 'error')
        return redirect(url_for('main.admin_dashboard'))
        
    try:
        difficulty = request.form.get('difficulty')
        
        if not difficulty or difficulty not in ['easy', 'medium', 'hard']:
            flash('Invalid difficulty level', 'error')
            return redirect(url_for('main.admin_dashboard'))
            
        challenge = Challenge.query.get_or_404(challenge_id)
        challenge_game = ChallengeGame.query.filter_by(
            challenge_id=challenge_id,
            difficulty=difficulty
        ).first_or_404()
        
        # Generate new categories
        new_categories = generate_categories(
            subject=challenge.subject.name,
            subject_description=challenge.subject.description,
            difficulty=difficulty,
            count=5
            # previous_questions=previous_questions  # Pass existing questions
        )
        
        # Delete existing categories
        Category.query.filter_by(game_id=challenge_game.game_id).delete()
        
        # Create new categories
        for i, cat_data in enumerate(new_categories, 1):
            category = Category(
                game_id=challenge_game.game_id,
                name=cat_data['name'],
                question=cat_data['question'],
                answer=cat_data['answer'],
                answer_choices=cat_data['answer_choices'],
                hint=cat_data['hint'],
                order=i
            )
            db.session.add(category)
            
        db.session.commit()
        flash(f'{difficulty.capitalize()} difficulty questions regenerated successfully!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error regenerating questions: {str(e)}', 'error')
    
    return redirect(url_for('main.admin_dashboard'))

@bp.route('/admin/challenge/<int:challenge_id>/publish', methods=['POST'])
@login_required
def publish_challenge(challenge_id):
    if current_user.role != 'admin':
        flash('Unauthorized access', 'error')
        return redirect(url_for('main.admin_dashboard'))
        
    try:
        challenge = Challenge.query.get_or_404(challenge_id)
        challenge.status = 'published'
        db.session.commit()
        
        flash('Challenge published successfully!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error publishing challenge: {str(e)}', 'error')
    
    return redirect(url_for('main.admin_dashboard'))

@bp.route('/admin/challenge/<int:challenge_id>/publish-private', methods=['POST'])
@login_required
def publish_challenge_privately(challenge_id):
    if current_user.role != 'admin':
        flash('Unauthorized access', 'error')
        return redirect(url_for('main.admin_dashboard'))
        
    try:
        challenge = Challenge.query.get_or_404(challenge_id)
        challenge.status = 'private'
        db.session.commit()
        
        flash('Challenge published privately!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error publishing challenge: {str(e)}', 'error')
    
    return redirect(url_for('main.admin_dashboard'))

@bp.route('/admin/subject/<int:subject_id>', methods=['DELETE'])
@login_required
def delete_subject(subject_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        subject = Subject.query.get_or_404(subject_id)
        
        # Get all games for this subject
        games = Game.query.filter_by(subject_id=subject_id).all()
        game_ids = [g.id for g in games]
        
        # Get all challenges for this subject
        challenges = Challenge.query.filter_by(subject_id=subject_id).all()
        challenge_ids = [c.id for c in challenges]

        if game_ids:
            # First, update challenge_progress records to remove session references
            ChallengeProgress.query.filter(
                db.or_(
                    ChallengeProgress.easy_session_id.in_(
                        GameSession.query.filter(GameSession.game_id.in_(game_ids)).with_entities(GameSession.id)
                    ),
                    ChallengeProgress.medium_session_id.in_(
                        GameSession.query.filter(GameSession.game_id.in_(game_ids)).with_entities(GameSession.id)
                    ),
                    ChallengeProgress.hard_session_id.in_(
                        GameSession.query.filter(GameSession.game_id.in_(game_ids)).with_entities(GameSession.id)
                    )
                )
            ).update({
                'easy_session_id': None,
                'medium_session_id': None,
                'hard_session_id': None
            }, synchronize_session=False)

            # Delete in this order:
            # 1. Category attempts
            CategoryAttempt.query.filter(
                CategoryAttempt.category_id.in_(
                    Category.query.filter(Category.game_id.in_(game_ids)).with_entities(Category.id)
                )
            ).delete(synchronize_session=False)
            
            # 2. Categories
            Category.query.filter(Category.game_id.in_(game_ids)).delete(synchronize_session=False)
            
            # 3. Game sessions
            GameSession.query.filter(GameSession.game_id.in_(game_ids)).delete(synchronize_session=False)

        if challenge_ids:
            # 4. Challenge progress (delete before challenge games and challenges)
            ChallengeProgress.query.filter(
                ChallengeProgress.challenge_id.in_(challenge_ids)
            ).delete(synchronize_session=False)
            
            # 5. Challenge games
            ChallengeGame.query.filter(
                ChallengeGame.challenge_id.in_(challenge_ids)
            ).delete(synchronize_session=False)
            
            # 6. Challenges
            Challenge.query.filter(Challenge.id.in_(challenge_ids)).delete(synchronize_session=False)

        if game_ids:
            # 7. Games
            Game.query.filter(Game.id.in_(game_ids)).delete(synchronize_session=False)

        # Finally delete the subject
        db.session.delete(subject)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting subject: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/admin/challenge/<int:challenge_id>', methods=['DELETE'])
@login_required
def delete_challenge(challenge_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        challenge = Challenge.query.get_or_404(challenge_id)
        
        # Check if challenge has any active progress
        has_progress = ChallengeProgress.query.filter_by(challenge_id=challenge_id).first()
        if has_progress:
            return jsonify({
                'success': False,
                'error': 'Cannot delete: Challenge has active or completed progress'
            }), 400

        # Get all challenge games
        challenge_games = ChallengeGame.query.filter_by(challenge_id=challenge_id).all()
        
        for challenge_game in challenge_games:
            game = challenge_game.game
            
            # Delete categories and their attempts
            for category in game.categories:
                CategoryAttempt.query.filter_by(category_id=category.id).delete()
            Category.query.filter_by(game_id=game.id).delete()
            
            # Delete game sessions
            GameSession.query.filter_by(game_id=game.id).delete()
            
            # Delete the game
            db.session.delete(game)
            
            # Delete the challenge game
            db.session.delete(challenge_game)
        
        # Finally delete the challenge
        db.session.delete(challenge)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting challenge: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/admin/private-challenge/<int:challenge_id>', methods=['DELETE'])
@login_required
def delete_private_challenge(challenge_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        challenge = Challenge.query.get_or_404(challenge_id)
        
        # Get all challenge games
        challenge_games = ChallengeGame.query.filter_by(challenge_id=challenge_id).all()
        
        for challenge_game in challenge_games:
            game = challenge_game.game
            
            # Delete categories and their attempts
            for category in game.categories:
                CategoryAttempt.query.filter_by(category_id=category.id).delete()
            Category.query.filter_by(game_id=game.id).delete()
            
            # Delete game sessions (but preserve the user records)
            GameSession.query.filter_by(game_id=game.id).delete()
            
            # Delete the game
            db.session.delete(game)
            
            # Delete the challenge game
            db.session.delete(challenge_game)
        
        # Delete challenge progress (but preserve user records)
        ChallengeProgress.query.filter_by(challenge_id=challenge_id).delete()
        
        # Finally delete the challenge
        db.session.delete(challenge)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting private challenge: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/challenge/progress/<int:progress_id>/advance', methods=['POST'])
@login_required
def advance_difficulty(progress_id):
    try:
        data = request.get_json()
        next_difficulty = data.get('next_difficulty')
        
        if not next_difficulty:
            return jsonify({'success': False, 'error': 'Missing next difficulty'}), 400
            
        progress = ChallengeProgress.query.get_or_404(progress_id)
        
        # Verify ownership
        if progress.user_id != current_user.id:
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403
            
        # Get template game for next difficulty
        template_challenge_game = ChallengeGame.query.filter_by(
            challenge_id=progress.challenge_id,
            difficulty=next_difficulty
        ).first_or_404()
        
        # Create new game instance for this user at the next difficulty
        new_game = game_manager.create_game(
            subject_id=template_challenge_game.game.subject_id,
            creator_id=current_user.id,
            difficulty=next_difficulty,
            original_game_id=template_challenge_game.game_id
        )
        
        # Create new challenge game entry for this user's instance
        new_challenge_game = ChallengeGame(
            challenge_id=progress.challenge_id,
            game_id=new_game.id,
            difficulty=next_difficulty
        )
        db.session.add(new_challenge_game)
        
        # Update progress
        progress.current_difficulty = next_difficulty
        db.session.commit()
        
        return jsonify({
            'success': True,
            'redirect': url_for('main.play_game', game_id=new_game.id)
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/challenge/progress/<int:progress_id>/complete', methods=['POST'])
@login_required
def complete_difficulty(progress_id):
    try:
        data = request.get_json()
        difficulty = data.get('difficulty')
        
        if not difficulty:
            return jsonify({'success': False, 'error': 'Missing difficulty'}), 400
            
        progress = ChallengeProgress.query.get_or_404(progress_id)
        
        # Verify ownership
        if progress.user_id != current_user.id:
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403

        # First find the template challenge game to get the original game
        template_challenge_game = ChallengeGame.query.filter_by(
            challenge_id=progress.challenge_id,
            difficulty=difficulty
        ).first_or_404()
        
        # Then find the user's specific game instance
        user_game = Game.query.filter_by(
            creator_id=current_user.id,
            original_game_id=template_challenge_game.game_id
        ).first_or_404()
        
        # Get the user's game session
        session = GameSession.query.filter_by(
            game_id=user_game.id,
            user_id=current_user.id
        ).order_by(GameSession.started_at.desc()).first_or_404()

        # Calculate actual values from database
        correct_count = CategoryAttempt.query.filter_by(
            session_id=session.id,
            is_correct=True
        ).count()

        points = sum(
            attempt.points_earned 
            for attempt in CategoryAttempt.query.filter_by(session_id=session.id)
        )
        
        # Mark session as completed
        session.completed = True
        session.completed_at = datetime.utcnow()

        # Update current session's specific data FIRST
        if difficulty == 'easy':
            progress.easy_session_id = session.id
            progress.easy_score = points + session.total_bonus_points
            progress.easy_correct = correct_count
            if correct_count < 4:
                progress.completed = True
                progress.completed_at = datetime.utcnow()
        elif difficulty == 'medium':
            progress.medium_session_id = session.id
            progress.medium_score = points + session.total_bonus_points
            progress.medium_correct = correct_count
            if correct_count < 4:
                progress.completed = True
                progress.completed_at = datetime.utcnow()
        elif difficulty == 'hard':
            progress.hard_session_id = session.id
            progress.hard_score = points + session.total_bonus_points
            progress.hard_correct = correct_count
            progress.completed = True
            progress.completed_at = datetime.utcnow()

        # THEN get and update any missing session IDs from previous difficulties
        completed_sessions = GameSession.query.filter(
            GameSession.challenge_progress_id == progress_id,
            GameSession.completed == True,
            GameSession.id != session.id  # Exclude current session
        ).all()
        
        # Fill in any missing session IDs
        for completed_session in completed_sessions:
            if completed_session.difficulty == 'easy' and not progress.easy_session_id:
                progress.easy_session_id = completed_session.id
                progress.easy_score = completed_session.total_points
                progress.easy_correct = CategoryAttempt.query.filter_by(
                    session_id=completed_session.id,
                    is_correct=True
                ).count()
            elif completed_session.difficulty == 'medium' and not progress.medium_session_id:
                progress.medium_session_id = completed_session.id
                progress.medium_score = completed_session.total_points
                progress.medium_correct = CategoryAttempt.query.filter_by(
                    session_id=completed_session.id,
                    is_correct=True
                ).count()
            elif completed_session.difficulty == 'hard' and not progress.hard_session_id:
                progress.hard_session_id = completed_session.id
                progress.hard_score = completed_session.total_points
                progress.hard_correct = CategoryAttempt.query.filter_by(
                    session_id=completed_session.id,
                    is_correct=True
                ).count()
            
        # Add vote awarding logic here
        if progress.completed:  # Only award votes when challenge is fully completed
            # Check if this is user's first ever challenge completion
            is_first_completion = not ChallengeProgress.query.filter(
                ChallengeProgress.user_id == current_user.id,
                ChallengeProgress.completed == True,
                ChallengeProgress.id != progress_id  # Exclude current progress
            ).first()

            # Award votes
            current_user.award_completion_votes(is_first_completion=is_first_completion)
            
        db.session.commit()
        
        return jsonify({
            'success': True,
            'total_score': progress.total_score,
            'bonus_data': {
                'perfect_score_bonus': session.perfect_score_bonus,
                'speed_bonus': session.speed_bonus,
                'total_bonus_points': session.total_bonus_points,
                'no_hints_bonus': progress.no_hints_bonus if progress.completed else 0
            },
            'correct_count': correct_count,
            'challenge_completed': progress.completed
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/game/hint/<int:category_id>', methods=['POST'])
@login_required
def get_category_hint(category_id):
    try:
        # Get the category and verify it exists
        category = Category.query.get_or_404(category_id)
        
        # Get the current game session
        session = GameSession.query.filter_by(
            game_id=category.game_id,
            user_id=current_user.id,
            completed=False
        ).first()
        
        if not session:
            return jsonify({
                'success': False,
                'error': 'No active game session found'
            }), 404

        # Get challenge progress
        progress = ChallengeProgress.query.get(session.challenge_progress_id)
        if not progress:
            return jsonify({
                'success': False,
                'error': 'No challenge progress found'
            }), 404

        # Check if hints are available
        if progress.hints_remaining <= 0:
            return jsonify({
                'success': False,
                'error': 'No hints remaining'
            }), 400

        # Check if hint was already used for this difficulty
        current_difficulty = category.game.difficulty
        if progress.hints_used.get(current_difficulty):
            return jsonify({
                'success': False,
                'error': f'Hint already used for {current_difficulty} difficulty'
            }), 400

        # Update hint usage
        progress.hints_remaining -= 1
        progress.hints_used[current_difficulty] = True
        
        # Flag the JSON field as modified
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(progress, 'hints_used')
        
        db.session.commit()

        return jsonify({
            'success': True,
            'hint': category.hint,
            'hints_remaining': progress.hints_remaining,
            'hints_used': progress.hints_used  # Add this to update frontend state
        })

    except Exception as e:
        db.session.rollback()
        print(f"Error getting hint: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@bp.before_request
def check_referral():
    """Check for referral code in session and process it after login"""
    if current_user.is_authenticated and 'pending_referral' in session:
        referral_code = session.pop('pending_referral')
        process_referral(current_user.id, referral_code)

def process_referral(user_id, referral_code):
    """Process a referral connection"""
    try:
        referrer = User.query.filter_by(referral_code=referral_code).first()
        if referrer and referrer.id != user_id:
            # Check if connection already exists
            existing = TriviaTeam.query.filter(
                db.or_(
                    db.and_(TriviaTeam.referrer_id == referrer.id, TriviaTeam.referred_id == user_id),
                    db.and_(TriviaTeam.referrer_id == user_id, TriviaTeam.referred_id == referrer.id)
                )
            ).first()
            
            if not existing:
                connection = TriviaTeam(
                    referrer_id=referrer.id,
                    referred_id=user_id,
                    status='active'
                )
                db.session.add(connection)
                db.session.commit()
                flash(f'You\'ve been connected with {referrer.name}!', 'success')
    except Exception as e:
        db.session.rollback()
        print(f"[ERROR] Error processing referral: {str(e)}")

@bp.route('/challenge/progress/<int:challenge_id>/player/<player_id>')
@login_required
def get_player_progress(challenge_id, player_id):
    try:
        # Get both players' progress
        their_progress = ChallengeProgress.query.filter_by(
            challenge_id=challenge_id,
            user_id=player_id
        ).first_or_404()
        
        your_progress = ChallengeProgress.query.filter_by(
            challenge_id=challenge_id,
            user_id=current_user.id
        ).first_or_404()

        def get_session_details(session):
            if not session:
                return None
                
            # Group attempts by category
            categories = {}
            for attempt in session.attempts:
                if attempt.category_id not in categories:
                    categories[attempt.category_id] = {
                        'name': attempt.category.name,
                        'attempts': 0,
                        'points': 0,
                        'is_correct': False
                    }
                
                cat_data = categories[attempt.category_id]
                cat_data['attempts'] += 1
                if attempt.is_correct:
                    cat_data['points'] = attempt.points_earned
                    cat_data['is_correct'] = True

            return {
                'total_points': session.total_points,
                'correct_count': len([c for c in categories.values() if c['is_correct']]),
                'categories': list(categories.values()),
                'bonuses': {
                    'perfect_score': session.perfect_score_bonus,
                    'speed': session.speed_bonus
                }
            }

        return jsonify({
            'success': True,
            'their_progress': {
                'easy_session': get_session_details(their_progress.easy_session),
                'medium_session': get_session_details(their_progress.medium_session),
                'hard_session': get_session_details(their_progress.hard_session),
                'no_hints_bonus': their_progress.no_hints_bonus
            },
            'your_progress': {
                'easy_session': get_session_details(your_progress.easy_session),
                'medium_session': get_session_details(your_progress.medium_session),
                'hard_session': get_session_details(your_progress.hard_session),
                'no_hints_bonus': your_progress.no_hints_bonus
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 404
        
@bp.route('/game/session/<int:session_id>/timing')
@login_required
def get_session_timing(session_id):
    session = GameSession.query.get_or_404(session_id)
    return jsonify({
        'first_attempt_at': session.first_attempt_at.isoformat() if session.first_attempt_at else None,
        'completion_time': session.completion_time
    })

@bp.route('/tina/feedback/<feedback_type>', methods=['POST'])
def get_tina_feedback(feedback_type):
    data = request.get_json()
    
    if feedback_type == 'level':
        message = get_tina_level_completion(data)
    elif feedback_type == 'challenge_summary':
        message = get_tina_challenge_summary(data)
    elif feedback_type == 'welcome':
        message = get_tina_welcome_message(data)
    
    return jsonify({'message': message})

def get_tina_level_completion(data):
    """Generate Tina's message for level completion with time"""
    time = data['completion_time']
    minutes = int(time // 60)
    seconds = int(time % 60)
    time_str = f"{minutes} minutes and {seconds} seconds" if minutes > 0 else f"{seconds} seconds"

    prompt = f"""You are Tina, a witty trivia game host. The player just completed:
    - Difficulty: {data['difficulty']}
    - Score: {data['score']} points
    - Time: {time_str}
    - Speed Bonus: {data.get('speed_bonus', 0)} points
    - Perfect Score Bonus: {data.get('perfect_score_bonus', 0)} points

    Give ONE encouraging sentence about their performance. If they earned any bonuses, mention ONE in a second sentence."""

    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.9,
        max_tokens=60
    )
    return response.choices[0].message.content

def get_tina_challenge_summary(data):
    """Generate Tina's comment for challenge summary page"""
    # Check if there are active votable challenges
    has_active_votes = VotableChallenge.get_active_challenges()
    
    prompt = f"""You are Tina, a friendly trivia game host. Create a brief message for this completed challenge:

    Performance:
    - Total Score: {data['total_score']}
    - Correct Answers: {data['correct_answers']}/15
    - Best Level: {data['best_difficulty']}
    {f'- Challenge: "{data["challenge_name"]}"' if 'challenge_name' in data else ''}

    Guidelines:
    - ONE sentence congratulating them on their achievement
    - If they reached hard difficulty, add ONE sentence acknowledging that
    {f'- Add ONE final sentence reminding them to vote on upcoming challenges!' if has_active_votes else ''}
    - Keep each sentence short and punchy
    - No pop culture references or emojis"""

    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.9,
        max_tokens=60
    )
    return response.choices[0].message.content

def get_tina_welcome_message(data):
    """Generate Tina's welcome message for a new challenge"""
    prompt = f"""You are Tina, a witty and friendly trivia host. Create a single sentence welcome message for a player starting:
    Challenge: "{data['challenge_name']}"

    Guidelines:
    - Keep it light and encouraging
    - No pop culture references or emojis
    - Maximum 1 sentence"""

    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.9,
        max_tokens=60
    )
    return response.choices[0].message.content

@bp.route('/admin/subscriber-count')
@login_required
def get_subscriber_count():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    try:
        # Get count of active users
        user_count = User.query.count()
        return jsonify({'count': user_count})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/admin/send-challenge-notification', methods=['POST'])
@login_required
def send_challenge_notification():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    try:
        data = request.get_json()
        description = data.get('description')
        
        if not description:
            return jsonify({'error': 'Challenge description is required'}), 400

        # Get Pacific timezone
        pacific = pytz.timezone('America/Los_Angeles')
        now_pacific = datetime.now(pacific)
        cutoff_time = now_pacific.replace(hour=23, minute=0, second=0, microsecond=0)
        
        current_date = now_pacific.date() if now_pacific < cutoff_time else (now_pacific + timedelta(days=1)).date()
        previous_date = current_date - timedelta(days=1)        

        # Get today's and yesterday's challenges
        challenge = Challenge.query.filter(
            Challenge.publish_date == current_date,
            Challenge.status == 'published'
        ).order_by(Challenge.created_at).first()
        
        yesterday_challenge = Challenge.query.filter(
            Challenge.publish_date == previous_date,
            Challenge.status == 'published'
        ).order_by(Challenge.created_at).first()
        
        if not challenge:
            return jsonify({'error': 'No published challenge found for today'}), 400

        # Get all users
        users = User.query.all()
        sent_count = 0
        
        for user in users:
            try:
                # Create yesterday's challenge link section if it exists
                yesterday_section = ""
                if yesterday_challenge:
                    yesterday_url = url_for("main.start_challenge", 
                                          challenge_id=yesterday_challenge.id, 
                                          _external=True)
                    yesterday_section = f'''
                        <br>
                        <p style="color: #666;">
                            Did you miss yesterday's incredible trivia challenge? I've got you covered: 
                            <a href="{yesterday_url}" style="color: #7c3aed;">
                                {yesterday_challenge.subject.name} →
                            </a>
                        </p>
                    '''

                # Create email HTML
                email_html = f'''
                    <!DOCTYPE html>
                    <html>
                    <body>
                        <h2>Hey {user.name}!</h2>
                        <p>A new challenge is ready for you!</p>
                        <p>{description}</p>
                        <br>
                        <p>
                            <a href="{url_for('main.home', _external=True)}"
                               style="background-color: #7c3aed; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">
                                Play Now
                            </a>
                        </p>
                        {yesterday_section}
                        <br>
                        <p style="color: #666; font-size: 12px;">
                            To unsubscribe from these emails, <a href="<%asm_preferences_raw_url%>">click here</a>
                        </p>
                    </body>
                    </html>
                '''

                send_email(
                    to_email=user.email,
                    subject=f"TODAY... {challenge.subject.name}",
                    from_name="Tricky Tina Trivia",
                    html_content=email_html
                )
                sent_count += 1
            except Exception as e:
                print(f"Error sending to {user.email}: {str(e)}")
                continue
                
        return jsonify({
            'success': True,
            'sent_count': sent_count
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/admin/generate-preview', methods=['POST'])
@login_required
def generate_preview():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    try:
        # Get Pacific timezone
        pacific = pytz.timezone('America/Los_Angeles')
        now_pacific = datetime.now(pacific)
        
        # Get today's published challenge
        today = date.today()
        challenge = Challenge.query.filter(
            Challenge.publish_date >= now_pacific.date(),
            Challenge.status == 'published'
        ).order_by(Challenge.created_at).first()
        
        if not challenge:
            return jsonify({'error': 'No published challenge found for today'}), 400

        # Get categories for context
        categories = Category.query.join(Game).join(ChallengeGame).filter(
            ChallengeGame.challenge_id == challenge.id,
            Game.difficulty == 'medium'  # Use medium difficulty for balanced context
        ).all()

        # Create prompt for GPT
        category_examples = "\n".join([
            f"- {cat.name}: {cat.question}" 
            for cat in categories[:3]  # Use first 3 categories as examples
        ])

        prompt = f"""Create a compelling two-sentence description for today's trivia challenge:
        
        Challenge Theme: {challenge.subject.name}
        
        Sample Categories:
        {category_examples}
        
        Make it witty and intriguing, mentioning the theme but not specific questions.
        First sentence should hook them, second should tease the variety of topics.
        Use Tricky Tina's playful, encouraging tone.
        """

        # Get GPT response
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are Tricky Tina, a witty and engaging trivia host."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.9,
            max_tokens=250
        )

        description = response.choices[0].message.content.strip()
        
        return jsonify({
            'success': True,
            'description': description
        })
        
    except Exception as e:
        print(f"Error generating preview: {str(e)}")
        return jsonify({'error': str(e)}), 500
    
@bp.route('/admin/category/<int:category_id>/update', methods=['POST'])
@login_required
def update_category(category_id):
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    try:
        data = request.get_json()
        name = data.get('name', '').strip()
        question = data.get('question', '').strip()
        answer = data.get('answer', '').strip()
        answer_choices = data.get('answer_choices', [])
        
        # Validate all required fields
        if not all([name, question, answer]):
            return jsonify({'error': 'All fields are required'}), 400
            
        # Validate answer choices
        if len(answer_choices) != 5:
            return jsonify({'error': 'Must have exactly 5 incorrect answer choices'}), 400
            
        # Make sure correct answer is NOT in the answer choices
        if answer in answer_choices:
            return jsonify({'error': 'Correct answer should not be in the list of incorrect answers'}), 400
            
        category = Category.query.get_or_404(category_id)
        
        # Update all fields
        category.name = name
        category.question = question
        category.answer = answer
        category.hint = data.get('hint', '').strip()  # Add this line
        category.answer_choices = answer_choices
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Category updated successfully!'
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"Error updating category: {str(e)}")  # Keep the logging
        return jsonify({'error': str(e)}), 500

@bp.route('/admin/challenge/<int:challenge_id>/qa')
@login_required
def get_challenge_qa(challenge_id):
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    try:
        challenge = Challenge.query.get_or_404(challenge_id)
        
        # Get Q&As for each difficulty
        qa_data = {}
        for difficulty in ['easy', 'medium', 'hard']:
            challenge_game = ChallengeGame.query.filter_by(
                challenge_id=challenge_id,
                difficulty=difficulty
            ).first()
            
            if challenge_game:
                categories = Category.query.filter_by(
                    game_id=challenge_game.game_id
                ).order_by(Category.order).all()
                
                qa_data[difficulty] = [{
                    'question': cat.question,
                    'answer': cat.answer
                } for cat in categories]
            else:
                qa_data[difficulty] = []
        
        return jsonify(qa_data)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/challenge/<int:challenge_id>/share-text')
@login_required
def generate_share_text(challenge_id):
    try:
        # Get challenge progress
        progress = ChallengeProgress.query.filter_by(
            challenge_id=challenge_id,
            user_id=current_user.id
        ).first_or_404()

        # Get challenge details
        challenge = Challenge.query.get_or_404(challenge_id)

        # Build share text
        lines = []
        
        # Add challenge date
        date_str = datetime.now().strftime('%b %d %Y')
        lines.append(f"Tricky Tina Trivia Challenge • {date_str}")
        lines.append("")  # Empty line

        # Process each difficulty
        for diff in ['hard', 'medium', 'easy']:
            session = getattr(progress, f'{diff}_session')
            if session:
                # Get all categories for this session's game
                categories = Category.query.filter_by(
                    game_id=session.game_id
                ).order_by(Category.order).all()
                
                squares = []
                
                # Process each category
                for category in categories:
                    # Get attempts for this category, ordered by attempt number
                    attempts = CategoryAttempt.query.filter_by(
                        session_id=session.id,
                        category_id=category.id
                    ).order_by(CategoryAttempt.attempt_number).all()
                    
                    # Find first correct attempt or mark as X
                    correct_attempt = next((a for a in attempts if a.is_correct), None)
                    if correct_attempt:
                        squares.append({
                            1: '🟩',  # First attempt - green
                            2: '🟨',  # Second attempt - yellow
                            3: '🟥'   # Third attempt - red
                        }[correct_attempt.attempt_number])
                    else:
                        # Only mark as X if they used all attempts
                        if any(a.attempt_number >= 3 for a in attempts):
                            squares.append('❌')
                        else:
                            squares.append('❌')  # Temporary - should never happen
                
                # Get completion time
                completion_time = session.completion_time
                # time_str = f"{int(completion_time // 60)}:{int(completion_time % 60):02d}" if completion_time else "—:—"

                diff_label = {
                    'hard': 'HARD',
                    'medium': 'MEDIUM',
                    'easy': 'EASY'
                }[diff]

                lines.append(f"{''.join(squares)} {diff_label}")

        # Get the share URL and modify it, ensuring proper slash
        share_url = url_for('main.start_challenge', 
            challenge_id=challenge_id, 
            ref=current_user.referral_code, 
            _external=True)
        
        # Ensure the URL starts with https:// or http://
        if not share_url.startswith(('http://', 'https://')):
            share_url = f"https://{share_url}"
            
        modified_url = share_url.replace('/', '/\u200b')  # Insert zero-width space

        # Add footer with modified URL on its own line
        lines.append("")  # Empty line
        lines.append(f"🏆 {progress.total_score} Points")
        lines.append("")  # Empty line
        lines.append(f"{challenge.subject.name}:")
        lines.append(share_url)  # Use unmodified URL here for proper clicking/copying

        return jsonify({
            'success': True,
            'share_text': '\n'.join(lines)
        })

    except Exception as e:
        print(f"Error generating share text: {str(e)}")
        return jsonify({'error': str(e)}), 500