# Standard library imports
import os
import uuid
from datetime import datetime, timedelta
from secrets import token_urlsafe
from urllib.parse import urlparse

# Third-party imports
from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for
)
from flask_login import login_user, logout_user
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash

# Local imports
from . import oauth
from .models import User, MagicLink, TriviaTeam, db
from .extensions import mail
from .utils.sendgrid_helper import add_to_sendgrid_list, send_email

# Blueprint configuration
bp = Blueprint('auth', __name__, url_prefix='/auth')

# Configure Google OAuth
google = oauth.register(
    name='google',
    client_id=os.environ['GOOGLE_CLIENT_ID'],
    client_secret=os.environ['GOOGLE_CLIENT_SECRET'],
    access_token_url='https://oauth2.googleapis.com/token',
    access_token_params=None,
    authorize_url='https://accounts.google.com/o/oauth2/v2/auth',
    authorize_params=None,
    api_base_url='https://www.googleapis.com/oauth2/v2/',
    userinfo_endpoint='https://www.googleapis.com/oauth2/v2/userinfo',
    client_kwargs={
        'scope': 'openid email profile',
        'token_endpoint_auth_method': 'client_secret_basic'
    },
    jwks_uri='https://www.googleapis.com/oauth2/v3/certs'
)

facebook = oauth.register(
    name='facebook',
    client_id=os.environ['FACEBOOK_CLIENT_ID'],
    client_secret=os.environ['FACEBOOK_CLIENT_SECRET'],
    access_token_url='https://graph.facebook.com/v18.0/oauth/access_token',
    access_token_params=None,
    authorize_url='https://www.facebook.com/v18.0/dialog/oauth',
    authorize_params=None,
    api_base_url='https://graph.facebook.com/v18.0/',
    client_kwargs={'scope': 'email public_profile'},
    client_kwargs_uri='https://www.facebook.com/v18.0/oauth/access_token'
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
    # Store next URL from query params if it exists
    next_url = request.args.get('next')
    if next_url:
        session['next'] = next_url
    
    redirect_uri = url_for('auth.authorize', _external=True)
    return google.authorize_redirect(redirect_uri)

@bp.route('/authorize')
def authorize():
    try:
        token = google.authorize_access_token()
        if not token:
            print("No token received from Google")
            raise Exception("No token received")
            
        resp = google.get('userinfo', token=token)
        if not resp:
            print("No response from userinfo endpoint")
            raise Exception("No userinfo response")
            
        user_info = resp.json()
        print(f"User info received: {user_info}")

        if not user_info.get('email'):
            print("No email in user_info")
            flash('Could not get email from Google', 'error')
            return redirect(url_for('main.home'))

        # Check if user exists
        user = User.query.filter_by(email=user_info['email']).first()
        is_new_user = user is None
        
        if not user:
            user = User(
                id=str(uuid.uuid4()),
                name=user_info.get('name'),
                email=user_info['email'],
                profile_pic=user_info.get('picture'),
                auth_type='google'
            )
            db.session.add(user)
            
        # Add to SendGrid list for new users
        add_to_sendgrid_list(user.email, user.name)
        
        user.last_login = datetime.utcnow()
        
        # Handle referral if this is a new user
        if is_new_user:
            referral_code = request.args.get('ref')
            if referral_code:
                referrer = User.query.filter_by(referral_code=referral_code).first()
                if referrer and referrer.id != user.id:
                    team_connection = TriviaTeam(
                        referrer_id=referrer.id,
                        referred_id=user.id,
                        status='active'
                    )
                    db.session.add(team_connection)
        
        db.session.commit()
        session.permanent = True  # Make the session permanent
        login_user(user, remember=True)  # Set remember=True
        
        # Check for stored next URL in session
        next_page = session.get('next')
        if next_page:
            # Add referral code to next_page if it's a challenge URL
            if 'challenge' in next_page and '?' not in next_page:
                next_page = f"{next_page}?ref={referral_code}" if referral_code else next_page
            session.pop('next', None)
            return redirect(next_page)
            
        return redirect(url_for('main.home'))
        
    except Exception as e:
        print(f"Error in authorize: {str(e)}")
        flash('Failed to authenticate with Google', 'error')
        return redirect(url_for('main.home'))

@bp.route('/logout')
def logout():
    # Clear Flask-Login
    logout_user()
    
    # Clear session data
    session.clear()
    
    # Clear remember me cookie
    response = redirect(url_for('main.home'))
    response.delete_cookie('remember_token')  # Flask-Login's remember me cookie
    response.delete_cookie('session')         # Flask session cookie
    
    flash('You have been logged out successfully.', 'success')
    return response

@bp.route('/verify-magic-link/<token>')
def verify_magic_link(token):
    print(f"Verifying magic link with token: {token}")
    
    magic_link = MagicLink.query.filter_by(token=token).first()
    
    if not magic_link:
        flash('Invalid login link', 'error')
        return redirect(url_for('main.home'))
    
    if magic_link.used:
        flash('This login link has already been used', 'error')
        return redirect(url_for('main.home'))
    
    if magic_link.expiry < datetime.utcnow() - timedelta(minutes=1):
        flash('This login link has expired', 'error')
        return redirect(url_for('main.home'))
    
    try:
        user = User.query.filter_by(email=magic_link.email).first()
        if not user:
            user = User(
                id=str(uuid.uuid4()),
                name=magic_link.name,
                email=magic_link.email,
                auth_type='magic_link'
            )
            db.session.add(user)
            
        # Add to SendGrid list for new users
        add_to_sendgrid_list(user.email, user.name)
        
        user.last_login = datetime.utcnow()
        magic_link.used = True
        db.session.commit()
        
        session.permanent = True  # Make the session permanent
        login_user(user, remember=True)  # Set remember=True
        
        # Check for stored next URL in session
        next_page = session.get('next')
        if next_page:
            session.pop('next', None)  # Remove it from session
            return redirect(next_page)
            
        flash('Successfully logged in!', 'success')
        return redirect(url_for('main.home'))
        
    except Exception as e:
        print(f"Error during magic link verification: {str(e)}")
        db.session.rollback()
        flash('An error occurred during login. Please try again.', 'error')
        return redirect(url_for('main.home'))

@bp.route('/request-magic-link', methods=['POST'])
def request_magic_link():
    email = request.form.get('email')
    name = request.form.get('name')
    
    if not email or not name:
        flash('Email and name are required', 'error')
        return redirect(url_for('main.home'))
    
    try:
        # Generate a secure token that expires in 15 minutes
        token = token_urlsafe(32)
        expiry = datetime.utcnow() + timedelta(minutes=15)
        
        # Invalidate any existing unused links for this email
        MagicLink.query.filter_by(
            email=email,
            used=False
        ).update({
            'used': True
        })
        
        # Create new magic link
        magic_link = MagicLink(
            email=email,
            name=name,
            token=token,
            expiry=expiry
        )
        db.session.add(magic_link)
        db.session.commit()
        
        # Send magic link email using SendGrid
        login_url = url_for('auth.verify_magic_link', 
                           token=token, 
                           _external=True)
        
        html_content = render_template(
            'email/magic_link.html',
            name=name,
            login_url=login_url
        )
        
        send_email(
            to_email=email,
            subject='Your Tricky Tina Trivia login link...',
            html_content=html_content
        )
        
        flash('Check your email inbox (and possibly your spam folder) for a login link!', 'info')
        
    except Exception as e:
        print(f"Error generating magic link: {str(e)}")
        db.session.rollback()
        flash('An error occurred. Please try again.', 'error')
        
    return redirect(url_for('main.home'))

@bp.route('/login/facebook')
def login_facebook():
    # Store next URL from query params if it exists
    next_url = request.args.get('next')
    if next_url:
        session['next'] = next_url
    
    redirect_uri = url_for('auth.facebook_authorize', _external=True)
    return facebook.authorize_redirect(redirect_uri)

@bp.route('/facebook/authorize')
def facebook_authorize():
    try:
        token = facebook.authorize_access_token()
        if not token:
            raise Exception("No token received from Facebook")
            
        # Get user info from Facebook
        resp = facebook.get('me?fields=id,name,email,picture.type(large)')
        if not resp:
            raise Exception("No response from Facebook API")
            
        user_info = resp.json()
        print(f"Facebook user info received: {user_info}")

        if not user_info.get('email'):
            flash('Could not get email from Facebook', 'error')
            return redirect(url_for('main.home'))

        # Check if user exists
        user = User.query.filter_by(email=user_info['email']).first()
        is_new_user = user is None
        
        if not user:
            user = User(
                id=str(uuid.uuid4()),
                name=user_info.get('name'),
                email=user_info['email'],
                profile_pic=user_info.get('picture', {}).get('data', {}).get('url'),
                auth_type='facebook'
            )
            db.session.add(user)
            
        # Add to SendGrid list for new users
        add_to_sendgrid_list(user.email, user.name)
        
        user.last_login = datetime.utcnow()
        
        # Handle referral if this is a new user
        if is_new_user:
            referral_code = request.args.get('ref')
            if referral_code:
                referrer = User.query.filter_by(referral_code=referral_code).first()
                if referrer and referrer.id != user.id:
                    team_connection = TriviaTeam(
                        referrer_id=referrer.id,
                        referred_id=user.id,
                        status='active'
                    )
                    db.session.add(team_connection)
        
        db.session.commit()
        session.permanent = True
        login_user(user, remember=True)
        
        # Check for stored next URL in session
        next_page = session.get('next')
        if next_page:
            if 'challenge' in next_page and '?' not in next_page:
                next_page = f"{next_page}?ref={referral_code}" if referral_code else next_page
            session.pop('next', None)
            return redirect(next_page)
            
        return redirect(url_for('main.home'))
        
    except Exception as e:
        print(f"Error in Facebook authorize: {str(e)}")
        flash('Failed to authenticate with Facebook', 'error')
        return redirect(url_for('main.home'))