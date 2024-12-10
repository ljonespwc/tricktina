# Standard library imports
import os
import datetime
import secrets
import uuid
from urllib.parse import urlparse

# Third-party imports
from flask import Blueprint, url_for, redirect, flash, session
from flask_login import login_user, logout_user
from flask import request, render_template
from werkzeug.security import generate_password_hash, check_password_hash

# Local application imports
from .models import User, db
from . import oauth

# Create the blueprint
bp = Blueprint('auth', __name__, url_prefix='/auth')

# Setup OAuth for Google
google = oauth.register(
    name='google',
    client_id=os.environ['GOOGLE_CLIENT_ID'],
    client_secret=os.environ['GOOGLE_CLIENT_SECRET'],
    access_token_url='https://accounts.google.com/o/oauth2/token',
    access_token_params=None,
    authorize_url='https://accounts.google.com/o/oauth2/auth',
    authorize_params=None,
    api_base_url='https://www.googleapis.com/oauth2/v1/',
    userinfo_endpoint='https://www.googleapis.com/oauth2/v1/userinfo',
    client_kwargs={'scope': 'openid email profile'},
    jwks_uri='https://www.googleapis.com/oauth2/v3/certs'
)

@bp.route('/login', methods=['GET', 'POST'])
def login():
    next_page = request.args.get('next')
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()

        if user and user.password and check_password_hash(user.password, password):
            login_user(user)
            user.last_login = datetime.datetime.utcnow()
            db.session.commit()

            if not next_page or urlparse(next_page).netloc != '':
                next_page = url_for('main.home')
            return redirect(next_page)
        else:
            flash('Sorry, invalid email or password', 'error')
            return redirect(url_for('main.home'))
    else:
        # For GET requests, render the login page
        return render_template('home.html', next=next_page)

@bp.route('/login/google')
def login_google():
    redirect_uri = url_for('auth.authorize', _external=True)
    return google.authorize_redirect(redirect_uri)

@bp.route('/authorize')
def authorize():
    try:
        token = google.authorize_access_token()
        resp = google.get('userinfo')
        user_info = resp.json()

        # Ensure we have an email from Google
        if not user_info.get('email'):
            flash('Could not get email from Google', 'error')
            return redirect(url_for('main.home'))

        # Check if user exists, if not create new user
        user = User.query.filter_by(email=user_info['email']).first()
        if not user:
            user = User(
                id=str(uuid.uuid4()),
                name=user_info.get('name'),
                email=user_info['email'],
                profile_pic=user_info.get('picture'),
                auth_type='google',
                last_login=datetime.datetime.utcnow()
            )
            db.session.add(user)
            db.session.commit()
        else:
            # Update existing user's last login
            user.last_login = datetime.datetime.utcnow()
            if not user.profile_pic and user_info.get('picture'):
                user.profile_pic = user_info['picture']
            db.session.commit()

        # Log the user in
        login_user(user)
        
        # Handle redirect
        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            next_page = url_for('main.home')
        
        return redirect(next_page)

    except Exception as e:
        print(f"Error in authorize: {str(e)}")  # For debugging
        flash('Failed to authenticate with Google', 'error')
        return redirect(url_for('main.home'))

@bp.route('/logout')
def logout():
    logout_user()
    session.clear()  # Clear all session data
    return redirect(url_for('main.home'))