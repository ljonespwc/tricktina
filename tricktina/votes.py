from flask import Blueprint, render_template, jsonify, request, flash, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime
from sqlalchemy import func
from .models import db, User, VotableChallenge, Vote

bp = Blueprint('votes', __name__, url_prefix='/votes')

@bp.route('/')
@login_required
def index():
    """Show votable challenges and voting interface"""
    try:
        # Get all active challenges
        challenges = VotableChallenge.get_active_challenges()
        
        # Get user's current votes
        user_votes = {
            vote.challenge_id: vote.vote_count 
            for vote in Vote.query.filter_by(user_id=current_user.id).all()
        }

        # Get top voters (for leaderboard)
        top_voters = db.session.query(
            User,
            func.sum(Vote.vote_count).label('total_votes')
        ).join(
            Vote
        ).group_by(
            User.id
        ).order_by(
            func.sum(Vote.vote_count).desc()
        ).limit(10).all()

        # Format the data for the template
        formatted_top_voters = [
            (user, int(total_votes or 0))  # Convert to int and handle None
            for user, total_votes in top_voters
        ]

        # Get next Monday for display
        voting_closes = VotableChallenge.get_next_monday()

        print(f"Debug - Found {len(challenges)} challenges") # Add debug print

        return render_template('votes/vote.html',
                             challenges=challenges,
                             user_votes=user_votes,
                             top_voters=formatted_top_voters,
                             voting_closes=voting_closes)

    except Exception as e:
        print(f"Error in votes index: {str(e)}") # Add debug print
        flash('Error loading voting page', 'error')
        return redirect(url_for('main.home'))

@bp.route('/cast', methods=['POST'])
@login_required
def cast_vote():
    """Handle vote casting/updating"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        challenge_id = data.get('challenge_id')
        change = data.get('change')  # Can be positive or negative

        if not all([challenge_id, change is not None]):
            return jsonify({'error': 'Missing required fields'}), 400

        # Validate challenge exists and is open for voting
        challenge = VotableChallenge.query.get_or_404(challenge_id)
        if not challenge.is_voting_open:
            return jsonify({'error': 'Voting is closed for this challenge'}), 400

        # Get or create vote record
        vote = Vote.query.filter_by(
            user_id=current_user.id,
            challenge_id=challenge_id
        ).first()

        if change > 0:  # Adding votes
            if current_user.available_votes <= 0:
                return jsonify({'error': 'No votes available'}), 400
                
            if vote:
                vote.vote_count += 1
            else:
                vote = Vote(
                    user_id=current_user.id,
                    challenge_id=challenge_id,
                    vote_count=1
                )
                db.session.add(vote)
            
            current_user.available_votes -= 1

        else:  # Removing votes
            if not vote or vote.vote_count <= 0:
                return jsonify({'error': 'No votes to remove'}), 400
                
            vote.vote_count -= 1
            current_user.available_votes += 1
            
            # Clean up if no votes remain
            if vote.vote_count <= 0:
                db.session.delete(vote)

        db.session.commit()

        # Get updated counts
        new_vote_count = vote.vote_count if vote and vote in db.session else 0
        total_challenge_votes = challenge.votes_count

        return jsonify({
            'success': True,
            'new_vote_count': new_vote_count,
            'available_votes': current_user.available_votes,
            'total_challenge_votes': total_challenge_votes
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@bp.route('/admin/add', methods=['POST'])
@login_required
def add_votable_challenge():
    """Add new votable challenge (admin only)"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403

    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        title = data.get('title')
        description = data.get('description')

        if not all([title, description]):
            return jsonify({'error': 'Missing required fields'}), 400

        challenge = VotableChallenge(
            title=title,
            description=description,
            created_by=current_user.id
        )
        db.session.add(challenge)
        db.session.commit()

        return jsonify({
            'success': True,
            'challenge': {
                'id': challenge.id,
                'title': challenge.title
            }
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@bp.route('/admin/delete/<int:challenge_id>', methods=['DELETE'])
@login_required
def delete_votable_challenge(challenge_id):
    """Delete a votable challenge"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    
    try:
        challenge = VotableChallenge.query.get_or_404(challenge_id)
        
        # Delete associated votes first
        Vote.query.filter_by(challenge_id=challenge_id).delete()
        
        # Delete the challenge
        db.session.delete(challenge)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500