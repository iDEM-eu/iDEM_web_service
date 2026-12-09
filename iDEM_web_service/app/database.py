from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session

from .config import get_config

config = get_config()

engine = create_engine(config.SQLALCHEMY_DATABASE_URI, echo=config.SQLALCHEMY_ECHO)

SessionLocal = scoped_session(
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
)


def get_db():
    """Dependency-style helper: use inside a request and always close after."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
