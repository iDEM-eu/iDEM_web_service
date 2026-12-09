import os


class Config:

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "sqlite:///idem_web_service.db",
    )
    SQLALCHEMY_ECHO = False
    SQLALCHEMY_TRACK_MODIFICATIONS = False


    USE_REMOTE_SERVICES = os.getenv("USE_REMOTE_SERVICES", "false").lower() == "true"

    CLASSIFIER_URL = os.getenv("CLASSIFIER_URL", "http://classifier-service:5000")
    SIMPLIFIER_URL = os.getenv("SIMPLIFIER_URL", "http://simplifier-service:5001")
    TRANSLATION_URL = os.getenv("TRANSLATION_URL", "http://translation-service:5002")


def get_config():
    return Config()
