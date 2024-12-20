from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from .models import db, User, Game, GameSession, Category, Subject, CategoryAttempt
from .utils.game_manager import GameManager
from .utils.filters import timeago

bp = Blueprint('main', __name__)
game_manager = GameManager()

@bp.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404

@bp.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html'), 500

@bp.route('/')
def home():
    subjects = Subject.query.all()
    global_games = game_manager.get_global_games(limit=10)
    
    if current_user.is_authenticated:
        # Clean up any abandoned sessions
        game_manager.cleanup_abandoned_sessions(current_user.id)
        
        active_games = GameSession.query.filter_by(
            user_id=current_user.id,
            completed=False
        ).order_by(GameSession.started_at.desc()).all()

        completed_games = GameSession.query.filter_by(
            user_id=current_user.id,
            completed=True
        ).order_by(GameSession.completed_at.desc()).all()

        return render_template('home.html',
                             subjects=subjects,
                             active_games=active_games,
                             completed_games=completed_games,
                             global_games=global_games,
                             game_manager=game_manager)

    return render_template('home.html', 
                         subjects=subjects,
                         global_games=global_games,
                         game_manager=game_manager)

@bp.route('/game/new', methods=['POST'])
@login_required
def create_game():
    try:
        subject_id = request.json.get('subject_id')
        if not subject_id:
            flash('Subject is required', 'error')
            return jsonify({'success': False}), 400
            
        subject_id = int(subject_id)
        
        # Check for existing active game for this subject
        existing_active_game = GameSession.query.join(Game).filter(
            GameSession.user_id == current_user.id,
            Game.subject_id == subject_id,
            GameSession.completed == False
        ).first()
        
        if existing_active_game:
            flash('You already have an active game for this subject. Please complete it first.', 'warning')
            return jsonify({
                'success': False,
                'redirect': url_for('main.play_game', game_id=existing_active_game.game_id)
            })
        
        # Create new game and session
        game = game_manager.create_game(subject_id, current_user.id)
        session = game_manager.start_session(game.id, current_user.id)
        
        return jsonify({
            'success': True,
            'redirect': url_for('main.play_game', game_id=game.id)
        })
    except ValueError as e:
        flash(str(e), 'error')
        return jsonify({'success': False}), 400
    except Exception as e:
        flash('An error occurred while creating the game.', 'error')
        return jsonify({'success': False}), 500

@bp.route('/game/<int:game_id>')
@login_required
def play_game(game_id):
    game = Game.query.get_or_404(game_id)
    
    # First try to find any existing session (completed or not)
    session = GameSession.query.filter_by(
        game_id=game_id,
        user_id=current_user.id
    ).order_by(GameSession.started_at.desc()).first()
    
    if not session:
        # Only create a new session if no existing session found
        session = game_manager.start_session(game_id, current_user.id)
    
    # Get completed and defeated categories
    completed_categories = [
        attempt.category_id 
        for attempt in session.attempts 
        if attempt.is_correct
    ]
    
    defeated_categories = [
        attempt.category_id 
        for attempt in session.attempts 
        if hasattr(attempt, 'is_defeated') and attempt.is_defeated
    ]
    
    # Calculate total progress (completed + defeated)
    total_progress = len(completed_categories) + len(defeated_categories)
    
    # Get stats for completed categories
    category_stats = {}
    for category_id in completed_categories:
        attempts = CategoryAttempt.query.filter_by(
            session_id=session.id,
            category_id=category_id
        ).all()
        
        correct_attempt = next(a for a in attempts if a.is_correct)
        difficulties = [int(a.difficulty) for a in attempts]
        
        category_stats[category_id] = {
            'points': correct_attempt.points_earned,
            'attempts': len(attempts),
            'avg_difficulty': sum(difficulties) / len(difficulties)
        }
    
    return render_template('game.html',
                         game=game,
                         session=session,
                         completed_categories=completed_categories,
                         defeated_categories=defeated_categories,
                         total_progress=total_progress,
                         category_stats=category_stats,
                         leaderboard=game_manager.get_leaderboard(game_id))

@bp.route('/game/attempt', methods=['POST'])
@login_required
def make_attempt():
    session_id = request.form.get('session_id', type=int)
    category_id = request.form.get('category_id', type=int)
    guess = request.form.get('guess')
    difficulty = request.form.get('difficulty')
    clue = request.form.get('clue')  # Add clue to track what was shown
    
    if not all([session_id, category_id, guess, difficulty, clue]):
        return jsonify({
            'success': False,
            'error': 'Missing required fields'
        }), 400
    
    try:
        result = game_manager.submit_attempt(
            session_id=session_id,
            category_id=category_id,
            guess=guess,
            difficulty=difficulty,
            clue=clue
        )
        
        # Add additional response data
        if result['success'] and result['is_correct']:
            result['completed_categories'] = game_manager.get_completed_categories(session_id)
            result['game_completed'] = len(result['completed_categories']) == 5
            
        return jsonify(result)
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@bp.route('/game/<int:game_id>/leaderboard')
def game_leaderboard(game_id):
    try:
        game = Game.query.get_or_404(game_id)  # First verify game exists
        leaderboard = game_manager.get_leaderboard(game_id)
        
        leaderboard_data = [{
            'name': player.name,
            'profile_pic': player.profile_pic,
            'points': points,
            'rank': idx + 1,
            'completed_at': completed_at.isoformat() if completed_at else None
        } for idx, (player, points, completed_at) in enumerate(leaderboard)]
        
        return jsonify(leaderboard_data)
    except Exception as e:
        return jsonify([]), 200  # Return empty leaderboard instead of error

@bp.route('/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        flash('Unauthorized access', 'error')
        return redirect(url_for('main.home'))
    
    subjects = Subject.query.all()
    recent_games = Game.query.order_by(Game.created_at.desc()).limit(20).all()
    
    return render_template('admin.html',
                         subjects=subjects,
                         recent_games=recent_games)

@bp.route('/admin/subject', methods=['POST'])
@login_required
def add_subject():
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    name = request.form.get('name')
    description = request.form.get('description')
    max_attempts = request.form.get('max_attempts', type=int)  # Add this line
    
    if not name:
        return jsonify({'success': False, 'error': 'Name is required'}), 400
    
    if not max_attempts or max_attempts < 1:  # Add validation
        max_attempts = 10  # Default if invalid
    
    subject = Subject(
        name=name,
        description=description,
        max_attempts=max_attempts  # Add this line
    )
    
    db.session.add(subject)
    db.session.commit()
    
    flash('Subject added successfully!', 'success')
    return redirect(url_for('main.admin_dashboard'))

@bp.route('/admin/settings', methods=['POST'])
@login_required
def update_settings():
    """Update subject settings"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
    subject_id = request.form.get('subject_id', type=int)
    max_attempts = request.form.get('max_attempts', type=int)
    
    if not subject_id or not max_attempts or max_attempts < 1:
        flash('Invalid settings data', 'error')
        return redirect(url_for('main.admin_dashboard'))
    
    try:
        subject = Subject.query.get(subject_id)
        if not subject:
            flash('Subject not found', 'error')
            return redirect(url_for('main.admin_dashboard'))
            
        subject.max_attempts = max_attempts
        db.session.commit()
        flash('Settings updated successfully!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error updating settings: {str(e)}', 'error')
    
    return redirect(url_for('main.admin_dashboard'))

@bp.route('/stats')
@login_required
def user_stats():
    stats = game_manager.get_user_stats(current_user.id)
    return jsonify(stats)

@bp.route('/admin/categories/<int:subject_id>', methods=['GET'])
@login_required
def get_subject_categories(subject_id):
    """Get categories for a subject"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
    categories = Category.query.filter_by(subject_id=subject_id).all()
    return jsonify([{
        'id': c.id,
        'name': c.name,
        'answer': c.answer
    } for c in categories])

@bp.route('/admin/category', methods=['POST'])
@login_required
def add_category():
    """Add a new category to a subject"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
    subject_id = request.form.get('subject_id')
    name = request.form.get('name')
    answer = request.form.get('answer')
    
    if not all([subject_id, name, answer]):
        return jsonify({'success': False, 'error': 'Missing required fields'}), 400
        
    category = Category(
        subject_id=subject_id,
        name=name,
        answer=answer
    )
    
    db.session.add(category)
    db.session.commit()
    
    flash('Category added successfully!', 'success')
    return redirect(url_for('main.admin_dashboard'))

@bp.route('/admin/category/order', methods=['POST'])
@login_required
def update_category_order():
    """Update the order of categories in a game"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
    category_ids = request.json.get('category_ids', [])
    
    try:
        for index, category_id in enumerate(category_ids, 1):
            category = Category.query.get(category_id)
            if category:
                category.order = index
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/game/clue', methods=['POST'])
@login_required
def get_clue():
    """Generate a clue based on difficulty level"""
    category_id = request.json.get('category_id')
    difficulty = request.json.get('difficulty')
    
    if not all([category_id, difficulty]):
        return jsonify({
            'success': False,
            'error': 'Missing required fields'
        }), 400
    
    try:
        clue = game_manager.generate_clue(category_id, difficulty)
        return jsonify({
            'success': True,
            'clue': clue
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@bp.route('/game/give-up', methods=['POST'])
@login_required
def give_up():
    """Handle category give-up"""
    category_id = request.json.get('category_id')
    session_id = request.json.get('session_id')
    
    try:
        result = game_manager.handle_give_up(session_id, category_id)
        return jsonify(result)
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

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
        game = Game.query.get_or_404(game_id)
        category = Category.query.get_or_404(category_id)
        session = game_manager.get_session(game.id, current_user.id)
        
        if not session:
            return jsonify({
                'success': False,
                'error': 'No active session found'
            }), 404
        
        category_attempts = [
            {
                'guess': attempt.guess,
                'difficulty': str(attempt.difficulty),
                'is_correct': attempt.is_correct,
                'points_earned': attempt.points_earned,
                'created_at': attempt.created_at.isoformat(),
                'formatted_time': timeago(attempt.created_at)  # Add this
            }
            for attempt in session.attempts 
            if attempt.category_id == category.id
        ]
        
        return jsonify({
            'success': True,
            'category': {
                'id': category.id,
                'name': category.name,
                'attempts': category_attempts
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
    
@bp.route('/game/<int:game_id>/status')
@login_required
def get_game_status(game_id):
    """Get current game status"""
    session = game_manager.get_session(game_id, current_user.id)
    completed_categories = game_manager.get_completed_categories(session.id)
    
    return jsonify({
        'success': True,
        'total_points': session.total_points,
        'completed_categories': completed_categories,
        'is_complete': len(completed_categories) == 5
    })

@bp.route('/game/<int:game_id>/complete', methods=['POST'])
@login_required
def complete_game(game_id):
    try:
        # Just look for the most recent session for this game/user
        session = GameSession.query.filter_by(
            game_id=game_id,
            user_id=current_user.id
        ).order_by(GameSession.started_at.desc()).first_or_404()
        
        if not session.completed:  # Only update if not already completed
            session.completed = True
            session.completed_at = datetime.utcnow()
            db.session.commit()
        
        flash('Game completed successfully!', 'success')
        return redirect(url_for('main.home'))
        
    except Exception as e:
        db.session.rollback()
        flash('Error completing game. Please try again.', 'error')
        return redirect(url_for('main.play_game', game_id=game_id))
    
# @bp.route('/game/shared/<share_code>')
# def play_shared_game(share_code):
#     """Handle playing a shared game"""
#     game = Game.query.filter_by(share_code=share_code).first_or_404()
    
#     if not current_user.is_authenticated:
#         from flask import session as flask_session
#         flask_session['next'] = url_for('main.play_shared_game', share_code=share_code)
#         return redirect(url_for('auth.login'))
    
#     try:
#         if game.share_type == 'global':
#             # For global games, just create a new session using the existing game
#             game_session = game_manager.start_session(game.id, current_user.id)
#         else:
#             # For private shared games, create a new game instance
#             game = game_manager.create_game(
#                 subject_id=game.subject_id,
#                 creator_id=current_user.id,
#                 original_game_id=game.id
#             )
#             game_session = game_manager.start_session(game.id, current_user.id)
            
#         return redirect(url_for('main.play_game', game_id=game.id))
        
#     except Exception as e:
#         flash('Error starting shared game. Please try again.', 'error')
#         return redirect(url_for('main.home'))
    
@bp.route('/game/shared/<share_code>')
def play_shared_game(share_code):
    """Handle playing a shared game"""
    game = Game.query.filter_by(share_code=share_code).first_or_404()
    
    if not current_user.is_authenticated:
        from flask import session as flask_session
        flask_session['next'] = url_for('main.play_shared_game', share_code=share_code)
        return redirect(url_for('auth.login'))
    
    try:
        # Check if user has already started this game
        existing_session = game_manager.get_session(game.id, current_user.id)
        
        if existing_session:
            flash('You have already started this game!', 'warning')
            return redirect(url_for('main.play_game', game_id=existing_session.game_id))

        # If no existing session, proceed with game creation/session
        if game.share_type == 'global':
            game_session = game_manager.start_session(game.id, current_user.id)
        else:
            game = game_manager.create_game(
                subject_id=game.subject_id,
                creator_id=current_user.id,
                original_game_id=game.id
            )
            game_session = game_manager.start_session(game.id, current_user.id)
            
        return redirect(url_for('main.play_game', game_id=game.id))
        
    except Exception as e:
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

@bp.route('/leaderboard')
def global_leaderboard():
    """Get global leaderboard"""
    leaderboard = db.session.query(
        User,
        db.func.sum(GameSession.total_points).label('points')
    ).join(
        GameSession
    ).group_by(
        User.id
    ).order_by(
        db.func.sum(GameSession.total_points).desc()
    ).limit(10).all()
    
    leaderboard_data = [{
        'name': player.name,
        'profile_pic': player.profile_pic,
        'points': int(points or 0),  # Convert Decimal to int
        'rank': idx + 1
    } for idx, (player, points) in enumerate(leaderboard)]
    
    return jsonify(leaderboard_data)