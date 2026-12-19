import io
import json
import os
import re
import secrets
import time
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

import requests
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, request, send_from_directory, session
from werkzeug.utils import secure_filename

try:
    from PIL import Image
except ImportError:
    Image = None

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
CANONICAL_BASE = 'https://aman-dataloom.vercel.app'

app = Flask(__name__, static_folder='assets')
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')

CMS_TABLES = {
    'services': 'services',
    'projects': 'projects',
    'certificates': 'certificates',
    'writing': 'writing_samples',
    'reviews': 'reviews',
}

ALLOWED_IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.webp', '.svg'}
ALLOWED_FILE_EXTS = {'.xlsx', '.csv', '.pbix', '.pdf', '.sql'}

# Simple in-memory sliding-window rate limiter per IP
_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)


def _is_rate_limited(bucket_key: str, max_requests: int, window_seconds: int) -> bool:
    now = time.time()
    ip = request.headers.get('X-Forwarded-For', request.remote_addr or 'unknown').split(',')[0].strip()
    key = f'{bucket_key}:{ip}'
    recent = [t for t in _RATE_BUCKETS[key] if now - t < window_seconds]
    if len(recent) >= max_requests:
        _RATE_BUCKETS[key] = recent
        return True
    recent.append(now)
    _RATE_BUCKETS[key] = recent
    return False


# --- PAGE ROUTES ---
@app.route('/')
def index_page():
    return send_from_directory('.', 'index.html')


@app.route('/leave-review')
def leave_review_page():
    return send_from_directory('.', 'review.html')


@app.route('/admin')
def admin_page():
    return send_from_directory('.', 'admin.html')


@app.route('/assets/<path:filename>')
def serve_assets(filename):
    return send_from_directory('assets', filename)


@app.route('/data/<path:filename>')
def serve_data(filename):
    return send_from_directory('data', filename)


# --- CONTACT FORM API ---
def _send_contact_email(name: str, email: str, service: str, budget: str, message: str) -> tuple[bool, str]:
    api_key = os.environ.get('RESEND_API_KEY', '').strip()
    if not api_key:
        return False, 'Email service is not configured yet.'

    from_email = os.environ.get('CONTACT_FROM_EMAIL', 'Dataloom <onboarding@resend.dev>').strip()
    to_email = os.environ.get('CONTACT_TO_EMAIL', 'amankesarwani0928@gmail.com').strip()

    subject = f'[Dataloom Inquiry] {service} — {name}'
    text_body = (
        f'New freelance inquiry from Dataloom\n\n'
        f'Name: {name}\n'
        f'Email: {email}\n'
        f'Project Type: {service}\n'
        f'Budget Range: {budget or "Not specified"}\n\n'
        f'Message:\n{message}\n'
    )

    try:
        resp = requests.post(
            'https://api.resend.com/emails',
            headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
            json={'from': from_email, 'to': [to_email], 'reply_to': email, 'subject': subject, 'text': text_body},
            timeout=10,
        )
        if 200 <= resp.status_code < 300:
            return True, 'Thank you! Your inquiry has been sent. I will reply within 24 hours.'
        return False, 'Unable to deliver email right now. Please use the direct email or WhatsApp link.'
    except requests.RequestException:
        return False, 'Network error while sending message. Please email amankesarwani0928@gmail.com directly.'


@app.route('/api/contact', methods=['POST'])
def submit_contact():
    if _is_rate_limited('contact', max_requests=10, window_seconds=900):
        return jsonify({'success': False, 'error': 'Too many requests. Please try again later.'}), 429

    data = request.get_json(silent=True) or {}
    if str(data.get('website', '')).strip():
        return jsonify({'success': True, 'message': 'Thank you! Your inquiry has been received.'})

    name = str(data.get('name', '')).strip()
    email = str(data.get('email', '')).strip()
    service = str(data.get('service', '')).strip()
    budget = str(data.get('budget', '')).strip()
    message = str(data.get('message', '')).strip()

    if len(name) < 2:
        return jsonify({'success': False, 'error': 'Please enter your name (at least 2 characters).'}), 400
    if not EMAIL_RE.match(email):
        return jsonify({'success': False, 'error': 'Please enter a valid email address.'}), 400
    if not service:
        return jsonify({'success': False, 'error': 'Please select a project type.'}), 400
    if len(message) < 10:
        return jsonify({'success': False, 'error': 'Please provide a brief project description (at least 10 characters).'}), 400

    sent, info_msg = _send_contact_email(name, email, service, budget, message)
    if not sent:
        return jsonify({'success': False, 'error': info_msg}), 503
    return jsonify({'success': True, 'message': info_msg})


@app.route('/api/book-call', methods=['POST'])
def book_call():
    if _is_rate_limited('book_call', max_requests=8, window_seconds=900):
        return jsonify({'success': False, 'error': 'Too many requests. Please try again later.'}), 429

    data = request.get_json(silent=True) or {}
    if str(data.get('website', '')).strip():
        return jsonify({'success': True, 'message': 'Call request received.'})

    name = str(data.get('name', '')).strip()
    email = str(data.get('email', '')).strip()
    date_str = str(data.get('date', '')).strip()
    time_slot = str(data.get('time', '')).strip()
    topic = str(data.get('topic', '')).strip()

    if len(name) < 2:
        return jsonify({'success': False, 'error': 'Please enter your name.'}), 400
    if not EMAIL_RE.match(email):
        return jsonify({'success': False, 'error': 'Please enter a valid email address.'}), 400
    if not date_str or not time_slot:
        return jsonify({'success': False, 'error': 'Please select a date and time slot.'}), 400

    # Build Google Calendar + Google Meet invite URL (IST -> UTC offset -05:30)
    from datetime import datetime, timedelta
    from urllib.parse import urlencode

    try:
        start_ist = datetime.strptime(f'{date_str} {time_slot}', '%Y-%m-%d %H:%M')
    except ValueError:
        return jsonify({'success': False, 'error': 'Invalid date or time format.'}), 400

    start_utc = start_ist - timedelta(hours=5, minutes=30)
    end_utc = start_utc + timedelta(minutes=30)
    dates_param = f'{start_utc.strftime("%Y%m%dT%H%M%SZ")}/{end_utc.strftime("%Y%m%dT%H%M%SZ")}'

    cal_params = urlencode({
        'action': 'TEMPLATE',
        'text': f'Dataloom Discovery Call — {name}',
        'dates': dates_param,
        'details': f'30-min discovery call with Aman Kesarwani (Dataloom).\nTopic: {topic or "Data / Dashboard / Automation project"}\nClient Email: {email}\n(Click "Add Google Meet video conferencing" when saving)',
        'add': f'amankesarwani0928@gmail.com,{email}',
    })
    gcal_url = f'https://calendar.google.com/calendar/render?{cal_params}'

    # Email notification to Aman via Resend (non-fatal if Resend isn't configured locally yet)
    api_key = os.environ.get('RESEND_API_KEY', '').strip()
    emailed = False
    if api_key:
        from_email = os.environ.get('CONTACT_FROM_EMAIL', 'Dataloom <onboarding@resend.dev>').strip()
        to_email = os.environ.get('CONTACT_TO_EMAIL', 'amankesarwani0928@gmail.com').strip()
        try:
            resp = requests.post(
                'https://api.resend.com/emails',
                headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
                json={
                    'from': from_email,
                    'to': [to_email],
                    'reply_to': email,
                    'subject': f'[Dataloom Call Request] {name} — {date_str} at {time_slot} IST',
                    'text': (
                        f'New Call Booking Request\n\n'
                        f'Name: {name}\n'
                        f'Email: {email}\n'
                        f'Requested Time: {date_str} at {time_slot} IST (30 min)\n'
                        f'Topic: {topic or "Not specified"}\n\n'
                        f'Add to Google Calendar & generate Google Meet link:\n{gcal_url}\n'
                    ),
                },
                timeout=10,
            )
            emailed = 200 <= resp.status_code < 300
        except requests.RequestException:
            emailed = False

    return jsonify({
        'success': True,
        'emailed': emailed,
        'calendarUrl': gcal_url,
        'message': f'Slot requested for {date_str} at {time_slot} IST! Click below to add it to Google Calendar with Google Meet.',
    })


# --- SUPABASE HELPERS ---
def _supabase_config() -> tuple[str, str, str]:
    url = os.environ.get('SUPABASE_URL', '').strip().rstrip('/')
    anon_key = os.environ.get('SUPABASE_ANON_KEY', '').strip()
    service_key = os.environ.get('SUPABASE_SERVICE_KEY', '').strip()
    return url, anon_key, service_key


def _supabase_request(
    method: str,
    table_path: str,
    params=None,
    json_body=None,
    prefer: str = 'return=representation',
    use_service: bool = True,
):
    url, anon_key, service_key = _supabase_config()
    key = service_key if use_service else (anon_key or service_key)
    if not url or not key:
        return None, 'Supabase is not configured.'

    headers = {
        'apikey': key,
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
        'Prefer': prefer,
    }
    try:
        resp = requests.request(
            method,
            f'{url}/rest/v1/{table_path}',
            headers=headers,
            params=params,
            json=json_body,
            timeout=10,
        )
        if 200 <= resp.status_code < 300:
            return (resp.json() if resp.text else []), None
        return None, f'Supabase error ({resp.status_code}): {resp.text}'
    except requests.RequestException:
        return None, 'Failed to reach Supabase.'


def _load_json_fallback(filename: str):
    path = BASE_DIR / 'data' / filename
    if path.exists():
        return json.loads(path.read_text(encoding='utf-8'))
    return []


# --- PUBLIC CMS READ APIS (WITH FALLBACK) ---
@app.route('/api/cms/services', methods=['GET'])
def public_services():
    url, _, service_key = _supabase_config()
    if url and service_key:
        data, err = _supabase_request(
            'GET',
            'services',
            params={'published': 'eq.true', 'order': 'sort_order.asc,id.asc'},
        )
        if not err and data:
            return jsonify({'success': True, 'source': 'supabase', 'items': data})
    return jsonify({'success': True, 'source': 'json', 'items': _load_json_fallback('services.json')})


@app.route('/api/cms/projects', methods=['GET'])
def public_projects():
    url, _, service_key = _supabase_config()
    if url and service_key:
        data, err = _supabase_request(
            'GET',
            'projects',
            params={'published': 'eq.true', 'order': 'sort_order.asc,id.desc'},
        )
        if not err and data:
            normalized = [
                {
                    **p,
                    'id': p.get('slug') or p.get('id'),
                    'db_id': p.get('id'),
                    'powerBiEmbedUrl': p.get('power_bi_embed_url', ''),
                    'videoUrl': p.get('video_url', ''),
                    'liveUrl': p.get('live_url', ''),
                }
                for p in data
            ]
            return jsonify({'success': True, 'source': 'supabase', 'items': normalized})
    return jsonify({'success': True, 'source': 'json', 'items': _load_json_fallback('projects.json')})


@app.route('/api/cms/certificates', methods=['GET'])
def public_certificates():
    url, _, service_key = _supabase_config()
    if url and service_key:
        data, err = _supabase_request(
            'GET',
            'certificates',
            params={'published': 'eq.true', 'order': 'date.desc,sort_order.asc'},
        )
        if not err and data:
            normalized = [
                {
                    **c,
                    'image': c.get('image_url', ''),
                    'credentialUrl': c.get('credential_url', ''),
                }
                for c in data
            ]
            return jsonify({'success': True, 'source': 'supabase', 'items': normalized})
    return jsonify({'success': True, 'source': 'json', 'items': _load_json_fallback('certs.json')})


@app.route('/api/cms/writing', methods=['GET'])
def public_writing():
    url, _, service_key = _supabase_config()
    if url and service_key:
        data, err = _supabase_request(
            'GET',
            'writing_samples',
            params={'published': 'eq.true', 'order': 'sort_order.asc,date.desc'},
        )
        if not err and data:
            return jsonify({'success': True, 'source': 'supabase', 'items': data})
    return jsonify({'success': True, 'source': 'json', 'items': _load_json_fallback('writing.json')})


# --- PUBLIC REVIEWS ---
@app.route('/api/reviews', methods=['GET'])
def get_public_reviews():
    url, _, service_key = _supabase_config()
    if not url or not service_key:
        return jsonify({'success': True, 'configured': False, 'reviews': []})

    data, err = _supabase_request(
        'GET',
        'reviews',
        params={
            'approved': 'eq.true',
            'order': 'sort_order.asc,created_at.desc',
            'select': 'id,name,company,rating,text,project,photo_url,created_at',
        },
    )
    if err:
        return jsonify({'success': False, 'error': err, 'reviews': []}), 502
    return jsonify({'success': True, 'configured': True, 'reviews': data})


@app.route('/api/reviews', methods=['POST'])
def submit_public_review():
    if _is_rate_limited('review_submit', max_requests=5, window_seconds=900):
        return jsonify({'success': False, 'error': 'Too many submissions. Please try again later.'}), 429

    data = request.get_json(silent=True) or {}
    if str(data.get('website', '')).strip():
        return jsonify({'success': True, 'message': 'Thank you for your review!'})

    name = str(data.get('name', '')).strip()
    company = str(data.get('company', '')).strip()
    project = str(data.get('project', '')).strip()
    photo_url = str(data.get('photo_url', '')).strip()
    text = str(data.get('text', '')).strip()

    try:
        rating = int(data.get('rating', 5))
    except (TypeError, ValueError):
        rating = 0

    if len(name) < 2:
        return jsonify({'success': False, 'error': 'Please enter your name.'}), 400
    if rating < 1 or rating > 5:
        return jsonify({'success': False, 'error': 'Rating must be between 1 and 5.'}), 400
    if len(text) < 10:
        return jsonify({'success': False, 'error': 'Please write at least 10 characters in your review.'}), 400

    payload = {
        'name': name,
        'company': company,
        'rating': rating,
        'text': text,
        'project': project,
        'photo_url': photo_url,
        'approved': False,
    }
    created, err = _supabase_request('POST', 'reviews', json_body=payload)
    if err:
        return jsonify({'success': False, 'error': err}), 503
    return jsonify({'success': True, 'message': 'Thank you! Your review has been submitted for approval.', 'review': created})


# --- SUPABASE AUTH FOR /admin ---
def _allowed_admin_email() -> str:
    return os.environ.get('ADMIN_EMAIL', 'amankesarwani0928@gmail.com').strip().lower()


def _is_admin() -> bool:
    email = str(session.get('admin_email', '')).strip().lower()
    return bool(email and email == _allowed_admin_email())


@app.route('/api/admin/me', methods=['GET'])
def admin_me():
    return jsonify({'authenticated': _is_admin(), 'email': session.get('admin_email') if _is_admin() else None})


@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    if _is_rate_limited('admin_login', max_requests=5, window_seconds=900):
        return jsonify({'success': False, 'error': 'Too many login attempts. Try again in 15 minutes.'}), 429

    url, anon_key, _ = _supabase_config()
    if not url or not anon_key:
        return jsonify({'success': False, 'error': 'SUPABASE_URL and SUPABASE_ANON_KEY must be configured.'}), 503

    data = request.get_json(silent=True) or {}
    email = str(data.get('email', '')).strip().lower()
    password = str(data.get('password', ''))

    if not email or not password:
        return jsonify({'success': False, 'error': 'Email and password are required.'}), 400

    if email != _allowed_admin_email():
        return jsonify({'success': False, 'error': 'Unauthorized account.'}), 403

    try:
        resp = requests.post(
            f'{url}/auth/v1/token?grant_type=password',
            headers={'apikey': anon_key, 'Content-Type': 'application/json'},
            json={'email': email, 'password': password},
            timeout=10,
        )
    except requests.RequestException:
        return jsonify({'success': False, 'error': 'Unable to reach Supabase Auth.'}), 502

    if resp.status_code != 200:
        return jsonify({'success': False, 'error': 'Invalid email or password.'}), 401

    auth_data = resp.json()
    user_email = str((auth_data.get('user') or {}).get('email', '')).strip().lower()
    if user_email != _allowed_admin_email():
        return jsonify({'success': False, 'error': 'Unauthorized account.'}), 403

    session['admin_email'] = user_email
    session['admin_access_token'] = auth_data.get('access_token', '')
    return jsonify({'success': True, 'email': user_email})


@app.route('/api/admin/logout', methods=['POST'])
def admin_logout():
    session.clear()
    return jsonify({'success': True})


# --- ADMIN GENERIC CRUD & REORDER ---
@app.route('/api/admin/items/<resource>', methods=['GET'])
def admin_list_items(resource):
    if not _is_admin():
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401
    table = CMS_TABLES.get(resource)
    if not table:
        return jsonify({'success': False, 'error': 'Unknown resource'}), 404

    data, err = _supabase_request('GET', table, params={'order': 'sort_order.asc,id.desc'})
    if err:
        return jsonify({'success': False, 'error': err}), 502
    return jsonify({'success': True, 'items': data})


@app.route('/api/admin/items/<resource>', methods=['POST'])
def admin_create_item(resource):
    if not _is_admin():
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401
    table = CMS_TABLES.get(resource)
    if not table:
        return jsonify({'success': False, 'error': 'Unknown resource'}), 404

    payload = request.get_json(silent=True) or {}
    payload.pop('id', None)
    payload.pop('created_at', None)
    payload.pop('updated_at', None)

    created, err = _supabase_request('POST', table, json_body=payload)
    if err:
        return jsonify({'success': False, 'error': err}), 400
    return jsonify({'success': True, 'item': created[0] if isinstance(created, list) and created else created})


@app.route('/api/admin/items/<resource>/<int:item_id>', methods=['PUT'])
def admin_update_item(resource, item_id):
    if not _is_admin():
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401
    table = CMS_TABLES.get(resource)
    if not table:
        return jsonify({'success': False, 'error': 'Unknown resource'}), 404

    payload = request.get_json(silent=True) or {}
    payload.pop('id', None)
    payload.pop('created_at', None)
    payload.pop('updated_at', None)

    updated, err = _supabase_request('PATCH', table, params={'id': f'eq.{item_id}'}, json_body=payload)
    if err:
        return jsonify({'success': False, 'error': err}), 400
    return jsonify({'success': True, 'item': updated[0] if isinstance(updated, list) and updated else updated})


@app.route('/api/admin/items/<resource>/<int:item_id>', methods=['DELETE'])
def admin_delete_item(resource, item_id):
    if not _is_admin():
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401
    table = CMS_TABLES.get(resource)
    if not table:
        return jsonify({'success': False, 'error': 'Unknown resource'}), 404

    _, err = _supabase_request('DELETE', table, params={'id': f'eq.{item_id}'})
    if err:
        return jsonify({'success': False, 'error': err}), 502
    return jsonify({'success': True})


@app.route('/api/admin/items/<resource>/reorder', methods=['POST'])
def admin_reorder_items(resource):
    if not _is_admin():
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401
    table = CMS_TABLES.get(resource)
    if not table:
        return jsonify({'success': False, 'error': 'Unknown resource'}), 404

    items = request.get_json(silent=True) or []
    for entry in items:
        item_id = entry.get('id')
        sort_order = int(entry.get('sort_order', 0))
        if item_id is not None:
            _supabase_request('PATCH', table, params={'id': f'eq.{item_id}'}, json_body={'sort_order': sort_order})
    return jsonify({'success': True})


# --- ADMIN FILE & IMAGE UPLOAD TO SUPABASE STORAGE ---
def _format_bytes(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f'{size_bytes} B'
    if size_bytes < 1024 * 1024:
        return f'{size_bytes / 1024:.1f} KB'
    return f'{size_bytes / (1024 * 1024):.1f} MB'


def _optimize_image(raw_bytes: bytes, max_width: int = 1400) -> bytes:
    if Image is None:
        return raw_bytes
    img = Image.open(io.BytesIO(raw_bytes))
    if img.mode in ('RGBA', 'P'):
        img = img.convert('RGBA')
    else:
        img = img.convert('RGB')
    if img.width > max_width:
        ratio = max_width / img.width
        img = img.resize((max_width, int(img.height * ratio)), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    img.save(out, format='WEBP', quality=82, method=6)
    return out.getvalue()


@app.route('/api/admin/upload', methods=['POST'])
def admin_upload():
    if not _is_admin():
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401

    url, _, service_key = _supabase_config()
    if not url or not service_key:
        return jsonify({'success': False, 'error': 'Supabase Storage is not configured.'}), 503

    uploaded = request.files.get('file')
    kind = request.form.get('kind', 'image')
    folder = secure_filename(request.form.get('folder', 'uploads')) or 'uploads'

    if not uploaded or not uploaded.filename:
        return jsonify({'success': False, 'error': 'No file provided.'}), 400

    filename = secure_filename(uploaded.filename)
    ext = Path(filename).suffix.lower()
    raw_bytes = uploaded.read()

    if kind == 'image':
        if ext not in ALLOWED_IMAGE_EXTS:
            return jsonify({'success': False, 'error': 'Allowed image types: PNG, JPG, WEBP, SVG.'}), 400
        bucket = 'portfolio-media'
        if ext != '.svg' and Image is not None:
            full_bytes = _optimize_image(raw_bytes, max_width=1400)
            thumb_bytes = _optimize_image(raw_bytes, max_width=600)
            stem = Path(filename).stem
            unique = uuid4().hex[:8]
            full_path = f'{folder}/{stem}-{unique}.webp'
            thumb_path = f'{folder}/{stem}-{unique}-thumb.webp'
            content_type = 'image/webp'
        else:
            full_bytes = raw_bytes
            thumb_bytes = None
            full_path = f'{folder}/{uuid4().hex[:8]}-{filename}'
            thumb_path = None
            content_type = 'image/svg+xml' if ext == '.svg' else uploaded.mimetype or 'application/octet-stream'
    else:
        if ext not in ALLOWED_FILE_EXTS:
            return jsonify({'success': False, 'error': 'Allowed project file types: XLSX, CSV, PBIX, PDF, SQL.'}), 400
        bucket = 'project-files'
        full_bytes = raw_bytes
        thumb_bytes = None
        full_path = f'{folder}/{uuid4().hex[:8]}-{filename}'
        thumb_path = None
        content_type = uploaded.mimetype or 'application/octet-stream'

    headers = {
        'apikey': service_key,
        'Authorization': f'Bearer {service_key}',
        'Content-Type': content_type,
        'x-upsert': 'true',
    }

    resp = requests.post(
        f'{url}/storage/v1/object/{bucket}/{full_path}',
        headers=headers,
        data=full_bytes,
        timeout=30,
    )
    if not (200 <= resp.status_code < 300):
        return jsonify({'success': False, 'error': f'Storage upload failed ({resp.status_code})'}), 502

    public_url = f'{url}/storage/v1/object/public/{bucket}/{full_path}'
    thumb_url = public_url

    if thumb_bytes and thumb_path:
        t_resp = requests.post(
            f'{url}/storage/v1/object/{bucket}/{thumb_path}',
            headers=headers,
            data=thumb_bytes,
            timeout=30,
        )
        if 200 <= t_resp.status_code < 300:
            thumb_url = f'{url}/storage/v1/object/public/{bucket}/{thumb_path}'

    return jsonify({
        'success': True,
        'url': public_url,
        'thumbnail_url': thumb_url,
        'size': _format_bytes(len(full_bytes)),
        'type': ext.lstrip('.').upper(),
        'filename': filename,
    })


# --- SEO (ROBOTS & SITEMAP) ---
@app.route('/robots.txt', methods=['GET'])
def robots_txt():
    body = (
        'User-agent: *\n'
        'Allow: /\n'
        'Disallow: /admin\n'
        'Disallow: /api/\n\n'
        f'Sitemap: {CANONICAL_BASE}/sitemap.xml\n'
    )
    return Response(body, mimetype='text/plain')


@app.route('/sitemap.xml', methods=['GET'])
def sitemap_xml():
    urls = [
        f'<url><loc>{CANONICAL_BASE}/</loc><priority>1.0</priority></url>',
        f'<url><loc>{CANONICAL_BASE}/leave-review</loc><priority>0.5</priority></url>',
    ]
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + '\n'.join(urls)
        + '\n</urlset>\n'
    )
    return Response(xml, mimetype='application/xml')


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5050))
    app.run(host='0.0.0.0', port=port, debug=os.environ.get('FLASK_ENV') == 'development')
