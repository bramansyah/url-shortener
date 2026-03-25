"""
URL Shortener - Aplikasi Utama
Server Flask + Dashboard Admin + API + Redirect
"""
import json
from datetime import datetime, timedelta
from functools import wraps
from collections import Counter

from flask import (
    Flask, request, redirect, jsonify, render_template,
    session, flash, url_for, abort
)
from config import *
from models import db, init_db, ShortURL, Click, User, generate_slug
from utils import parse_user_agent, validate_url, validate_slug, get_client_ip

# ======================== SETUP ========================
app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URI
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

init_db(app)


# ======================== DEKORATOR ========================
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def api_key_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        api_key = request.headers.get("X-API-Key") or request.args.get("api_key")
        if not api_key:
            return jsonify({"error": "API key diperlukan"}), 401
        user = User.query.filter_by(api_key=api_key, is_active=True).first()
        if not user:
            return jsonify({"error": "API key tidak valid"}), 401
        request.api_user = user
        return f(*args, **kwargs)
    return decorated


# ======================== HALAMAN UTAMA ========================
@app.route("/")
def index():
    """Halaman utama - form pemendek URL"""
    recent_count = ShortURL.query.count()
    total_clicks = db.session.query(db.func.sum(ShortURL.total_clicks)).scalar() or 0
    return render_template("index.html", recent_count=recent_count, total_clicks=total_clicks)


@app.route("/shorten", methods=["POST"])
def shorten_url():
    """Proses pemendek URL dari halaman utama"""
    original_url = request.form.get("url", "").strip()
    custom_slug = request.form.get("custom_slug", "").strip()
    title = request.form.get("title", "").strip()
    password = request.form.get("password", "").strip()
    max_clicks = request.form.get("max_clicks", "").strip()
    expiry_days = request.form.get("expiry_days", "").strip()

    # Validasi URL
    if not original_url:
        flash("URL tidak boleh kosong!", "error")
        return redirect(url_for("index"))

    if not original_url.startswith(("http://", "https://")):
        original_url = "https://" + original_url

    if not validate_url(original_url):
        flash("Format URL tidak valid!", "error")
        return redirect(url_for("index"))

    # Validasi custom slug
    if custom_slug:
        if len(custom_slug) < MIN_CUSTOM_SLUG_LENGTH or len(custom_slug) > MAX_CUSTOM_SLUG_LENGTH:
            flash(f"Slug kustom harus {MIN_CUSTOM_SLUG_LENGTH}-{MAX_CUSTOM_SLUG_LENGTH} karakter!", "error")
            return redirect(url_for("index"))
        if not validate_slug(custom_slug):
            flash("Slug hanya boleh huruf, angka, strip (-) dan garis bawah (_)!", "error")
            return redirect(url_for("index"))
        if ShortURL.query.filter_by(slug=custom_slug).first():
            flash("Slug sudah digunakan! Pilih yang lain.", "error")
            return redirect(url_for("index"))
        slug = custom_slug
        is_custom = True
    else:
        slug = generate_slug()
        is_custom = False

    # Buat short URL
    short = ShortURL(
        original_url=original_url,
        slug=slug,
        title=title or original_url[:100],
        is_custom_slug=is_custom,
        created_by_ip=get_client_ip(request),
        user_id=session.get("user_id"),
    )

    if password:
        short.set_password(password)

    if max_clicks:
        try:
            short.max_clicks = int(max_clicks)
        except ValueError:
            pass

    if expiry_days:
        try:
            short.expires_at = datetime.utcnow() + timedelta(days=int(expiry_days))
        except ValueError:
            pass

    db.session.add(short)
    if session.get("user_id"):
        user = User.query.get(session["user_id"])
        if user:
            user.urls_created += 1
    db.session.commit()

    flash(f"Berhasil! Link pendek Anda: {short.short_url}", "success")
    return render_template("result.html", short=short)


# ======================== REDIRECT (INTI) ========================
@app.route("/<slug>")
def redirect_url(slug):
    """Redirect dari link pendek ke URL asli"""
    short = ShortURL.query.filter_by(slug=slug).first()

    if not short:
        return render_template("404.html"), 404

    if not short.is_active:
        return render_template("disabled.html"), 410

    if short.is_expired:
        return render_template("expired.html"), 410

    if short.is_max_clicks_reached:
        return render_template("max_clicks.html"), 410

    # Cek password
    if short.password_hash:
        if request.method == "GET" and not request.args.get("_pw_verified"):
            return render_template("password.html", slug=slug)

    # Catat klik
    _record_click(short)

    return redirect(short.original_url, code=302)


@app.route("/<slug>/password", methods=["POST"])
def verify_password(slug):
    """Verifikasi password untuk link terlindungi"""
    short = ShortURL.query.filter_by(slug=slug).first_or_404()
    password = request.form.get("password", "")

    if short.check_password(password):
        _record_click(short)
        return redirect(short.original_url, code=302)
    else:
        flash("Password salah!", "error")
        return render_template("password.html", slug=slug)


@app.route("/<slug>/stats")
def url_stats_public(slug):
    """Halaman statistik publik untuk sebuah link"""
    short = ShortURL.query.filter_by(slug=slug).first_or_404()

    clicks = Click.query.filter_by(url_id=short.id).order_by(Click.clicked_at.desc()).limit(100).all()

    # Data grafik 7 hari
    chart_data = _get_click_chart(short.id, 7)

    # Statistik perangkat
    device_stats = _get_device_stats(short.id)
    browser_stats = _get_browser_stats(short.id)
    country_stats = _get_country_stats(short.id)
    referrer_stats = _get_referrer_stats(short.id)

    return render_template(
        "stats.html", short=short, clicks=clicks,
        chart_data=chart_data, device_stats=device_stats,
        browser_stats=browser_stats, country_stats=country_stats,
        referrer_stats=referrer_stats,
    )


# ======================== AUTH ========================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        user = User.query.filter_by(username=username, is_active=True).first()
        if user and user.check_password(password):
            session["user_id"] = user.id
            session["username"] = user.username
            user.last_login = datetime.utcnow()
            db.session.commit()
            return redirect(url_for("dashboard"))
        flash("Username atau password salah!", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ======================== DASHBOARD ========================
@app.route("/dashboard")
@login_required
def dashboard():
    """Dashboard admin - statistik keseluruhan"""
    user_id = session["user_id"]
    today = datetime.utcnow().date()

    total_urls = ShortURL.query.filter_by(user_id=user_id).count()
    total_clicks = db.session.query(db.func.sum(ShortURL.total_clicks)).filter(
        ShortURL.user_id == user_id
    ).scalar() or 0

    today_clicks = Click.query.join(ShortURL).filter(
        ShortURL.user_id == user_id,
        Click.clicked_at >= datetime.combine(today, datetime.min.time())
    ).count()

    active_urls = ShortURL.query.filter_by(user_id=user_id, is_active=True).count()

    # URL terpopuler
    top_urls = (ShortURL.query.filter_by(user_id=user_id)
                .order_by(ShortURL.total_clicks.desc()).limit(10).all())

    # Grafik 30 hari
    chart_data = []
    for i in range(30):
        date = today - timedelta(days=29 - i)
        count = Click.query.join(ShortURL).filter(
            ShortURL.user_id == user_id,
            Click.clicked_at >= datetime.combine(date, datetime.min.time()),
            Click.clicked_at < datetime.combine(date + timedelta(days=1), datetime.min.time()),
        ).count()
        chart_data.append({"date": date.strftime("%d/%m"), "count": count})

    # URL terbaru
    recent_urls = (ShortURL.query.filter_by(user_id=user_id)
                   .order_by(ShortURL.created_at.desc()).limit(10).all())

    return render_template(
        "dashboard.html",
        total_urls=total_urls, total_clicks=total_clicks,
        today_clicks=today_clicks, active_urls=active_urls,
        top_urls=top_urls, chart_data=chart_data, recent_urls=recent_urls,
    )


@app.route("/dashboard/urls")
@login_required
def dashboard_urls():
    """Daftar semua URL milik pengguna"""
    user_id = session["user_id"]
    page = request.args.get("page", 1, type=int)
    search = request.args.get("search", "")

    query = ShortURL.query.filter_by(user_id=user_id)
    if search:
        query = query.filter(
            (ShortURL.original_url.contains(search)) |
            (ShortURL.slug.contains(search)) |
            (ShortURL.title.contains(search))
        )

    urls = query.order_by(ShortURL.created_at.desc()).paginate(page=page, per_page=20)
    return render_template("urls.html", urls=urls, search=search)


@app.route("/dashboard/urls/<int:url_id>")
@login_required
def dashboard_url_detail(url_id):
    """Detail & statistik satu URL"""
    short = ShortURL.query.filter_by(id=url_id, user_id=session["user_id"]).first_or_404()

    clicks = Click.query.filter_by(url_id=short.id).order_by(Click.clicked_at.desc()).limit(100).all()
    chart_data = _get_click_chart(short.id, 30)
    device_stats = _get_device_stats(short.id)
    browser_stats = _get_browser_stats(short.id)
    country_stats = _get_country_stats(short.id)
    referrer_stats = _get_referrer_stats(short.id)
    hourly_stats = _get_hourly_stats(short.id)

    return render_template(
        "url_detail.html", short=short, clicks=clicks,
        chart_data=chart_data, device_stats=device_stats,
        browser_stats=browser_stats, country_stats=country_stats,
        referrer_stats=referrer_stats, hourly_stats=hourly_stats,
    )


@app.route("/dashboard/urls/<int:url_id>/toggle", methods=["POST"])
@login_required
def toggle_url(url_id):
    """Aktifkan/nonaktifkan URL"""
    short = ShortURL.query.filter_by(id=url_id, user_id=session["user_id"]).first_or_404()
    short.is_active = not short.is_active
    db.session.commit()
    status = "diaktifkan" if short.is_active else "dinonaktifkan"
    flash(f"Link /{short.slug} telah {status}.", "success")
    return redirect(url_for("dashboard_url_detail", url_id=url_id))


@app.route("/dashboard/urls/<int:url_id>/delete", methods=["POST"])
@login_required
def delete_url(url_id):
    """Hapus URL"""
    short = ShortURL.query.filter_by(id=url_id, user_id=session["user_id"]).first_or_404()
    db.session.delete(short)
    db.session.commit()
    flash("Link berhasil dihapus!", "success")
    return redirect(url_for("dashboard_urls"))


@app.route("/dashboard/urls/<int:url_id>/edit", methods=["POST"])
@login_required
def edit_url(url_id):
    """Edit URL"""
    short = ShortURL.query.filter_by(id=url_id, user_id=session["user_id"]).first_or_404()
    short.title = request.form.get("title", short.title)
    new_url = request.form.get("original_url", "").strip()
    if new_url and validate_url(new_url):
        short.original_url = new_url
    db.session.commit()
    flash("Link berhasil diperbarui!", "success")
    return redirect(url_for("dashboard_url_detail", url_id=url_id))


# ======================== REST API ========================
@app.route("/api/v1/shorten", methods=["POST"])
@api_key_required
def api_shorten():
    """API: Buat link pendek baru"""
    data = request.get_json()
    if not data or not data.get("url"):
        return jsonify({"error": "Field 'url' wajib diisi"}), 400

    original_url = data["url"]
    if not original_url.startswith(("http://", "https://")):
        original_url = "https://" + original_url

    if not validate_url(original_url):
        return jsonify({"error": "Format URL tidak valid"}), 400

    custom_slug = data.get("slug", "")
    if custom_slug:
        if not validate_slug(custom_slug):
            return jsonify({"error": "Format slug tidak valid"}), 400
        if ShortURL.query.filter_by(slug=custom_slug).first():
            return jsonify({"error": "Slug sudah digunakan"}), 409
        slug = custom_slug
    else:
        slug = generate_slug()

    short = ShortURL(
        original_url=original_url,
        slug=slug,
        title=data.get("title", original_url[:100]),
        is_custom_slug=bool(custom_slug),
        user_id=request.api_user.id,
        created_by_ip=get_client_ip(request),
    )

    if data.get("password"):
        short.set_password(data["password"])
    if data.get("max_clicks"):
        short.max_clicks = int(data["max_clicks"])
    if data.get("expiry_days"):
        short.expires_at = datetime.utcnow() + timedelta(days=int(data["expiry_days"]))

    db.session.add(short)
    request.api_user.urls_created += 1
    db.session.commit()

    return jsonify({"success": True, "data": short.to_dict()}), 201


@app.route("/api/v1/urls", methods=["GET"])
@api_key_required
def api_list_urls():
    """API: Daftar semua URL"""
    urls = ShortURL.query.filter_by(user_id=request.api_user.id).order_by(
        ShortURL.created_at.desc()
    ).all()
    return jsonify({"success": True, "data": [u.to_dict() for u in urls]})


@app.route("/api/v1/urls/<slug>/stats", methods=["GET"])
@api_key_required
def api_url_stats(slug):
    """API: Statistik URL"""
    short = ShortURL.query.filter_by(slug=slug, user_id=request.api_user.id).first()
    if not short:
        return jsonify({"error": "URL tidak ditemukan"}), 404

    clicks = Click.query.filter_by(url_id=short.id).order_by(Click.clicked_at.desc()).limit(50).all()
    return jsonify({
        "success": True,
        "data": short.to_dict(),
        "clicks": [c.to_dict() for c in clicks],
    })


@app.route("/api/v1/urls/<slug>", methods=["DELETE"])
@api_key_required
def api_delete_url(slug):
    """API: Hapus URL"""
    short = ShortURL.query.filter_by(slug=slug, user_id=request.api_user.id).first()
    if not short:
        return jsonify({"error": "URL tidak ditemukan"}), 404
    db.session.delete(short)
    db.session.commit()
    return jsonify({"success": True, "message": "URL berhasil dihapus"})


# ======================== FUNGSI INTERNAL ========================
def _record_click(short):
    """Catat data klik"""
    ip = get_client_ip(request)
    ua_string = request.user_agent.string
    device_type, browser, os_name = parse_user_agent(ua_string)

    click = Click(
        url_id=short.id,
        ip_address=ip,
        user_agent=ua_string,
        referrer=request.referrer or "",
        device_type=device_type,
        browser=browser,
        os=os_name,
    )
    db.session.add(click)

    short.total_clicks += 1

    # Cek klik unik berdasarkan IP
    existing = Click.query.filter_by(url_id=short.id, ip_address=ip).first()
    if not existing or existing.id == click.id:
        short.unique_clicks += 1

    db.session.commit()


def _get_click_chart(url_id, days):
    """Data grafik klik harian"""
    today = datetime.utcnow().date()
    data = []
    for i in range(days):
        date = today - timedelta(days=days - 1 - i)
        count = Click.query.filter(
            Click.url_id == url_id,
            Click.clicked_at >= datetime.combine(date, datetime.min.time()),
            Click.clicked_at < datetime.combine(date + timedelta(days=1), datetime.min.time()),
        ).count()
        data.append({"date": date.strftime("%d/%m"), "count": count})
    return data


def _get_device_stats(url_id):
    """Statistik tipe perangkat"""
    clicks = Click.query.filter_by(url_id=url_id).all()
    counter = Counter(c.device_type for c in clicks)
    total = len(clicks) or 1
    return [{"name": k, "count": v, "percent": round(v / total * 100, 1)} for k, v in counter.most_common(5)]


def _get_browser_stats(url_id):
    """Statistik browser"""
    clicks = Click.query.filter_by(url_id=url_id).all()
    counter = Counter(c.browser.split(" ")[0] for c in clicks if c.browser)
    total = len(clicks) or 1
    return [{"name": k, "count": v, "percent": round(v / total * 100, 1)} for k, v in counter.most_common(5)]


def _get_country_stats(url_id):
    """Statistik negara"""
    clicks = Click.query.filter_by(url_id=url_id).all()
    counter = Counter(c.country for c in clicks)
    total = len(clicks) or 1
    return [{"name": k, "count": v, "percent": round(v / total * 100, 1)} for k, v in counter.most_common(10)]


def _get_referrer_stats(url_id):
    """Statistik sumber trafik"""
    clicks = Click.query.filter_by(url_id=url_id).all()
    referrers = []
    for c in clicks:
        if c.referrer:
            try:
                from urllib.parse import urlparse
                domain = urlparse(c.referrer).netloc or "Langsung"
            except Exception:
                domain = "Langsung"
        else:
            domain = "Langsung"
        referrers.append(domain)

    counter = Counter(referrers)
    total = len(clicks) or 1
    return [{"name": k, "count": v, "percent": round(v / total * 100, 1)} for k, v in counter.most_common(10)]


def _get_hourly_stats(url_id):
    """Statistik klik per jam"""
    clicks = Click.query.filter_by(url_id=url_id).all()
    counter = Counter(c.clicked_at.hour for c in clicks if c.clicked_at)
    return [{"hour": h, "count": counter.get(h, 0)} for h in range(24)]


# ======================== HALAMAN ERROR ========================
@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404


# ======================== JALANKAN ========================
if __name__ == "__main__":
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=FLASK_DEBUG)
