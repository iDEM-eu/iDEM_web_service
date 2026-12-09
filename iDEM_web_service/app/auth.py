import hashlib
from functools import wraps

from flask import g

from .database import SessionLocal
from .models import User


def hash_key(raw: str) -> str:
    # kept for future real API key auth, unused in dev
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def require_api_key(f):
    """
    DEV MODE:

    - Ignore any API key header.
    
    """

    @wraps(f)
    def wrapper(*args, **kwargs):
        db = SessionLocal()
        try:
            # Look for a dev user
            user = db.query(User).filter_by(external_id="dev-user").first()
            if not user:
                # Auto-create a dev user if none exists
                user = User(
                    external_id="dev-user",
                    project="idem",  # or "ideal" 
                )
                db.add(user)
                db.commit()
                db.refresh(user)
        finally:
            db.close()

        g.current_user = user
        return f(*args, **kwargs)

    return wrapper
