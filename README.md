# ✂️ LinkPendek - Pemendek URL dengan Statistik Klik

Aplikasi pemendek URL lengkap dengan dashboard statistik, proteksi password, kedaluwarsa otomatis, dan REST API.

---

## ✨ Fitur

- **Pendekkan URL** — Buat link pendek dari URL panjang dalam sekejap
- **Slug Kustom** — Buat slug sesuai keinginan (contoh: `/promo-saya`)
- **Proteksi Password** — Lindungi link dengan password
- **Kedaluwarsa Otomatis** — Atur batas waktu link
- **Batas Klik** — Link otomatis nonaktif setelah jumlah klik tertentu
- **Dashboard Admin** — Statistik lengkap dengan grafik interaktif
- **Statistik Detail** — Perangkat, browser, OS, sumber trafik, negara, klik per jam
- **REST API** — Integrasikan ke aplikasi lain dengan API key
- **Responsif** — Tampilan bagus di desktop dan mobile

---

## 🚀 Cara Memulai

### 1. Clone & Install

```bash
git clone https://github.com/bramansyah/url-shortener.git
cd url-shortener

# Install dependensi
pip install -r requirements.txt

# Salin konfigurasi
cp .env.example .env
```

### 2. Jalankan

```bash
python app.py
```

Buka browser: `http://localhost:5000`

### 3. Login Dashboard

Buka `http://localhost:5000/login`
- Username: `admin`
- Password: `admin123`

---

## 📁 Struktur Proyek

```
url-shortener/
├── app.py              # Server Flask + semua route
├── config.py           # Konfigurasi aplikasi
├── models.py           # Model database (3 tabel)
├── utils.py            # Utilitas (validasi, parsing UA)
├── requirements.txt    # Dependensi Python
├── .env.example        # Contoh konfigurasi
└── templates/
    ├── base.html        # Template dasar + navbar
    ├── index.html       # Halaman utama + form
    ├── result.html      # Hasil link pendek
    ├── login.html       # Halaman login
    ├── dashboard.html   # Dashboard statistik
    ├── urls.html        # Daftar link
    ├── url_detail.html  # Detail + statistik per link
    ├── stats.html       # Statistik publik
    ├── password.html    # Form password
    ├── 404.html         # Halaman tidak ditemukan
    ├── disabled.html    # Link nonaktif
    ├── expired.html     # Link kedaluwarsa
    └── max_clicks.html  # Batas klik tercapai
```

---

## 🔌 REST API

Semua endpoint API memerlukan header `X-API-Key`.

### Buat Link Pendek
```bash
curl -X POST http://localhost:5000/api/v1/shorten \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "slug": "contoh", "expiry_days": 7}'
```

### Daftar Semua URL
```bash
curl http://localhost:5000/api/v1/urls \
  -H "X-API-Key: YOUR_API_KEY"
```

### Statistik URL
```bash
curl http://localhost:5000/api/v1/urls/contoh/stats \
  -H "X-API-Key: YOUR_API_KEY"
```

### Hapus URL
```bash
curl -X DELETE http://localhost:5000/api/v1/urls/contoh \
  -H "X-API-Key: YOUR_API_KEY"
```

---

## 📊 Data Statistik yang Dilacak

| Data | Keterangan |
|------|------------|
| Total Klik | Jumlah seluruh klik |
| Klik Unik | Berdasarkan IP address |
| Perangkat | Desktop, Mobile, Tablet |
| Browser | Chrome, Firefox, Safari, dll |
| Sistem Operasi | Windows, macOS, Android, iOS |
| Sumber Trafik | Dari mana pengunjung datang |
| Klik per Jam | Distribusi klik dalam 24 jam |
| Klik Harian | Grafik klik 30 hari terakhir |

---

## ⚠️ Catatan

- Ganti `SECRET_KEY` dan `ADMIN_PASSWORD` sebelum deploy ke production
- Untuk deploy, gunakan **gunicorn**: `gunicorn app:app`
- Database default SQLite, bisa diganti ke PostgreSQL/MySQL lewat `DATABASE_URI`
