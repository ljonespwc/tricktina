from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from authlib.integrations.flask_client import OAuth
from flask_migrate import Migrate
from .config import Config
from .extensions import db, login_manager, oauth, migrate, mail

# Initialize Flask extensions
db = SQLAlchemy()
login_manager = LoginManager()
oauth = OAuth()
migrate = Migrate()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize Flask extensions
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    oauth.init_app(app)
    migrate.init_app(app, db)
    mail.init_app(app)

    # Register blueprints
    from .views import bp as main_bp
    app.register_blueprint(main_bp)

    from .auth import bp as auth_bp
    app.register_blueprint(auth_bp)

    from .profile import bp as profile_bp
    app.register_blueprint(profile_bp)

    from .votes import bp as votes_bp    # Add this line
    app.register_blueprint(votes_bp)     # Add this line

    # Register template filters
    from .utils.filters import timeago
    app.jinja_env.filters['timeago'] = timeago

    return app