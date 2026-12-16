from pathlib import Path
import secrets, os

BASE_DIR = Path(__file__).resolve().parent.parent
DATA = BASE_DIR / "local"
DATA.mkdir(exist_ok=True, mode=0o700)
key = DATA / "secret"
if not key.exists():
    with key.open("x") as f:
        os.chmod(key, 0o600)
        f.write(secrets.token_urlsafe(50))
SECRET_KEY = key.read_text().strip()
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
INSTALLED_APPS = [
    "django.contrib." + a
    for a in ("admin", "auth", "contenttypes", "sessions", "messages", "staticfiles")
] + ["portal"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "campus.urls"
TEMPLATES = [
    dict(
        BACKEND="django.template.backends.django.DjangoTemplates",
        APP_DIRS=True,
        OPTIONS={
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    )
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA / "campus.sqlite3",
        "OPTIONS": {"timeout": 10},
    }
}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + n}
    for n in [
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    ]
]
TIME_ZONE = "Asia/Kathmandu"
USE_TZ = True
STATIC_URL = "/static/"
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = LOGIN_URL
SESSION_COOKIE_NAME = "bitcampus_session"
CSRF_COOKIE_NAME = "bitcampus_csrf"
SESSION_COOKIE_AGE = 28800
SESSION_COOKIE_SAMESITE = "Strict"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_NAME = "educonnect_session"
CSRF_COOKIE_NAME = "educonnect_csrf"
if os.getenv("EDU_PG_DATABASE"):
    DATABASES = {
        "default": dict(
            ENGINE="django.db.backends.postgresql",
            NAME=os.environ["EDU_PG_DATABASE"],
            HOST=os.getenv("PGHOST", "localhost"),
            PORT=os.getenv("PGPORT", "5432"),
            USER=os.getenv("PGUSER", ""),
            PASSWORD=os.getenv("PGPASSWORD", ""),
            OPTIONS={"connect_timeout": 5},
        )
    }
