import os
from pathlib import Path
from dotenv import load_dotenv

# Single source of truth: project-root .env
ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(ROOT_ENV)


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    _pg_user = os.getenv("POSTGRES_USER", "geekcodebattle")
    _pg_password = os.getenv("POSTGRES_PASSWORD", "geekcodebattle")
    _pg_db = os.getenv("POSTGRES_DB", "geekcodebattle")
    _pg_host = os.getenv("POSTGRES_HOST", "localhost")
    _pg_port = os.getenv("POSTGRES_PORT", "5432")

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")
    DEBUG = env_bool("DEBUG", False)
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "CONNECTION_STRING",
        f"postgresql+psycopg2://{_pg_user}:{_pg_password}@{_pg_host}:{_pg_port}/{_pg_db}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    JWT_SECRET = os.getenv("JWT_SECRET", "change-me")
    COURSE_PLANNER_SECRET = os.getenv("COURSE_PLANNER_SECRET")
    GEEKCLASS_HOST = os.getenv("GEEKCLASS_HOST", "https://codingprojects.ru")
    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
    BACKEND_URL = os.getenv("BACKEND_URL", "")
    ENABLE_GEEKCLASS_LOGIN = env_bool("ENABLE_GEEKCLASS_LOGIN", True)
    ENABLE_DEV_LOGIN = env_bool("ENABLE_DEV_LOGIN", False)

    REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
    CELERY_ENABLED = env_bool("CELERY_ENABLED", True)
    SOCKETIO_MESSAGE_QUEUE = os.getenv("SOCKETIO_MESSAGE_QUEUE", REDIS_URL)
    SOCKETIO_ASYNC_MODE = "threading"
    PROXY_FIX_ENABLED = env_bool("PROXY_FIX_ENABLED", False)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", False)
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024
    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", REDIS_URL)
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", REDIS_URL)
    GEEKEXECUTOR_URL = os.getenv("GEEKEXECUTOR_URL", "")
    GUARD_URL = os.getenv('GUARD_URL', '')
    GUARD_SERVICE_SECRET = os.getenv('GUARD_SERVICE_SECRET', '')
    GEEKEXECUTOR_SECRET = os.getenv("GEEKEXECUTOR_SECRET", "")
    GEEKEXECUTOR_CALLBACK_BASE_URL = os.getenv("GEEKEXECUTOR_CALLBACK_BASE_URL", "")
    GEEKPASTE_API_URL = os.getenv("GEEKPASTE_API_URL", "http://paste:8084/api/external/check")
    GEEKPASTE_CALLBACK_REQUIRE_AUTH = env_bool("GEEKPASTE_CALLBACK_REQUIRE_AUTH", True)
    GEEKPASTE_CALLBACK_EXPECTED_SERVICE = os.getenv("GEEKPASTE_CALLBACK_EXPECTED_SERVICE", "geekpaste")
    GEEKPASTE_CALLBACK_MAX_AGE_SECONDS = int(os.getenv("GEEKPASTE_CALLBACK_MAX_AGE_SECONDS", "120"))
    GEEKPASTE_CALLBACK_DEDUP_TTL_SECONDS = int(os.getenv("GEEKPASTE_CALLBACK_DEDUP_TTL_SECONDS", "86400"))
    SUBMISSION_CHECK_TIMEOUT_SECONDS = int(os.getenv("SUBMISSION_CHECK_TIMEOUT_SECONDS", "600"))

    ROUND_INTRO_SECONDS = max(0, min(10, int(os.getenv("ROUND_INTRO_SECONDS", "3"))))
    MATCHMAKING_DELAY_SECONDS = int(os.getenv("MATCHMAKING_DELAY_SECONDS", "10"))
    ROUND_TIMEOUT_BACKGROUND_ENABLED = env_bool("ROUND_TIMEOUT_BACKGROUND_ENABLED", False)
    ROUND_TIMEOUT_POLL_SECONDS = int(os.getenv("ROUND_TIMEOUT_POLL_SECONDS", "2"))
    AUTO_CREATE_DB = env_bool("AUTO_CREATE_DB", False)

    JSON_AS_ASCII = False
