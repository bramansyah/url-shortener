"""
Konfigurasi aplikasi URL Shortener
"""
import os
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "ganti-ini-dengan-string-acak-panjang")
DATABASE_URI = os.getenv("DATABASE_URI", "sqlite:///urlshortener.db")
BASE_URL = os.getenv("BASE_URL", "http://localhost:5000")

# Admin
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")

# Pengaturan link
DEFAULT_EXPIRY_DAYS = 30
MAX_CUSTOM_SLUG_LENGTH = 30
MIN_CUSTOM_SLUG_LENGTH = 3
SLUG_LENGTH = 6  # Panjang kode pendek otomatis

# Rate limiting
RATE_LIMIT_PER_MINUTE = 30
RATE_LIMIT_PER_HOUR = 200

# Flask
FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")
FLASK_PORT = int(os.getenv("FLASK_PORT", 5000))
FLASK_DEBUG = os.getenv("FLASK_DEBUG", "True").lower() == "true"
