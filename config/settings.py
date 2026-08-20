from pathlib import Path
import environ

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env(DEBUG=(bool, False), MAX_UPLOAD_MB=(int, 10))
environ.Env.read_env(BASE_DIR / ".env")
SECRET_KEY = env("SECRET_KEY", default="dev-only-key-change-me")
DEBUG = env("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
INSTALLED_APPS = [
 "django.contrib.admin","django.contrib.auth","django.contrib.contenttypes","django.contrib.sessions",
 "django.contrib.messages","django.contrib.staticfiles","rest_framework","django_filters","drf_spectacular","axes",
 "apps.accounts","apps.devices","apps.organizations","apps.shipments","apps.recalls","apps.audits","apps.reports","apps.pms.apps.PmsConfig",
]
MIDDLEWARE = [
 "django.middleware.security.SecurityMiddleware","whitenoise.middleware.WhiteNoiseMiddleware",
 "django.contrib.sessions.middleware.SessionMiddleware","django.middleware.common.CommonMiddleware",
 "django.middleware.csrf.CsrfViewMiddleware","django.contrib.auth.middleware.AuthenticationMiddleware",
 "axes.middleware.AxesMiddleware","django.contrib.messages.middleware.MessageMiddleware",
 "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF="config.urls"
TEMPLATES=[{"BACKEND":"django.template.backends.django.DjangoTemplates","DIRS":[BASE_DIR/"templates"],"APP_DIRS":True,"OPTIONS":{"context_processors":["django.template.context_processors.request","django.contrib.auth.context_processors.auth","django.contrib.messages.context_processors.messages"]}}]
WSGI_APPLICATION="config.wsgi.application"
db_url=env("DATABASE_URL", default=f"sqlite:///{BASE_DIR/'db.sqlite3'}")
DATABASES={"default":env.db_url_config(db_url)}
AUTH_USER_MODEL="accounts.User"
AUTHENTICATION_BACKENDS=["axes.backends.AxesStandaloneBackend","django.contrib.auth.backends.ModelBackend"]
AUTH_PASSWORD_VALIDATORS=[
 {"NAME":"django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
 {"NAME":"django.contrib.auth.password_validation.MinimumLengthValidator","OPTIONS":{"min_length":10}},
 {"NAME":"django.contrib.auth.password_validation.CommonPasswordValidator"},
 {"NAME":"django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE="ko-kr"; TIME_ZONE="Asia/Seoul"; USE_I18N=True; USE_TZ=True
STATIC_URL="static/"; STATIC_ROOT=BASE_DIR/"staticfiles"; STATICFILES_DIRS=[BASE_DIR/"static"]
MEDIA_URL="media/"; MEDIA_ROOT=BASE_DIR/"media"; DEFAULT_AUTO_FIELD="django.db.models.BigAutoField"
LOGIN_REDIRECT_URL="dashboard"; LOGOUT_REDIRECT_URL="login"
AXES_FAILURE_LIMIT=5; AXES_COOLOFF_TIME=1; AXES_RESET_ON_SUCCESS=True
FILE_UPLOAD_MAX_MEMORY_SIZE=env("MAX_UPLOAD_MB")*1024*1024
CELERY_BROKER_URL=env("REDIS_URL", default="redis://localhost:6379/0"); CELERY_RESULT_BACKEND=CELERY_BROKER_URL
MRI_API_URL=env("MRI_API_URL", default="")
MRI_API_KEY=env("MRI_API_KEY", default="")
ENVIRONMENT=env("ENVIRONMENT", default="development")
IS_PRODUCTION=ENVIRONMENT.lower()=="production"
REST_FRAMEWORK={"DEFAULT_AUTHENTICATION_CLASSES":["rest_framework.authentication.SessionAuthentication","rest_framework.authentication.BasicAuthentication"],"DEFAULT_PERMISSION_CLASSES":["rest_framework.permissions.IsAuthenticated"],"DEFAULT_FILTER_BACKENDS":["django_filters.rest_framework.DjangoFilterBackend","rest_framework.filters.SearchFilter","rest_framework.filters.OrderingFilter"],"DEFAULT_PAGINATION_CLASS":"rest_framework.pagination.PageNumberPagination","PAGE_SIZE":25,"DEFAULT_SCHEMA_CLASS":"drf_spectacular.openapi.AutoSchema","EXCEPTION_HANDLER":"config.exceptions.api_exception_handler"}
SPECTACULAR_SETTINGS={"TITLE":"Medical AI PMS/CAPA API","VERSION":"2.0.0","DESCRIPTION":"UDI 추적, 의료 AI 이상사례, PMS 및 CAPA 대응 API"}
SECURE_CONTENT_TYPE_NOSNIFF=True; X_FRAME_OPTIONS="DENY"; CSRF_COOKIE_HTTPONLY=True; SESSION_COOKIE_HTTPONLY=True
SECURE_HSTS_SECONDS=31536000 if IS_PRODUCTION else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS=IS_PRODUCTION
SECURE_HSTS_PRELOAD=IS_PRODUCTION
SECURE_SSL_REDIRECT=IS_PRODUCTION
SESSION_COOKIE_SECURE=IS_PRODUCTION
CSRF_COOKIE_SECURE=IS_PRODUCTION
