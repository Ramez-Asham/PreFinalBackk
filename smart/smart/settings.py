# from pathlib import Path
# from datetime import timedelta
# import mongoengine
# import os
# from dotenv import load_dotenv
# import firebase_admin
# from firebase_admin import credentials

# # Load .env relative to this file (works regardless of CWD)
# load_dotenv(Path(__file__).resolve().parent.parent / '.env')

# BASE_DIR = Path(__file__).resolve().parent.parent
# SECRET_KEY = os.getenv('SECRET_KEY')
# DEBUG = os.getenv('DEBUG') == 'True'
# ALLOWED_HOSTS = ['*']

# INSTALLED_APPS = [
#     'django.contrib.admin',
#     'django.contrib.auth',
#     'django.contrib.contenttypes',
#     'django.contrib.sessions',
#     'django.contrib.messages',
#     'django.contrib.staticfiles',

#     # Third party
#     'rest_framework',
#     'rest_framework_simplejwt',
#     'corsheaders',

#     # Your apps
#     'shared',
#     'users',
#     'locations',
#     'emergency',
#     'ai_features',

# ]

# MIDDLEWARE = [
#     'corsheaders.middleware.CorsMiddleware',
#     'django.middleware.security.SecurityMiddleware',
#     'django.contrib.sessions.middleware.SessionMiddleware',
#     'django.middleware.common.CommonMiddleware',
#     'django.middleware.csrf.CsrfViewMiddleware',
#     'django.contrib.auth.middleware.AuthenticationMiddleware',
#     'django.contrib.messages.middleware.MessageMiddleware',
#     'django.middleware.clickjacking.XFrameOptionsMiddleware',
# ]

# ROOT_URLCONF = 'smart.urls'

# TEMPLATES = [
#     {
#         'BACKEND': 'django.template.backends.django.DjangoTemplates',
#         'DIRS': [],
#         'APP_DIRS': True,
#         'OPTIONS': {
#             'context_processors': [
#                 'django.template.context_processors.debug',
#                 'django.template.context_processors.request',
#                 'django.contrib.auth.context_processors.auth',
#                 'django.contrib.messages.context_processors.messages',
#             ],
#         },
#     },
# ]

# WSGI_APPLICATION = 'smart.wsgi.application'

# # ── SQLite for Django internals only (admin, sessions) ──
# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.sqlite3',
#         'NAME': BASE_DIR / 'db.sqlite3',
#     }
# }

# # ── MongoDB via MongoEngine (your actual app data) ──
# MONGO_USERNAME = os.getenv('MONGO_USERNAME', 'SMART')
# MONGO_PASSWORD = os.getenv('MONGO_PASSWORD', '')
# ATLAS_URI = f"mongodb+srv://{MONGO_USERNAME}:{MONGO_PASSWORD}@cluster0.z2ssmc7.mongodb.net/smart?appName=Cluster0"
# mongoengine.connect(host=ATLAS_URI)

# # Hard guard: prevent any other code from connecting to a different DB
# import mongoengine as _me
# _original_connect = _me.connect
# def _guarded_connect(*args, **kwargs):
#     db = kwargs.get('db') or (args[0] if args else None)
#     if db and db != 'smart':
#         raise RuntimeError(f"[GUARD] Blocked connection to database '{db}'. Only 'smart' is allowed.")
#     if 'host' in kwargs and 'test' in kwargs['host'].split('/')[-1].split('?')[0]:
#         raise RuntimeError(f"[GUARD] Blocked connection URI targeting 'test' database.")
#     return _original_connect(*args, **kwargs)
# _me.connect = _guarded_connect

# # ── JWT ──
# SIMPLE_JWT = {
#     'ACCESS_TOKEN_LIFETIME': timedelta(hours=12),
#     'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
#     'AUTH_HEADER_TYPES': ('Bearer',),
#     'ROTATE_REFRESH_TOKENS': True,
# }

# # ── REST Framework ──
# REST_FRAMEWORK = {
#     'DEFAULT_AUTHENTICATION_CLASSES': (
#         'shared.authentication.MongoJWTAuthentication',
#     ),
#     'DEFAULT_PERMISSION_CLASSES': (
#         'rest_framework.permissions.IsAuthenticated',
#     ),
# }

# # ── Auth backends ──
# AUTHENTICATION_BACKENDS = [
#     'shared.backends.MongoAuthBackend',
#     'django.contrib.auth.backends.ModelBackend',
# ]

# AUTH_PASSWORD_VALIDATORS = [
#     {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
#     {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
#     {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
#     {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
# ]

# LANGUAGE_CODE = 'en-us'
# TIME_ZONE = 'UTC'
# USE_I18N = True
# USE_TZ = True

# STATIC_URL = 'static/'
# DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# GOOGLE_CLIENT_ID = '486768143832-6ugm2qd44t0m6qe3o44c87p9sbgr5kln.apps.googleusercontent.com'
# GOOGLE_CLIENT_SECRET = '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'


# # Only initialize if not already initialized
# # Only initialize if not already initialized
# if not firebase_admin._apps:
#     cred_path = os.getenv('FIREBASE_CREDENTIALS_PATH',
#                           'firebase-credentials.json')
#     if os.path.exists(cred_path):
#         cred = credentials.Certificate(cred_path)
#         firebase_admin.initialize_app(cred)
#     else:
#         print(
#             "[WARNING] Firebase credentials file not found. FCM notifications disabled.")

# # python manage.py runserver 0.0.0.0:8000

# CORS_ALLOW_ALL_ORIGINS = True

from pathlib import Path
from datetime import timedelta
import mongoengine
import os

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*args, **kwargs):
        return None

load_dotenv()  # Load variables from .env file

import firebase_admin
from firebase_admin import credentials

# Load .env relative to this file (works regardless of CWD)
load_dotenv(Path(__file__).resolve().parent.parent / '.env')

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv('SECRET_KEY')
DEBUG = os.getenv('DEBUG') == 'True'
ALLOWED_HOSTS = ['*']
AGORA_APP_ID = (os.environ.get('AGORA_APP_ID') or '').strip('"\' ')
AGORA_APP_CERTIFICATE = (os.environ.get('AGORA_APP_CERTIFICATE') or '').strip('"\' ')
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party
    'corsheaders',
    'rest_framework',
    'rest_framework_simplejwt',

    # Your apps
    'shared',
    'users',
    'locations',
    'emergency',
    'ai_features',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'smart.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'smart.wsgi.application'

# ── SQLite for Django internals only (admin, sessions) ──
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# ── MongoDB via MongoEngine (your actual app data) ──
MONGO_USERNAME = os.getenv('MONGO_USERNAME', 'SMART')
MONGO_PASSWORD = os.getenv('MONGO_PASSWORD', '')
# Read full URI from .env if available, otherwise build it
ATLAS_URI = os.getenv(
    'ATLAS_URI',
    f"mongodb+srv://{MONGO_USERNAME}:{MONGO_PASSWORD}@cluster0.z2ssmc7.mongodb.net/smart?appName=Cluster0"
)

try:
    import certifi
    mongoengine.connect(
        host=ATLAS_URI,
        serverSelectionTimeoutMS=5000,   # fail fast instead of hanging 21 s
        connectTimeoutMS=5000,
        tlsCAFile=certifi.where()        # prevents SSL handshake/certificate verification errors
    )
    print("[INFO] MongoDB connected successfully.")
except Exception as _mongo_err:
    print(f"[WARNING] MongoDB connection failed at startup: {_mongo_err}")
    print("[WARNING] The server will start but database operations will fail until MongoDB is reachable.")

# Hard guard: prevent any other code from connecting to a different DB
import mongoengine as _me
_original_connect = _me.connect
def _guarded_connect(*args, **kwargs):
    db = kwargs.get('db') or (args[0] if args else None)
    if db and db != 'smart':
        raise RuntimeError(f"[GUARD] Blocked connection to database '{db}'. Only 'smart' is allowed.")
    if 'host' in kwargs and 'test' in kwargs['host'].split('/')[-1].split('?')[0]:
        raise RuntimeError(f"[GUARD] Blocked connection URI targeting 'test' database.")
    return _original_connect(*args, **kwargs)
_me.connect = _guarded_connect

# ── JWT ──
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=7),  # ← Changed from hours=12
    'REFRESH_TOKEN_LIFETIME': timedelta(days=30),
    'AUTH_HEADER_TYPES': ('Bearer',),
    'ROTATE_REFRESH_TOKENS': True,
}

# ── REST Framework ──
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'shared.authentication.MongoJWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
}

# ── Auth backends ──
AUTHENTICATION_BACKENDS = [
    'shared.backends.MongoAuthBackend',
    'django.contrib.auth.backends.ModelBackend',
]

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID')
GOOGLE_CLIENT_SECRET = os.getenv('GOOGLE_CLIENT_SECRET')

# ── Firebase Initialization ──
if not firebase_admin._apps:
    # Build absolute path to ensure the file is found regardless of where manage.py is run
    default_cred_path = BASE_DIR / 'smartaid-62106-firebase-adminsdk-fbsvc-db57a16b3a.json'
    cred_path = os.getenv('FIREBASE_CREDENTIALS_PATH', default_cred_path)

    if os.path.exists(cred_path):
        try:
            cred = credentials.Certificate(str(cred_path))
            firebase_admin.initialize_app(cred)
            print("[INFO] Firebase Admin SDK initialized successfully.")
        except Exception as e:
            print(f"[ERROR] Failed to initialize Firebase: {e}")
    else:
        print(
            "[WARNING] Firebase credentials file not found. FCM notifications disabled.")

# ── CORS ──
CORS_ALLOW_ALL_ORIGINS = True  # Restrict in production
