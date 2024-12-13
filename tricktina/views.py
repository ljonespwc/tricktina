from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from .models import db, User, DailyWord, Attempt
from .utils.game_manager import GameManager
from .utils.openai_helper import get_chatgpt_response, analyze_prompt_pattern
import asyncio

bp = Blueprint('main', __name__)
game_manager = GameManager()


@bp.route('/')
def home():
    word = DailyWord.query.order_by(DailyWord.date.desc()).first()
    winner = None
    if word and word.winner_id:
        winner = User.query.get(word.winner_id)
    
    attempts = []
    if current_user.is_authenticated:
        attempts = Attempt.query.filter_by(
            user_id=current_user.id,
            daily_word_id=word.id
        ).order_by(Attempt.created_at.desc()).all()
    
    # Modified leaderboard query to include win count
    leaderboard = db.session.query(
        User,
        db.func.count(Attempt.id).label('wins')
    ).join(
        Attempt
    ).filter(
        Attempt.is_winner == True
    ).group_by(
        User.id
    ).order_by(
        db.func.count(Attempt.id).desc()
    ).all()

    return render_template('home.html', 
                         word=word,
                         winner=winner,
                         attempts=attempts,
                         leaderboard=leaderboard)


# @bp.route('/attempt', methods=['POST'])
# @login_required
# def make_attempt():
#     prompt = request.form.get('prompt')
#     mode = request.form.get('mode', 'normal')
    
#     if not prompt:
#         return jsonify({
#             'success': False,
#             'error': 'Prompt is required'
#         }), 400
    
#     result = game_manager.submit_attempt(
#         user_id=current_user.id,
#         prompt=prompt,
#         personality=mode
#     )
    
#     result['user'] = {
#         'name': current_user.name,
#         'initial': current_user.name[0].upper() if current_user.name else '?',
#         'profile_pic': current_user.profile_pic
#     }
    
#     return jsonify(result)


@bp.route('/attempt', methods=['POST'])
@login_required
def make_attempt():
    print("Attempt received")
    prompt = request.form.get('prompt')
    mode = request.form.get('mode', 'normal')
    
    print(f"Prompt: {prompt}")
    print(f"Mode: {mode}")
    
    if not prompt:
        print("No prompt provided")
        return jsonify({
            'success': False,
            'error': 'Prompt is required'
        }), 400
    
    try:
        print("About to call game_manager.submit_attempt")
        result = game_manager.submit_attempt(
            user_id=current_user.id,
            prompt=prompt,
            personality=mode
        )
        print(f"Game manager result: {result}")  # Add this
        
        result['user'] = {
            'name': current_user.name,
            'initial': current_user.name[0].upper() if current_user.name else '?',
            'profile_pic': current_user.profile_pic
        }
        print(f"Final response: {result}")  # Add this
        
        return jsonify(result)
    except Exception as e:
        print(f"Error in make_attempt: {str(e)}")
        import traceback
        print(traceback.format_exc())  # Add full traceback
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@bp.route('/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        flash('Unauthorized access', 'error')
        return redirect(url_for('main.home'))
    
    # Get current and past daily words
    daily_words = DailyWord.query.order_by(DailyWord.date.desc()).all()
    return render_template('admin.html', daily_words=daily_words)


@bp.route('/admin/word', methods=['POST'])
@login_required
def set_daily_word():
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    word = request.form.get('word')
    banned_words = request.form.get('banned_words')
    max_attempts = request.form.get('max_attempts', type=int, default=10)
    
    if not word:
        return jsonify({'success': False, 'error': 'Word is required'}), 400
    
    # Create new daily word
    new_word = DailyWord(
        word=word,
        banned_words=banned_words,
        date=datetime.utcnow(),
        max_attempts=max_attempts
    )
    
    db.session.add(new_word)
    db.session.commit()
    
    flash('Saved settings successfully!', 'success')
    return redirect(url_for('main.admin_dashboard'))


@bp.route('/admin/reset', methods=['POST'])
@login_required
def reset_game():
    if current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
    word = request.form.get('word')
    banned_words = request.form.get('banned_words')
    
    game_manager.reset_game(word, banned_words)
    return jsonify({'success': True})


@bp.route('/leaderboard')
def get_leaderboard():
    # Reuse the same leaderboard query from the home route
    leaderboard = db.session.query(
        User,
        db.func.count(Attempt.id).label('wins')
    ).join(
        Attempt
    ).filter(
        Attempt.is_winner == True
    ).group_by(
        User.id
    ).order_by(
        db.func.count(Attempt.id).desc()
    ).all()
    
    # Format the data for JSON response
    leaderboard_data = [{
        'name': player.name,
        'profile_pic': player.profile_pic,
        'wins': wins,
        'rank': idx + 1
    } for idx, (player, wins) in enumerate(leaderboard)]
    
    return jsonify(leaderboard_data)