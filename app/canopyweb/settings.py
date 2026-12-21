"""Settings for a dashboard that runs on one laptop, offline."""
import os
import secrets
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
REPO = APP_DIR.parent


def _secret_key() -> str:
    """CANOPY_SECRET_KEY, or a key generated once for this machine (gitignored)."""
    if os.environ.get("CANOPY_SECRET_KEY"):
        return os.environ["CANOPY_SECRET_KEY"]
    path = APP_DIR / "local.key"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(50), encoding="utf-8")
        path.chmod(0o600)
    return path.read_text(encoding="utf-8").strip()


SECRET_KEY = _secret_key()
DEBUG = os.environ.get("CANOPY_DEBUG", "1") == "1"  # runserver serves static files only in debug
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]"]

INSTALLED_APPS = ["django.contrib.staticfiles", "explorer", "ghost"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "canopyweb.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
}]
# Holds only what a person does in the app. Results stay in artifact files.
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": APP_DIR / "actions.sqlite3"}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "static/"
USE_TZ = True
TIME_ZONE = "Asia/Kolkata"

CANOPY_REPO = REPO
CANOPY_CONFIGS = REPO / "configs"
CANOPY_ARTIFACTS = REPO / "artifacts"
GHOST_DATASET = os.environ.get("CANOPY_GHOST_DATASET", "ghost_v1")
