from .settings import *  # noqa: F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "demo_local.sqlite3",
    }
}
DEBUG = True
DEMO_MODE = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
