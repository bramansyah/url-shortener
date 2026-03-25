"""
Model Database - URL Shortener
Tabel: urls, clicks, users
"""
import string
import random
from datetime import datetime, timedelta
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from config import SLUG_LENGTH, DEFAULT_EXPIRY_DAYS

db = SQLAlchemy()


def generate_slug(length=SLUG_LENGTH):
    """Buat kode pendek acak (contoh: aB3xYz)"""
    chars = string.ascii_letters + string.digits
    while True:
        slug = ''.join(random.choices(chars, k=length))
        if not ShortURL.query.filter_by(slug=slug).first():
            return slug


class ShortURL(db.Model):
    """Tabel URL yang dipendekkan"""
    __tablename__ = "short_urls"

    id = db.Column(db.Integer, primary_key=True)
    original_url = db.Column(db.Text, nullable=False)
    slug = db.Column(db.String(30), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), default="")
    is_custom_slug = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)

    # Perlindungan
    password_hash = db.Column(db.String(256), nullable=True)
    max_clicks = db.Column(db.Integer, nullable=True)  # Batas klik, None = unlimited

    # Kedaluwarsa
    expires_at = db.Column(db.DateTime, nullable=True)

    # Statistik
    total_clicks = db.Column(db.Integer, default=0)
    unique_clicks = db.Column(db.Integer, default=0)

    # Metadata
    created_by_ip = db.Column(db.String(50), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relasi
    clicks = db.relationship("Click", backref="short_url", lazy="dynamic", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<ShortURL {self.slug} -> {self.original_url[:50]}>"

    def set_password(self, password):
        if password:
            self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return True
        return check_password_hash(self.password_hash, password)

    @property
    def is_expired(self):
        if self.expires_at and datetime.utcnow() > self.expires_at:
            return True
        return False

    @property
    def is_max_clicks_reached(self):
        if self.max_clicks and self.total_clicks >= self.max_clicks:
            return True
        return False

    @property
    def short_url(self):
        from config import BASE_URL
        return f"{BASE_URL}/{self.slug}"

    def to_dict(self):
        return {
            "id": self.id,
            "original_url": self.original_url,
            "slug": self.slug,
            "short_url": self.short_url,
            "title": self.title,
            "total_clicks": self.total_clicks,
            "unique_clicks": self.unique_clicks,
            "is_active": self.is_active,
            "has_password": bool(self.password_hash),
            "max_clicks": self.max_clicks,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Click(db.Model):
    """Tabel log klik - menyimpan data setiap klik"""
    __tablename__ = "clicks"

    id = db.Column(db.Integer, primary_key=True)
    url_id = db.Column(db.Integer, db.ForeignKey("short_urls.id"), nullable=False)
    ip_address = db.Column(db.String(50), nullable=True)
    user_agent = db.Column(db.Text, nullable=True)
    referrer = db.Column(db.Text, nullable=True)
    country = db.Column(db.String(50), default="Tidak Diketahui")
    city = db.Column(db.String(100), default="")
    device_type = db.Column(db.String(20), default="desktop")  # desktop, mobile, tablet
    browser = db.Column(db.String(50), default="")
    os = db.Column(db.String(50), default="")
    clicked_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def __repr__(self):
        return f"<Click {self.url_id} dari {self.ip_address}>"

    def to_dict(self):
        return {
            "id": self.id,
            "ip_address": self.ip_address,
            "country": self.country,
            "city": self.city,
            "device_type": self.device_type,
            "browser": self.browser,
            "os": self.os,
            "referrer": self.referrer,
            "clicked_at": self.clicked_at.isoformat() if self.clicked_at else None,
        }


class User(db.Model):
    """Tabel pengguna admin"""
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    email = db.Column(db.String(150), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    api_key = db.Column(db.String(64), unique=True, nullable=True)
    urls_created = db.Column(db.Integer, default=0)
    last_login = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    urls = db.relationship("ShortURL", backref="creator", lazy="dynamic")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def generate_api_key(self):
        self.api_key = ''.join(random.choices(string.ascii_letters + string.digits, k=48))
        return self.api_key

    def __repr__(self):
        return f"<User {self.username}>"


def init_db(app):
    """Inisialisasi database"""
    db.init_app(app)
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username="admin").first():
            admin = User(username="admin", email="admin@localhost")
            admin.set_password("admin123")
            admin.generate_api_key()
            db.session.add(admin)
            db.session.commit()
