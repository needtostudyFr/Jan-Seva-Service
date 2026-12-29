import os
import re
import json
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from werkzeug.exceptions import HTTPException

from database import (
    init_db,
    get_db_connection,
    generate_complaint_id,
    DEPARTMENT_OFFICES,
    CATEGORY_TO_DEPT,
    CITIES,
    UNIFORM_DEPT_PASSCODE,
    infer_area_and_office,
)
from classifier import classifier_engine, CATEGORIES
from duplicate import compute_phash_from_base64, check_duplicate_image

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'templates'),
    static_folder=os.path.join(BASE_DIR, 'static'),
)
app.config['SECRET_KEY'] = 'janseva-secret-key-2026'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# Initialize SQLite Database
init_db()


@app.route('/favicon.ico')
def favicon():
    return '', 204


@app.errorhandler(413)
def handle_payload_too_large(e):
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Uploaded photo is too large. Please choose an image under 16 MB.'}), 413
    return 'Payload Too Large', 413


@app.errorhandler(Exception)
def handle_unexpected_error(e):
    if isinstance(e, HTTPException):
        if request.path.startswith('/api/'):
            return jsonify({'error': e.description}), e.code
        return e
    if request.path.startswith('/api/'):
        return jsonify({'error': f'Server error: {str(e)}'}), 500
    raise e

JAN_SEVA_SERVICES = [
    {
        "id": "aadhaar",
        "name": "Aadhaar Card",
        "portal": "UIDAI - myAadhaar",
        "description": "Update demographics, download e-Aadhaar, lock/unlock biometrics, order PVC card",
        "url": "https://myaadhaar.uidai.gov.in",
        "color": "#E65100",
        "icon_type": "fingerprint"
    },
    {
        "id": "pan",
        "name": "PAN Card",
        "portal": "Protean (NSDL)",
        "description": "Apply for new PAN, corrections, reprint, link Aadhaar with PAN, know your PAN",
        "url": "https://www.onlineservices.nsdl.com/paam/endUserRegisterContact.html",
        "color": "#0A2540",
        "icon_type": "credit-card"
    },
    {
        "id": "voter",
        "name": "Voter ID (EPIC)",
        "portal": "Election Commission of India",
        "description": "Register as voter, download e-EPIC, search name in electoral roll, corrections",
        "url": "https://voters.eci.gov.in",
        "color": "#0D47A1",
        "icon_type": "vote"
    },
    {
        "id": "passport",
        "name": "Passport",
        "portal": "Passport Seva - MEA",
        "description": "Apply for fresh passport, renewal, tatkal, appointment booking, track status",
        "url": "https://www.passportindia.gov.in",
        "color": "#003865",
        "icon_type": "book"
    },
    {
        "id": "birth",
        "name": "Birth Certificate",
        "portal": "CRS - Registrar General",
        "description": "Register birth, download digitally signed birth certificate, verify certificate",
        "url": "https://crsorgi.gov.in",
        "color": "#1D0A69",
        "icon_type": "baby"
    },
    {
        "id": "death",
        "name": "Death Certificate",
        "portal": "CRS - Registrar General",
        "description": "Register death, obtain death certificate, verify certificate authenticity",
        "url": "https://crsorgi.gov.in",
        "color": "#4A5568",
        "icon_type": "file-text"
    },
    {
        "id": "marriage",
        "name": "Marriage Certificate",
        "portal": "ServicePlus / State e-District",
        "description": "Apply for marriage registration, schedule registrar visit, download certificate",
        "url": "https://serviceonline.gov.in",
        "color": "#B83280",
        "icon_type": "heart"
    },
    {
        "id": "domicile",
        "name": "Domicile Certificate",
        "portal": "ServicePlus / State e-District",
        "description": "Apply for domicile/residence certificate, upload documents, track application",
        "url": "https://serviceonline.gov.in",
        "color": "#2F855A",
        "icon_type": "home"
    },
    {
        "id": "income",
        "name": "Income Certificate",
        "portal": "ServicePlus / State e-District",
        "description": "Apply for income certificate for scholarships, subsidies, and fee concessions",
        "url": "https://serviceonline.gov.in",
        "color": "#00875A",
        "icon_type": "rupee"
    },
    {
        "id": "npr",
        "name": "National Population Register",
        "portal": "Census of India - MHA",
        "description": "Access NPR information, guidelines, demographic data, and census schedules",
        "url": "https://censusindia.gov.in",
        "color": "#002147",
        "icon_type": "users"
    },
    {
        "id": "digilocker",
        "name": "DigiLocker Academic Certificates",
        "portal": "DigiLocker - MeitY",
        "description": "Access academic certificates, marksheets, degrees, ABC ID, verify credentials",
        "url": "https://www.digilocker.gov.in",
        "color": "#0B57D0",
        "icon_type": "lock"
    }
]


def row_to_dict(row):
    d = dict(row)
    if 'status_history' in d and isinstance(d['status_history'], str):
        try:
            d['status_history'] = json.loads(d['status_history'])
        except Exception:
            d['status_history'] = []
    return d


@app.context_processor
def inject_user():
    role = session.get('role')
    return {
        'current_user': {
            'role': role,
            'name': session.get('name', ''),
            'mobile': session.get('mobile', ''),
            'office_id': session.get('office_id', ''),
            'office_name': session.get('office_name', ''),
            'department': session.get('department', ''),
            'city': session.get('city', ''),
            'area': session.get('area', ''),
            'office_address': session.get('office_address', ''),
            'office_contact': session.get('office_contact', ''),
            'office_email': session.get('office_email', ''),
        } if role else None
    }


def login_required(allowed_roles=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            role = session.get('role')
            if not role:
                tab = allowed_roles[0] if allowed_roles and len(allowed_roles) == 1 else 'citizen'
                return redirect(url_for('login_page', tab=tab))
            if allowed_roles and role not in allowed_roles:
                if role == 'admin':
                    return redirect(url_for('admin_page'))
                if role == 'department':
                    return redirect(url_for('department_page'))
                return redirect(url_for('login_page', tab=allowed_roles[0]))
            return f(*args, **kwargs)
        return wrapper
    return decorator


# --- Auth Routes ---

@app.route('/login')
def login_page():
    active_tab = request.args.get('tab', 'citizen')
    if active_tab not in ('citizen', 'department', 'admin'):
        active_tab = 'citizen'
    departments = list(dict.fromkeys(o['department'] for o in DEPARTMENT_OFFICES))
    return render_template(
        'login.html',
        offices=DEPARTMENT_OFFICES,
        cities=CITIES,
        departments=departments,
        active_tab=active_tab,
    )


@app.route('/locations')
def locations_page():
    departments = list(dict.fromkeys(o['department'] for o in DEPARTMENT_OFFICES))
    return render_template(
        'locations.html',
        offices=DEPARTMENT_OFFICES,
        cities=CITIES,
        departments=departments,
    )


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))


@app.route('/api/auth/citizen', methods=['POST'])
def api_auth_citizen():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    mobile = re.sub(r'\D', '', (data.get('mobile') or '').strip())

    if len(name) < 2:
        return jsonify({'error': 'Please enter your full name (at least 2 characters).'}), 400
    if not re.match(r'^\d{10}$', mobile):
        return jsonify({'error': 'Please enter a valid 10-digit mobile number.'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, mobile FROM users WHERE mobile = ?', (mobile,))
    existing = cursor.fetchone()
    if existing:
        cursor.execute('UPDATE users SET name = ? WHERE mobile = ?', (name, mobile))
    else:
        cursor.execute(
            'INSERT INTO users (name, mobile, created_at) VALUES (?, ?, ?)',
            (name, mobile, datetime.now().isoformat())
        )
    conn.commit()
    conn.close()

    session.clear()
    session['role'] = 'citizen'
    session['name'] = name
    session['mobile'] = mobile

    return jsonify({'success': True, 'redirect': url_for('home')})


@app.route('/api/auth/department', methods=['POST'])
def api_auth_department():
    data = request.get_json(silent=True) or {}
    office_id = (data.get('office_id') or '').strip().lower()
    department = (data.get('department') or '').strip()
    area = (data.get('area') or '').strip()
    city = (data.get('city') or '').strip()
    password = (data.get('password') or '').strip()

    if not password:
        return jsonify({'error': 'Department passcode is required.'}), 400

    if password != UNIFORM_DEPT_PASSCODE:
        return jsonify({'error': 'Invalid Department passcode.'}), 403

    conn = get_db_connection()
    cursor = conn.cursor()
    office = None

    if office_id:
        cursor.execute('SELECT * FROM department_offices WHERE LOWER(office_id) = ?', (office_id,))
        office = cursor.fetchone()
    elif department and area:
        cursor.execute(
            'SELECT * FROM department_offices WHERE department = ? AND area = ?',
            (department, area)
        )
        office = cursor.fetchone()
    elif department and city:
        cursor.execute(
            'SELECT * FROM department_offices WHERE department = ? AND city = ?',
            (department, city)
        )
        office = cursor.fetchone()
    elif department:
        cursor.execute('SELECT * FROM department_offices WHERE department = ?', (department,))
        office = cursor.fetchone()

    conn.close()

    if not office:
        return jsonify({'error': 'Please select a valid Department and Area Office.'}), 400

    session.clear()
    session['role'] = 'department'
    session['name'] = office['office_name']
    session['office_id'] = office['office_id']
    session['office_name'] = office['office_name']
    session['department'] = office['department']
    session['city'] = office['city']
    session['area'] = office['area']
    session['office_address'] = office['address']
    session['office_contact'] = office['contact']
    session['office_email'] = office['email']

    return jsonify({'success': True, 'redirect': url_for('department_page')})


@app.route('/api/auth/admin', methods=['POST'])
def api_auth_admin():
    data = request.get_json() or {}
    pin = (data.get('pin') or '').strip()

    if pin != 'admin123':
        return jsonify({'error': 'Invalid Administrator PIN.'}), 403

    session.clear()
    session['role'] = 'admin'
    session['name'] = 'System Administrator'

    return jsonify({'success': True, 'redirect': url_for('admin_page')})


# --- Page Routes ---

@app.route('/')
@login_required()
def home():
    if session.get('role') == 'department':
        return redirect(url_for('department_page'))
    if session.get('role') == 'admin':
        return redirect(url_for('admin_page'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) as total FROM complaints')
    total = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as resolved FROM complaints WHERE status = 'Resolved'")
    resolved = cursor.fetchone()['resolved']
    cursor.execute("SELECT COUNT(*) as pending FROM complaints WHERE status NOT IN ('Resolved', 'Closed')")
    pending = cursor.fetchone()['pending']
    conn.close()

    stats = {'total': total, 'resolved': resolved, 'pending': pending}
    return render_template('index.html', stats=stats)


@app.route('/complaint')
@login_required(['citizen', 'admin'])
def complaint_page():
    return render_template('complaint.html', cities=CITIES)


@app.route('/track')
@login_required()
def track_page():
    complaint_id = request.args.get('id', '')
    complaint = None
    if complaint_id:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM complaints WHERE UPPER(id) = UPPER(?)', (complaint_id.strip(),))
        row = cursor.fetchone()
        if row:
            complaint = row_to_dict(row)
        conn.close()
    return render_template('track.html', complaint=complaint, query_id=complaint_id)


@app.route('/janseva')
@login_required()
def janseva_page():
    return render_template('janseva.html', services=JAN_SEVA_SERVICES)


@app.route('/dashboard')
@login_required()
def dashboard_page():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM complaints ORDER BY submitted_at DESC')
    rows = cursor.fetchall()
    complaints = [row_to_dict(r) for r in rows]

    cursor.execute('SELECT COUNT(*) as total FROM complaints')
    total = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as pending FROM complaints WHERE status NOT IN ('Resolved', 'Closed')")
    pending = cursor.fetchone()['pending']
    cursor.execute("SELECT COUNT(*) as resolved FROM complaints WHERE status = 'Resolved'")
    resolved = cursor.fetchone()['resolved']
    conn.close()

    stats = {'total': total, 'pending': pending, 'resolved': resolved}
    return render_template('dashboard.html', complaints=complaints, stats=stats)


@app.route('/department')
@login_required(['department'])
def department_page():
    office_id = session.get('office_id', '')
    department = session.get('department', '')
    scope = request.args.get('scope', 'office')

    conn = get_db_connection()
    cursor = conn.cursor()
    if scope == 'dept':
        cursor.execute(
            'SELECT * FROM complaints WHERE assigned_dept = ? ORDER BY submitted_at DESC',
            (department,)
        )
    else:
        cursor.execute(
            'SELECT * FROM complaints WHERE assigned_office_id = ? ORDER BY submitted_at DESC',
            (office_id,)
        )
    complaints = [row_to_dict(r) for r in cursor.fetchall()]

    total = len(complaints)
    resolved = sum(1 for c in complaints if c['status'] in ('Resolved', 'Closed'))
    pending = total - resolved
    in_progress = sum(1 for c in complaints if c['status'] in ('Assigned', 'Under Review', 'In Progress'))
    conn.close()

    stats = {
        'total': total,
        'resolved': resolved,
        'pending': pending,
        'in_progress': in_progress,
    }
    return render_template('department.html', complaints=complaints, stats=stats, scope=scope)


@app.route('/admin')
@login_required(['admin'])
def admin_page():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM complaints ORDER BY submitted_at DESC')
    complaints = [row_to_dict(r) for r in cursor.fetchall()]

    cursor.execute('SELECT COUNT(*) as total FROM complaints')
    total = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as pending FROM complaints WHERE status NOT IN ('Resolved', 'Closed')")
    pending = cursor.fetchone()['pending']
    cursor.execute("SELECT COUNT(*) as resolved FROM complaints WHERE status = 'Resolved'")
    resolved = cursor.fetchone()['resolved']

    cursor.execute('SELECT category, COUNT(*) as cnt FROM complaints GROUP BY category')
    cat_rows = cursor.fetchall()
    by_category = {r['category']: r['cnt'] for r in cat_rows}
    conn.close()

    stats = {
        'total': total,
        'pending': pending,
        'resolved': resolved,
        'categories_count': len(by_category),
        'by_category': by_category
    }
    return render_template(
        'admin.html',
        complaints=complaints,
        stats=stats,
        categories=CATEGORIES + ['Other'],
        offices=DEPARTMENT_OFFICES,
    )


# --- REST APIs ---

@app.route('/api/classify', methods=['POST'])
def api_classify():
    data = request.get_json(silent=True) or {}
    text = (data.get('description') or '').strip()
    photo_base64 = data.get('photo') or ''
    res = classifier_engine.classify(text=text, photo_base64=photo_base64)
    return jsonify(res)


@app.route('/api/check-duplicate', methods=['POST'])
def api_check_duplicate():
    data = request.get_json(silent=True) or {}
    photo_base64 = data.get('photo') or ''

    if not photo_base64:
        return jsonify({'is_duplicate': False})

    new_hash = compute_phash_from_base64(photo_base64)
    if not new_hash:
        return jsonify({'is_duplicate': False})

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, photo_hash FROM complaints WHERE photo IS NOT NULL AND photo != "" AND photo_hash IS NOT NULL AND photo_hash != ""')
    records = cursor.fetchall()
    conn.close()

    is_dup, existing_id, dist = check_duplicate_image(new_hash, records)
    return jsonify({
        'is_duplicate': is_dup,
        'existing_id': existing_id,
        'hash': new_hash,
        'distance': dist
    })


@app.route('/api/complaint/submit', methods=['POST'])
def api_submit_complaint():
    data = request.get_json(silent=True) or {}
    description = (data.get('description') or '').strip()
    photo_base64 = data.get('photo') or ''

    def _safe_float(val, default):
        try:
            return float(val) if val is not None and val != '' else default
        except (TypeError, ValueError):
            return default

    lat = _safe_float(data.get('lat'), 21.1938)
    lng = _safe_float(data.get('lng'), 81.3509)
    city_area = (data.get('city_area') or '').strip()
    raw_address = (data.get('address') or '').strip()
    if city_area and city_area.lower() not in raw_address.lower():
        address = f"{raw_address} ({city_area})" if raw_address else city_area
    else:
        address = raw_address or 'Durg - Bhilai, Chhattisgarh'

    if not photo_base64 and len(description) < 4:
        return jsonify({'error': 'Please upload a photo or enter at least 4 characters in the description.'}), 400

    # Trained Dual-Model Classification (higher confidence wins)
    classification = classifier_engine.classify(text=description, photo_base64=photo_base64)
    category = classification['category']
    confidence = classification['confidence']
    assigned_dept = classification['dept']
    category_source = classification.get('source', 'nlp_model')

    text_pred = classification.get('text_prediction') or {}
    img_pred = classification.get('image_prediction') or {}

    if not description:
        description = f"Image-detected civic issue categorized under {category}"

    assigned_office_id, assigned_area = infer_area_and_office(assigned_dept, f"{city_area} {address}")
    photo_hash = compute_phash_from_base64(photo_base64) if photo_base64 else ""

    conn = get_db_connection()
    try:
        cursor = conn.cursor()

        if photo_hash:
            cursor.execute('SELECT id, photo_hash FROM complaints WHERE photo IS NOT NULL AND photo != "" AND photo_hash IS NOT NULL AND photo_hash != ""')
            records = cursor.fetchall()
            is_dup, existing_id, _ = check_duplicate_image(photo_hash, records)
            if is_dup:
                return jsonify({
                    'is_duplicate': True,
                    'existing_id': existing_id,
                    'message': 'A similar complaint has already been registered.'
                }), 409

        cid = generate_complaint_id(cursor)
        submitted_at = datetime.now().isoformat()
        citizen_name = session.get('name') or data.get('citizen_name') or 'Citizen'
        citizen_mobile = session.get('mobile') or data.get('citizen_mobile') or ''

        history = [
            {
                "status": "Submitted",
                "timestamp": submitted_at,
                "note": f"Registered by {citizen_name} & routed to {assigned_dept} ({assigned_area})"
            }
        ]

        cursor.execute('''
            INSERT INTO complaints (
                id, photo, photo_hash, description, category, category_source, confidence,
                lat, lng, address, status, assigned_dept, assigned_office_id, assigned_area,
                citizen_name, citizen_mobile, image_pred, image_conf, text_pred, text_conf,
                submitted_at, status_history
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            cid,
            photo_base64,
            photo_hash,
            description,
            category,
            category_source,
            confidence,
            lat,
            lng,
            address,
            "Submitted",
            assigned_dept,
            assigned_office_id,
            assigned_area,
            citizen_name,
            citizen_mobile,
            img_pred.get('category', ''),
            float(img_pred.get('confidence', 0.0) or 0.0),
            text_pred.get('category', ''),
            float(text_pred.get('confidence', 0.0) or 0.0),
            submitted_at,
            json.dumps(history)
        ))

        conn.commit()
        cursor.execute('SELECT * FROM complaints WHERE id = ?', (cid,))
        new_complaint = row_to_dict(cursor.fetchone())
    finally:
        conn.close()

    return jsonify({
        'success': True,
        'complaint': new_complaint,
        'classification': classification
    })


@app.route('/api/department/update-status', methods=['POST'])
def api_department_update_status():
    if session.get('role') != 'department':
        return jsonify({'error': 'Unauthorized: Department office login required'}), 403

    data = request.get_json() or {}
    cid = data.get('id')
    new_status = data.get('status')
    note = (data.get('note') or '').strip()

    if not cid or not new_status:
        return jsonify({'error': 'Complaint ID and action stage are required'}), 400

    office_id = session.get('office_id', '')
    office_name = session.get('office_name', office_id)
    department = session.get('department', '')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT status_history, assigned_dept FROM complaints WHERE id = ?', (cid,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return jsonify({'error': 'Complaint not found'}), 404

    if row['assigned_dept'] != department:
        conn.close()
        return jsonify({'error': 'This complaint belongs to a different department'}), 403

    history = json.loads(row['status_history']) if row['status_history'] else []
    history.append({
        'status': new_status,
        'timestamp': datetime.now().isoformat(),
        'note': note or f"Action stage updated to {new_status} by {office_name} ({office_id})"
    })

    cursor.execute('''
        UPDATE complaints
        SET status = ?, action_note = ?, status_history = ?
        WHERE id = ?
    ''', (new_status, note, json.dumps(history), cid))

    conn.commit()
    conn.close()

    return jsonify({'success': True, 'id': cid, 'new_status': new_status})


@app.route('/api/admin/update-complaint', methods=['POST'])
def api_admin_update_complaint():
    data = request.get_json() or {}
    if session.get('role') != 'admin' and data.get('pin') != 'admin123':
        return jsonify({'error': 'Unauthorized: Administrator access required'}), 403

    cid = data.get('id')
    new_category = data.get('category')
    new_office_id = data.get('office_id')
    new_status = data.get('status')
    note = (data.get('note') or '').strip()

    if not cid:
        return jsonify({'error': 'Complaint ID is required'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM complaints WHERE id = ?', (cid,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return jsonify({'error': 'Complaint not found'}), 404

    category = new_category or row['category']
    status = new_status or row['status']
    assigned_dept = row['assigned_dept']
    assigned_office_id = row['assigned_office_id']
    assigned_area = row['assigned_area']

    if new_office_id:
        cursor.execute('SELECT * FROM department_offices WHERE office_id = ?', (new_office_id,))
        office = cursor.fetchone()
        if office:
            assigned_office_id = office['office_id']
            assigned_dept = office['department']
            assigned_area = office['area']
    elif new_category and new_category != row['category']:
        assigned_dept = CATEGORY_TO_DEPT.get(new_category, assigned_dept)
        assigned_office_id, assigned_area = infer_area_and_office(assigned_dept, row['address'])

    history = json.loads(row['status_history']) if row['status_history'] else []
    changes = []
    if category != row['category']:
        changes.append(f"Category changed to {category}")
    if assigned_office_id != row['assigned_office_id']:
        changes.append(f"Assigned to {assigned_dept} ({assigned_area} - {assigned_office_id})")
    if status != row['status']:
        changes.append(f"Stage updated to {status}")

    if changes or note:
        history.append({
            'status': status,
            'timestamp': datetime.now().isoformat(),
            'note': note or ("; ".join(changes) + " by Administrator")
        })

    cursor.execute('''
        UPDATE complaints
        SET category = ?, assigned_dept = ?, assigned_office_id = ?, assigned_area = ?,
            status = ?, action_note = ?, status_history = ?
        WHERE id = ?
    ''', (
        category,
        assigned_dept,
        assigned_office_id,
        assigned_area,
        status,
        note or row['action_note'],
        json.dumps(history),
        cid,
    ))

    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'id': cid,
        'category': category,
        'assigned_dept': assigned_dept,
        'assigned_office_id': assigned_office_id,
        'assigned_area': assigned_area,
        'status': status
    })


@app.route('/api/admin/update-status', methods=['POST'])
def api_update_status():
    return api_admin_update_complaint()


@app.route('/api/stats')
def api_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) as total FROM complaints')
    total = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as pending FROM complaints WHERE status NOT IN ('Resolved', 'Closed')")
    pending = cursor.fetchone()['pending']
    cursor.execute("SELECT COUNT(*) as resolved FROM complaints WHERE status = 'Resolved'")
    resolved = cursor.fetchone()['resolved']
    conn.close()

    return jsonify({'total': total, 'pending': pending, 'resolved': resolved})


if __name__ == '__main__':
    print("Starting Jan Seva Python Flask Server on http://127.0.0.1:5000 ...")
    app.run(host='127.0.0.1', port=5000, debug=True, use_reloader=False)
