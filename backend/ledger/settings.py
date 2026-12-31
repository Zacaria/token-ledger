import os
import re
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_ROOT = Path(os.getenv("WEB_ROOT", BASE_DIR.parent / "frontend/dist"))
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,app,testserver").split(",")
ROOT_URLCONF = "ledger.urls"
INSTALLED_APPS = ["ledger", "shared"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "ledger.health.target_health",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "ledger.limits.public_limits",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
WHITENOISE_ROOT = str(WEB_ROOT)
WHITENOISE_INDEX_FILE = True
# Vite and VitePress put only content-hashed files under assets/.
WHITENOISE_IMMUTABLE_FILE_TEST = r"/assets/"
ENVIRONMENT = os.getenv("APP_ENV", "local")
release_sha = os.getenv("RAILWAY_GIT_COMMIT_SHA")
SCHEMA = os.getenv("RELEASE_SCHEMA") or (f"ledger_{release_sha}" if release_sha else "ledger_local")
if railway_domain := os.getenv("RAILWAY_PUBLIC_DOMAIN"):
    ALLOWED_HOSTS.append(railway_domain)
if not re.fullmatch(r"ledger_[a-z0-9_]{1,48}", SCHEMA):
    raise ImproperlyConfigured("Invalid release schema")
SHARED_SCHEMA = os.getenv("SHARED_SCHEMA", "ledger_shared")
if not re.fullmatch(r"ledger_[a-z0-9_]{1,48}", SHARED_SCHEMA) or SHARED_SCHEMA == SCHEMA:
    raise ImproperlyConfigured("Invalid shared schema")
if ENVIRONMENT in {"production", "preproduction"}:
    if not re.fullmatch(r"ledger_[a-f0-9]{40}", SCHEMA):
        raise ImproperlyConfigured("Deployed schemas require an immutable release SHA")
    PROVIDER_BASE = "https://api.inferindex.dev"
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
elif ENVIRONMENT in {"test", "local"}:
    # The fixture server; native runs (Windows/Linux without Docker) use 127.0.0.1:8081.
    PROVIDER_BASE = os.getenv("PROVIDER_BASE", "http://mock:8081")
else:
    raise ImproperlyConfigured("Unknown APP_ENV")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME", "ledger"),
        "USER": os.getenv("DB_USER", "ledger"),
        "HOST": os.getenv("DB_HOST", "db"),
        "PORT": os.getenv("DB_PORT", "5432"),
        "PASSWORD": os.environ["DB_PASSWORD"],
        "OPTIONS": {
            "sslmode": os.getenv("DB_SSLMODE", "prefer"),
            "connect_timeout": 5,
            "options": f"-c search_path={SCHEMA}",
        },
    }
}
DATABASES["shared"] = {
    **DATABASES["default"],
    "OPTIONS": {**DATABASES["default"]["OPTIONS"], "options": f"-c search_path={SHARED_SCHEMA}"},
}
DATABASE_ROUTERS = ["ledger.routers.SharedRouter"]
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# The browser suite loads every page from one address, so tests allow more per peer.
PUBLIC_PEER_PER_MINUTE = int(
    os.getenv("PUBLIC_PEER_PER_MINUTE", "120" if ENVIRONMENT == "test" else "30")
)
PUBLIC_TOTAL_PER_MINUTE = int(os.getenv("PUBLIC_TOTAL_PER_MINUTE", "120"))
PUBLIC_TOTAL_PER_DAY = int(os.getenv("PUBLIC_TOTAL_PER_DAY", "2500"))
# Where anonymous call counts are sent; empty counts nothing.
USAGE_URL = os.getenv("USAGE_URL", "")
