from flask import Flask
from .config import get_config
from .database import engine
from .models import Base
from .routes import bp as api_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(get_config())

    # Create tables if they don't exist (simple dev mode; in prod use Alembic)
    Base.metadata.create_all(bind=engine)

    app.register_blueprint(api_bp, url_prefix="/api")

    return app
