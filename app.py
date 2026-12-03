import csv, io, json, secrets, sqlite3, os, hmac
from pathlib import Path
from functools import wraps
from datetime import datetime, timezone
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import check_password_hash, generate_password_hash

BASE = Path(__file__).resolve().parent
INSTANCE = BASE / 'instance'
INSTANCE.mkdir(exist_ok=True)
DB_PATH = INSTANCE / 'rhema.db'
ADMIN_PATH = INSTANCE / 'admin.json'
SECRET_PATH = INSTANCE / 'secret_key.txt'
WHATSAPP_NUMBER = '233539909544'
app = Flask(__name__)
# In production, set FLASK_SECRET_KEY in the hosting dashboard. Local runs use a generated key file.
if os.environ.get('FLASK_SECRET_KEY'):
    app.secret_key = os.environ['FLASK_SECRET_KEY']
else:
    if not SECRET_PATH.exists():
        SECRET_PATH.write_text(secrets.token_hex(32), encoding='utf-8')
    app.secret_key = SECRET_PATH.read_text(encoding='utf-8').strip()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                  SESSION_COOKIE_SECURE=bool(os.environ.get('RENDER')))

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT NOT NULL,
            email TEXT, reason TEXT NOT NULL, submitted_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending')''')
        conn.execute('''CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY AUTOINCREMENT, application_id INTEGER UNIQUE NOT NULL, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT NOT NULL, FOREIGN KEY(application_id) REFERENCES applications(id))''')
        conn.execute('''CREATE TABLE IF NOT EXISTS resources (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, category TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS announcements (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL)''')

def csrf_token():
    if 'csrf' not in session:
        session['csrf'] = secrets.token_urlsafe(24)
    return session['csrf']
app.jinja_env.globals['csrf_token'] = csrf_token

def wa_number(value):
    digits = ''.join(ch for ch in (value or '') if ch.isdigit())
    if digits.startswith('0') and len(digits) == 10:
        digits = '233' + digits[1:]
    return digits
app.jinja_env.filters['wa_number'] = wa_number

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return fn(*args, **kwargs)
    return wrapper

@app.before_request
def protect_post():
    if request.method == 'POST':
        sent = request.form.get('_csrf', '')
        if not sent or sent != session.get('csrf'):
            abort(400, 'The form expired. Please refresh the page and try again.')

@app.route('/')
def home():
    return render_template('index.html', year=datetime.now().year)

@app.route('/apply', methods=['GET', 'POST'])
def apply():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        reason = request.form.get('reason', '').strip()
        if not name or not phone or not reason or not request.form.get('consent'):
            flash('Please complete the required fields and consent checkbox.', 'error')
            return render_template('apply.html')
        if len(name) > 100 or len(phone) > 30 or len(email) > 150 or len(reason) > 1500:
            flash('One or more fields are too long. Please review your details.', 'error')
            return render_template('apply.html')
        with db() as conn:
            conn.execute('INSERT INTO applications (name, phone, email, reason, submitted_at) VALUES (?, ?, ?, ?, ?)',
                         (name, phone, email, reason, datetime.now(timezone.utc).isoformat()))
        return redirect(url_for('confirmation'))
    return render_template('apply.html')

@app.route('/confirmation')
def confirmation():
    return render_template('confirmation.html', whatsapp=WHATSAPP_NUMBER)

@app.route('/admin')
@admin_required
def dashboard():
    status = request.args.get('status', 'All')
    allowed = ['Pending', 'Contacted', 'Approved', 'Not proceeding']
    with db() as conn:
        if status in allowed:
            rows = conn.execute('SELECT * FROM applications WHERE status = ? ORDER BY id DESC', (status,)).fetchall()
        else:
            status = 'All'
            rows = conn.execute('SELECT * FROM applications ORDER BY id DESC').fetchall()
        counts = {r['status']: r['n'] for r in conn.execute('SELECT status, COUNT(*) n FROM applications GROUP BY status')}
        total = conn.execute('SELECT COUNT(*) FROM applications').fetchone()[0]
    return render_template('admin.html', applications=rows, selected=status, counts=counts, total=total)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    env_admin_user = os.environ.get('ADMIN_USERNAME')
    env_admin_password = os.environ.get('ADMIN_PASSWORD')
    if not ADMIN_PATH.exists() and not (env_admin_user and env_admin_password):
        return render_template('admin_setup.html')
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        if env_admin_user and env_admin_password:
            valid = hmac.compare_digest(username, env_admin_user) and hmac.compare_digest(password, env_admin_password)
            admin_username = env_admin_user
        else:
            admin = json.loads(ADMIN_PATH.read_text(encoding='utf-8'))
            valid = username == admin.get('username') and check_password_hash(admin.get('password_hash', ''), password)
            admin_username = admin.get('username', '')
        if valid:
            session.clear()
            session['admin_logged_in'] = True
            session['admin_username'] = admin_username
            return redirect(url_for('dashboard'))
        flash('Incorrect username or password.', 'error')
    return render_template('admin_login.html')

@app.route('/admin/export')
@admin_required
def export_applications():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Application ID', 'Full name', 'Phone', 'Email', 'Reason', 'Submitted at (UTC)', 'Status'])
    with db() as conn:
        rows = conn.execute('SELECT * FROM applications ORDER BY id DESC').fetchall()
    for row in rows:
        writer.writerow([row['id'], row['name'], row['phone'], row['email'], row['reason'], row['submitted_at'], row['status']])
    from flask import Response
    return Response('\ufeff' + output.getvalue(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=rhema_applications.csv'})

@app.route('/admin/application/<int:application_id>/status', methods=['POST'])
@admin_required
def update_status(application_id):
    new_status = request.form.get('status', '')
    if new_status not in {'Pending', 'Contacted', 'Approved', 'Not proceeding'}:
        abort(400)
    with db() as conn:
        conn.execute('UPDATE applications SET status = ? WHERE id = ?', (new_status, application_id))
    flash('Application status updated.', 'success')
    return redirect(url_for('dashboard', status=request.form.get('return_status', 'All')))

@app.route('/admin/logout', methods=['POST'])
@admin_required
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))


@app.route('/member/register', methods=['GET', 'POST'])
def member_register():
    if request.method == 'POST':
        try:
            app_id = int(request.form.get('application_id', '0'))
        except ValueError:
            app_id = 0
        phone = request.form.get('phone', '').strip()
        username = request.form.get('username', '').strip().lower()
        password = request.form.get('password', '')
        with db() as conn:
            approved = conn.execute("SELECT * FROM applications WHERE id=? AND phone=? AND status='Approved'", (app_id, phone)).fetchone()
            exists = conn.execute('SELECT id FROM members WHERE application_id=? OR username=?', (app_id, username)).fetchone()
            if not approved or exists or not username or len(password) < 12:
                flash('We could not verify an approved application, or this account already exists. Use your exact application ID and phone number, and a password of at least 12 characters.', 'error')
            else:
                conn.execute('INSERT INTO members (application_id, username, password_hash, created_at) VALUES (?, ?, ?, ?)', (app_id, username, generate_password_hash(password), datetime.now(timezone.utc).isoformat()))
                flash('Account created. You can now sign in.', 'success')
                return redirect(url_for('member_login'))
    return render_template('member_register.html')

@app.route('/member/login', methods=['GET', 'POST'])
def member_login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip().lower()
        with db() as conn:
            member = conn.execute('SELECT * FROM members WHERE username=?', (username,)).fetchone()
        if member and check_password_hash(member['password_hash'], request.form.get('password', '')):
            session.clear(); session['member_id'] = member['id']; session['member_username'] = member['username']
            return redirect(url_for('member_home'))
        flash('Incorrect username or password.', 'error')
    return render_template('member_login.html')

def member_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('member_id'): return redirect(url_for('member_login'))
        return fn(*args, **kwargs)
    return wrapper

@app.route('/member')
@member_required
def member_home():
    with db() as conn:
        resources = conn.execute('SELECT * FROM resources ORDER BY id DESC').fetchall()
        announcements = conn.execute('SELECT * FROM announcements ORDER BY id DESC').fetchall()
    return render_template('member_home.html', resources=resources, announcements=announcements)

@app.route('/member/logout', methods=['POST'])
@member_required
def member_logout():
    session.clear(); return redirect(url_for('home'))

@app.route('/admin/content', methods=['GET', 'POST'])
@admin_required
def admin_content():
    if request.method == 'POST':
        kind=request.form.get('kind'); title=request.form.get('title','').strip(); body=request.form.get('body','').strip()
        if not title or not body or len(title)>160 or len(body)>10000:
            flash('Enter a title and content (maximum 10,000 characters).', 'error')
        else:
            with db() as conn:
                if kind == 'announcement': conn.execute('INSERT INTO announcements(title,body,created_at) VALUES(?,?,?)',(title,body,datetime.now(timezone.utc).isoformat()))
                elif kind == 'resource': conn.execute('INSERT INTO resources(title,category,body,created_at) VALUES(?,?,?,?)',(title,request.form.get('category','Bible Study')[:60],body,datetime.now(timezone.utc).isoformat()))
                else: abort(400)
            flash('Published successfully.', 'success')
        return redirect(url_for('admin_content'))
    with db() as conn:
        resources=conn.execute('SELECT * FROM resources ORDER BY id DESC').fetchall()
        announcements=conn.execute('SELECT * FROM announcements ORDER BY id DESC').fetchall()
    return render_template('admin_content.html',resources=resources,announcements=announcements)

@app.route('/admin/content/<kind>/<int:item_id>/delete', methods=['POST'])
@admin_required
def delete_content(kind,item_id):
    table = {'resource':'resources','announcement':'announcements'}.get(kind)
    if not table: abort(404)
    with db() as conn: conn.execute(f'DELETE FROM {table} WHERE id=?',(item_id,))
    flash('Item deleted.', 'success'); return redirect(url_for('admin_content'))

@app.errorhandler(400)
def bad_request(error):
    return render_template('error.html', message=getattr(error, 'description', 'Bad request.')), 400

init_db()
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', '5000')), debug=False)
