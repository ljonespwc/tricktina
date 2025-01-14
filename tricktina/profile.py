from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required, current_user
from .models import db, User, ChallengeProgress, TriviaTeam, GameSession, Challenge, Subject
from sqlalchemy import func

# Create blueprint
bp = Blueprint('profile', __name__)

@bp.route('/profile')
@login_required
def view():
    # Get completed challenges with subject info
    completed_challenges = ChallengeProgress.query.join(
        Challenge
    ).join(
        Subject
    ).filter(
        ChallengeProgress.user_id == current_user.id,
        ChallengeProgress.completed == True
    ).order_by(
        ChallengeProgress.completed_at.desc()
    ).all()

    # Calculate total points for each completed challenge
    challenge_scores = []
    for progress in completed_challenges:
        total = 0
        if progress.easy_session:
            total += progress.easy_session.total_points or 0
        if progress.medium_session:
            total += progress.medium_session.total_points or 0
        if progress.hard_session:
            total += progress.hard_session.total_points or 0
        total += progress.no_hints_bonus or 0
        challenge_scores.append(total)

    # Calculate average
    average_score = sum(challenge_scores) / len(challenge_scores) if challenge_scores else 0

    # Get friends list
    team_members = current_user.get_team_network()
    friends = User.query.filter(User.id.in_(team_members)).all()
    friend_count = len(friends)

    return render_template('profile.html',
                         completed_challenges=completed_challenges,
                         average_score=average_score,
                         friends=friends,
                         friend_count=friend_count)

@bp.route('/profile/update', methods=['POST'])
@login_required
def update():
    try:
        data = request.get_json()
        name = data.get('name', '').strip()  # Strip whitespace
        share_profile = data.get('share_profile')
        
        if not name:
            return jsonify({'error': 'Name cannot be empty'}), 400
            
        current_user.name = name
        current_user.share_profile = share_profile
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Profile updated successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500