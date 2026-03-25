"""
Utilitas untuk parsing User-Agent, deteksi perangkat, dll.
"""
import re
from user_agents import parse as ua_parse


def parse_user_agent(ua_string):
    """
    Parsing informasi dari User-Agent string
    Mengembalikan: device_type, browser, os
    """
    if not ua_string:
        return "desktop", "Tidak Diketahui", "Tidak Diketahui"

    try:
        ua = ua_parse(ua_string)

        # Tipe perangkat
        if ua.is_mobile:
            device_type = "mobile"
        elif ua.is_tablet:
            device_type = "tablet"
        elif ua.is_bot:
            device_type = "bot"
        else:
            device_type = "desktop"

        # Browser
        browser = f"{ua.browser.family}"
        if ua.browser.version_string:
            browser += f" {ua.browser.version_string}"

        # Sistem operasi
        os_name = f"{ua.os.family}"
        if ua.os.version_string:
            os_name += f" {ua.os.version_string}"

        return device_type, browser, os_name

    except Exception:
        return "desktop", "Tidak Diketahui", "Tidak Diketahui"


def validate_url(url):
    """Validasi apakah URL valid"""
    pattern = re.compile(
        r'^https?://'
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+'
        r'(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|'
        r'localhost|'
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'
        r'(?::\d+)?'
        r'(?:/?|[/?]\S+)$', re.IGNORECASE
    )
    return bool(pattern.match(url))


def validate_slug(slug):
    """Validasi custom slug (hanya huruf, angka, strip)"""
    pattern = re.compile(r'^[a-zA-Z0-9_-]+$')
    return bool(pattern.match(slug))


def get_client_ip(request):
    """Ambil IP asli dari request (mendukung proxy)"""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    elif request.headers.get('X-Real-Ip'):
        return request.headers.get('X-Real-Ip')
    return request.remote_addr or "0.0.0.0"
