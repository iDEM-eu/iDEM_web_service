from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Boolean,
    ForeignKey,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    external_id = Column(String(128), unique=True, nullable=False)  
    project = Column(String(32), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class ApiKey(Base):
    __tablename__ = "api_keys"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    key_hash = Column(String(128), unique=True, nullable=False)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", backref="api_keys")


class TextJob(Base):
    __tablename__ = "text_jobs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    original_text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", backref="jobs")


class SentenceResult(Base):
    __tablename__ = "sentence_results"

    id = Column(Integer, primary_key=True)
    job_id = Column(Integer, ForeignKey("text_jobs.id"), nullable=False)
    sentence_index = Column(Integer, nullable=False)
    original_sentence = Column(Text, nullable=False)

    is_complex = Column(Boolean, default=False)
    classification_label = Column(String(32))
    simplified_sentence = Column(Text)
    translated_sentence = Column(Text)

    classified_model_version = Column(String(64))
    simplified_model_version = Column(String(64))
    translated_model_version = Column(String(64))

    created_at = Column(DateTime, default=datetime.utcnow)

    job = relationship("TextJob", backref="sentence_results")


class SimplificationRule(Base):
    __tablename__ = "simplification_rules"

    id = Column(Integer, primary_key=True)
    project = Column(String(32), nullable=False)  # "idem" or "ideal"
    source_lang = Column(String(8), nullable=False, default="en")
    phrase = Column(String(255), nullable=False)
    replacement = Column(String(255), nullable=False)
    active = Column(Boolean, default=True)
