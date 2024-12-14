# Standard library imports
import os
import datetime
import secrets
import uuid
from urllib.parse import urlparse

from flask import Blueprint, url_for, redirect, flash, session, request, render_template
from flask_login import login_user, logout_user
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from secrets import token_urlsafe
from . import oauth
from .models import User, MagicLink, db
from .extensions import mail

# Create the blueprint
bp = Blueprint('auth', __name__, url_prefix='/auth')

mail = Mail()

# Setup OAuth for Google
# google = oauth.register(
#     name='google',
#     client_id=os.environ['GOOGLE_CLIENT_ID'],
#     client_secret=os.environ['GOOGLE_CLIENT_SECRET'],
#     access_token_url='https://accounts.google.com/o/oauth2/token',
#     access_token_params=None,
#     authorize_url='https://accounts.google.com/o/oauth2/auth',
#     authorize_params=None,
#     api_base_url='https://www.googleapis.com/oauth2/v1/',
#     userinfo_endpoint='https://www.googleapis.com/oauth2/v1/userinfo',
#     client_kwargs={'scope': 'openid email profile'},
#     jwks_uri='https://www.googleapis.com/oauth2/v3/certs'
# )
google = oauth.register(
    name='google',
    client_id=os.environ['GOOGLE_CLIENT_ID'],
    client_secret=os.environ['GOOGLE_CLIENT_SECRET'],
    access_token_url='https://oauth2.googleapis.com/token',  # Updated URL
    access_token_params=None,
    authorize_url='https://accounts.google.com/o/oauth2/v2/auth',  # Updated URL
    authorize_params=None,
    api_base_url='https://www.googleapis.com/oauth2/v2/',
    userinfo_endpoint='https://www.googleapis.com/oauth2/v2/userinfo',  # Back to v2 endpoint
    client_kwargs={
        'scope': 'openid email profile',
        'token_endpoint_auth_method': 'client_secret_basic'
    },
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

# @bp.route('/authorize')
# def authorize():
#     try:
#         token = google.authorize_access_token()
#         if not token:
#             print("No token received from Google")  # Debug log
#             raise Exception("No token received")
#         resp = google.get('userinfo')
#         if not resp:
#             print("No response from userinfo endpoint")  # Debug log
#             raise Exception("No userinfo response")
#         user_info = resp.json()
#         print(f"User info received: {user_info}")  # Debug log

#         # Ensure we have an email from Google
#         if not user_info.get('email'):
#             print("No email in user_info")  # Debug log
#             flash('Could not get email from Google', 'error')
#             return redirect(url_for('main.home'))

#         # Check if user exists, if not create new user
#         user = User.query.filter_by(email=user_info['email']).first()
#         if not user:
#             user = User(
#                 id=str(uuid.uuid4()),
#                 name=user_info.get('name'),
#                 email=user_info['email'],
#                 profile_pic=user_info.get('picture'),
#                 auth_type='google',
#                 last_login=datetime.datetime.utcnow()
#             )
#             db.session.add(user)
#             db.session.commit()
#         else:
#             # Update existing user's last login
#             user.last_login = datetime.datetime.utcnow()
#             if not user.profile_pic and user_info.get('picture'):
#                 user.profile_pic = user_info['picture']
#             db.session.commit()

#         # Log the user in
#         login_user(user)
        
#         # Handle redirect
#         next_page = request.args.get('next')
#         if not next_page or urlparse(next_page).netloc != '':
#             next_page = url_for('main.home')
        
#         return redirect(next_page)

#     except Exception as e:
#         print(f"Error in authorize: {str(e)}")  # For debugging
#         flash('Failed to authenticate with Google', 'error')
#         return redirect(url_for('main.home'))

@bp.route('/authorize')
def authorize():
    try:
        token = google.authorize_access_token()
        if not token:
            print("No token received from Google")
            raise Exception("No token received")
            
        resp = google.get('userinfo', token=token)  # Add token parameter
        if not resp:
            print("No response from userinfo endpoint")
            raise Exception("No userinfo response")
            
        user_info = resp.json()
        print(f"User info received: {user_info}")  # Debug log

        # Ensure we have an email from Google
        if not user_info.get('email'):
            print("No email in user_info")
            flash('Could not get email from Google', 'error')
            return redirect(url_for('main.home'))

        # Check if user exists
        user = User.query.filter_by(email=user_info['email']).first()
        if not user:
            user = User(
                id=str(uuid.uuid4()),
                name=user_info.get('name'),
                email=user_info['email'],
                profile_pic=user_info.get('picture'),
                auth_type='google'
            )
            db.session.add(user)
        
        # Update last login
        user.last_login = datetime.utcnow()
        db.session.commit()
        
        # Log the user in
        login_user(user)
        
        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            next_page = url_for('main.home')
        
        return redirect(next_page)

    except Exception as e:
        print(f"Error in authorize: {str(e)}")
        flash('Failed to authenticate with Google', 'error')
        return redirect(url_for('main.home'))

@bp.route('/logout')
def logout():
    logout_user()
    session.clear()  # Clear all session data
    return redirect(url_for('main.home'))

# @bp.route('/request-magic-link', methods=['POST'])
# def request_magic_link():
#     email = request.form.get('email')
#     name = request.form.get('name')
    
#     # Generate a secure token that expires in 15 minutes
#     token = token_urlsafe(32)
#     expiry = datetime.utcnow() + timedelta(minutes=15)
    
#     # Store or update magic link request
#     magic_link = MagicLink.query.filter_by(email=email).first()
#     if magic_link:
#         magic_link.token = token
#         magic_link.expiry = expiry
#         magic_link.name = name
#     else:
#         magic_link = MagicLink(
#             email=email,
#             name=name,
#             token=token,
#             expiry=expiry
#         )
#         db.session.add(magic_link)
    
#     db.session.commit()
    
#     # Send magic link email
#     login_url = url_for('auth.verify_magic_link', 
#                        token=token, 
#                        _external=True)
    
#     msg = Message(
#         'Your Trick Tina Login Link',
#         sender=('Trick Tina', 'noreply@tricktina.com'),
#         recipients=[email]
#     )
#     msg.html = render_template(
#         'email/magic_link.html',
#         name=name,
#         login_url=login_url
#     )
#     mail.send(msg)
    
#     flash('Check your email for a login link!', 'info')
#     return redirect(url_for('main.home'))

# @bp.route('/verify-magic-link/<token>')
# def verify_magic_link(token):
#     magic_link = MagicLink.query.filter(
#         MagicLink.token == token,
#         MagicLink.used == False,
#         MagicLink.expiry > datetime.utcnow()
#     ).first()
    
#     if not magic_link:
#         flash('Invalid or expired login link', 'error')
#         return redirect(url_for('main.home'))
    
#     # Create or get user
#     user = User.query.filter_by(email=magic_link.email).first()
#     if not user:
#         user = User(
#             id=str(uuid.uuid4()),
#             name=magic_link.name,
#             email=magic_link.email,
#             auth_type='magic_link'
#         )
#         db.session.add(user)
    
#     # Mark link as used
#     magic_link.used = True
#     db.session.commit()
    
#     # Log user in
#     login_user(user)
#     return redirect(url_for('main.home'))

@bp.route('/verify-magic-link/<token>')
def verify_magic_link(token):
    # Add debug logging
    print(f"Verifying magic link with token: {token}")
    
    # Get the magic link with more detailed error checking
    magic_link = MagicLink.query.filter_by(token=token).first()
    
    if not magic_link:
        flash('Invalid login link', 'error')
        return redirect(url_for('main.home'))
    
    # Check if already used
    if magic_link.used:
        flash('This login link has already been used', 'error')
        return redirect(url_for('main.home'))
    
    # Check expiration with some buffer time (1 minute)
    if magic_link.expiry < datetime.utcnow() - timedelta(minutes=1):
        flash('This login link has expired', 'error')
        return redirect(url_for('main.home'))
    
    try:
        # Create or get user
        user = User.query.filter_by(email=magic_link.email).first()
        if not user:
            user = User(
                id=str(uuid.uuid4()),
                name=magic_link.name,
                email=magic_link.email,
                auth_type='magic_link'
            )
            db.session.add(user)
        
        # Update user's last login
        user.last_login = datetime.utcnow()
        
        # Mark link as used
        magic_link.used = True
        db.session.commit()
        
        # Log user in
        login_user(user)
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
        
        # Send magic link email
        login_url = url_for('auth.verify_magic_link', 
                           token=token, 
                           _external=True)
        
        msg = Message(
            'Your Trick Tina Login Link',
            sender=('Trick Tina', 'noreply@tricktina.com'),
            recipients=[email]
        )
        msg.html = render_template(
            'email/magic_link.html',
            name=name,
            login_url=login_url
        )
        mail.send(msg)
        
        flash('Check your email for a login link!', 'info')
        
    except Exception as e:
        print(f"Error generating magic link: {str(e)}")
        db.session.rollback()
        flash('An error occurred. Please try again.', 'error')
        
    return redirect(url_for('main.home'))