from flask import Flask, request, jsonify, send_from_directory, session
from flask_cors import CORS
import sqlite3
import hashlib
import os
from datetime import datetime

app = Flask(__name__, static_folder='static')
app.secret_key = 'golf-league-secret-change-me'
CORS(app)

DB = 'golf_league_v2.db'

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password_hash TEXT,
        golfer_index INTEGER,
        is_admin INTEGER DEFAULT 0
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS golfers (
        id INTEGER PRIMARY KEY,
        name TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS prior_scores (
        golfer_id INTEGER,
        score_index INTEGER,
        score REAL,
        PRIMARY KEY (golfer_id, score_index)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS weekly_scores (
        week INTEGER,
        golfer_id INTEGER,
        score REAL,
        PRIMARY KEY (week, golfer_id)
    )''')
    # Seed default golfers and users if empty
    c.execute('SELECT COUNT(*) FROM golfers')
    if c.fetchone()[0] == 0:
        names = ['Kim', 'Denny', 'Kevin', 'Vince', 'Josh', 'Nick', 'Chris']
        for i, name in enumerate(names):
            c.execute('INSERT INTO golfers (id, name) VALUES (?, ?)', (i, name))
        # Default users: username lowercase, password = Name1
        users = [
            ('kim', 'Kim1', 0, 0),
            ('denny', 'Denny1', 1, 0),
            ('kevin', 'Kevin1', 2, 0),
            ('vince', 'Vince1', 3, 0),
            ('josh', 'Josh1', 4, 0),
            ('nick', 'Nick1', 5, 0),
            ('chris', 'Chris1', 6, 0),
            ('admin', 'admin', -1, 1),
        ]
        for u, p, idx, adm in users:
            ph = hashlib.sha256(p.encode()).hexdigest()
            c.execute('INSERT INTO users (username, password_hash, golfer_index, is_admin) VALUES (?, ?, ?, ?)',
                      (u, ph, idx, adm))
    conn.commit()
    conn.close()

init_db()

def hash_pass(p):
    return hashlib.sha256(p.encode()).hexdigest()

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username', '').strip().lower()
    password = data.get('password', '')
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    if user and user['password_hash'] == hash_pass(password):
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['golfer_index'] = user['golfer_index']
        session['is_admin'] = bool(user['is_admin'])
        return jsonify({
            'ok': True,
            'username': user['username'],
            'golfer_index': user['golfer_index'],
            'is_admin': bool(user['is_admin'])
        })
    return jsonify({'ok': False, 'error': 'Invalid login'}), 401

@app.route('/api/change-password', methods=['POST'])
def change_password():
    if 'user_id' not in session:
        return jsonify({'error': 'Login required'}), 401
    data = request.json
    old_pass = data.get('old_password', '')
    new_pass = data.get('new_password', '')
    if not new_pass or len(new_pass) < 4:
        return jsonify({'error': 'New password must be at least 4 characters'}), 400
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    if not user or user['password_hash'] != hash_pass(old_pass):
        conn.close()
        return jsonify({'error': 'Current password is incorrect'}), 400
    conn.execute('UPDATE users SET password_hash = ? WHERE id = ?',
                 (hash_pass(new_pass), session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

@app.route('/api/me')
def me():
    if 'user_id' not in session:
        return jsonify({'ok': False}), 401
    return jsonify({
        'username': session['username'],
        'golfer_index': session['golfer_index'],
        'is_admin': session['is_admin']
    })

@app.route('/api/golfers')
def get_golfers():
    conn = get_db()
    golfers = [dict(r) for r in conn.execute('SELECT * FROM golfers ORDER BY id').fetchall()]
    conn.close()
    return jsonify(golfers)

@app.route('/api/golfers', methods=['POST'])
def update_golfers():
    if not session.get('is_admin'):
        return jsonify({'error': 'Admin only'}), 403
    names = request.json.get('names', [])
    conn = get_db()
    for i, name in enumerate(names[:7]):
        conn.execute('UPDATE golfers SET name = ? WHERE id = ?', (name, i))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

@app.route('/api/prior')
def get_prior():
    conn = get_db()
    rows = conn.execute('SELECT * FROM prior_scores').fetchall()
    conn.close()
    result = {i: ['']*10 for i in range(7)}
    for r in rows:
        result[r['golfer_id']][r['score_index']] = r['score']
    return jsonify(result)

@app.route('/api/prior', methods=['POST'])
def save_prior():
    if not session.get('is_admin'):
        return jsonify({'error': 'Admin only'}), 403
    data = request.json  # {golfer_id: [scores]}
    conn = get_db()
    for gid, scores in data.items():
        for idx, sc in enumerate(scores[:10]):
            if sc == '' or sc is None:
                conn.execute('DELETE FROM prior_scores WHERE golfer_id=? AND score_index=?', (int(gid), idx))
            else:
                conn.execute('INSERT OR REPLACE INTO prior_scores (golfer_id, score_index, score) VALUES (?, ?, ?)',
                             (int(gid), idx, float(sc)))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

@app.route('/api/scores/<int:week>')
def get_week(week):
    conn = get_db()
    rows = conn.execute('SELECT golfer_id, score FROM weekly_scores WHERE week = ?', (week,)).fetchall()
    conn.close()
    scores = [''] * 7
    for r in rows:
        scores[r['golfer_id']] = r['score']
    return jsonify(scores)

@app.route('/api/scores/<int:week>', methods=['POST'])
def save_week(week):
    if 'user_id' not in session:
        return jsonify({'error': 'Login required'}), 401
    scores = request.json.get('scores', [])
    is_admin = session.get('is_admin', False)
    my_index = session.get('golfer_index', -1)
    conn = get_db()
    for i, sc in enumerate(scores[:7]):
        if not is_admin and i != my_index:
            continue  # skip others
        if sc == '' or sc is None:
            conn.execute('DELETE FROM weekly_scores WHERE week=? AND golfer_id=?', (week, i))
        else:
            conn.execute('INSERT OR REPLACE INTO weekly_scores (week, golfer_id, score) VALUES (?, ?, ?)',
                         (week, i, float(sc)))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

@app.route('/api/standings')
def standings():
    conn = get_db()
    golfers = [dict(r) for r in conn.execute('SELECT * FROM golfers ORDER BY id').fetchall()]
    all_scores = {}
    for r in conn.execute('SELECT * FROM weekly_scores').fetchall():
        all_scores.setdefault(r['week'], {})[r['golfer_id']] = r['score']
    prior = {}
    for r in conn.execute('SELECT * FROM prior_scores').fetchall():
        prior.setdefault(r['golfer_id'], [None]*10)[r['score_index']] = r['score']
    conn.close()

    def get_avg_for_week(gid, week):
        prev = []
        # prior year
        for s in prior.get(gid, []):
            if s is not None:
                prev.append(s)
        # current year before this week
        for w in sorted(all_scores.keys()):
            if w >= week:
                break
            if gid in all_scores[w]:
                prev.append(all_scores[w][gid])
        last10 = prev[-10:]
        if len(last10) < 10:
            return None
        srt = sorted(last10)
        return sum(srt[1:9]) / 8

    totals = [0.0] * 7
    weeks = sorted(all_scores.keys())
    for w in weeks:
        week_scores = all_scores[w]
        for i in range(7):
            sc = week_scores.get(i)
            if sc is None:
                continue
            avg = get_avg_for_week(i, w)
            avg_pt = 1 if (avg is not None and sc <= avg) else 0
            h2h = 0
            for j in range(7):
                if i == j or j not in week_scores:
                    continue
                other = week_scores[j]
                if sc < other:
                    h2h += 1
                elif sc == other:
                    h2h += 0.5
            totals[i] += avg_pt + h2h

    # current averages (for next week)
    next_week = max(weeks) + 1 if weeks else 1
    result = []
    for i, g in enumerate(golfers):
        curr_avg = get_avg_for_week(i, next_week)
        result.append({
            'name': g['name'],
            'total': round(totals[i], 1),
            'current_average': round(curr_avg, 1) if curr_avg else None
        })
    result.sort(key=lambda x: -x['total'])
    return jsonify(result)

if __name__ == '__main__':
    os.makedirs('static', exist_ok=True)
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
