import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from pymongo import MongoClient
from bson.objectid import ObjectId
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET', 'devsecret123')

# --- Your MongoDB URI here ---
MONGO_URI = "mongodb+srv://subhashini05:subha12344@cluster2.arpjtwy.mongodb.net/todo"
client = MongoClient(MONGO_URI)
db = client['tournament_db']
tournaments = db['tournaments']
teams = db['teams']
matches = db['matches']

# Simple admin credentials (change for production)
ADMIN_USERNAME = os.environ.get('ADMIN_USER', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASS', 'adminpass')

# ---------- Helpers ----------
def compute_standings(tournament_id):
    stats = {}
    for t in teams.find({"tournament_id": ObjectId(tournament_id)}):
        stats[str(t['_id'])] = {
            "team_name": t['name'],
            "played": 0,
            "won": 0,
            "draw": 0,
            "lost": 0,
            "goals_for": 0,
            "goals_against": 0,
            "points": 0
        }
    for m in matches.find({"tournament_id": ObjectId(tournament_id)}):
        if m.get('score'):
            a_id = str(m['team_a'])
            b_id = str(m['team_b'])
            a_score = int(m['score'].get('a', 0))
            b_score = int(m['score'].get('b', 0))
            for tid in (a_id, b_id):
                stats[tid]['played'] += 1
            stats[a_id]['goals_for'] += a_score
            stats[a_id]['goals_against'] += b_score
            stats[b_id]['goals_for'] += b_score
            stats[b_id]['goals_against'] += a_score
            if a_score > b_score:
                stats[a_id]['won'] += 1
                stats[b_id]['lost'] += 1
                stats[a_id]['points'] += 3
            elif b_score > a_score:
                stats[b_id]['won'] += 1
                stats[a_id]['lost'] += 1
                stats[b_id]['points'] += 3
            else:
                stats[a_id]['draw'] += 1
                stats[b_id]['draw'] += 1
                stats[a_id]['points'] += 1
                stats[b_id]['points'] += 1
    return stats

# ---------- Public routes ----------
@app.route('/')
def index():
    all_tournaments = list(tournaments.find().sort("created_at", -1))
    return render_template('index.html', tournaments=all_tournaments)

@app.route('/tournament/<tid>')
def view_tournament(tid):
    tour = tournaments.find_one({"_id": ObjectId(tid)})
    tour_teams = list(teams.find({"tournament_id": ObjectId(tid)}))
    tour_matches = list(matches.find({"tournament_id": ObjectId(tid)}).sort("match_time", 1))
    standings = compute_standings(tid)
    leaderboard = sorted(standings.values(), key=lambda x: (-x['points'], -(x['goals_for']-x['goals_against']), -x['goals_for']))
    return render_template('view_tournament.html', tournament=tour, teams=tour_teams, matches=tour_matches, leaderboard=leaderboard)

@app.route('/leaderboard/<tid>')
def leaderboard(tid):
    standings = compute_standings(tid)
    leaderboard = sorted(standings.values(), key=lambda x: (-x['points'], -(x['goals_for']-x['goals_against']), -x['goals_for']))
    return render_template('leaderboard.html', leaderboard=leaderboard)

# ---------- Admin auth ----------
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        u = request.form.get('username')
        p = request.form.get('password')
        if u == ADMIN_USERNAME and p == ADMIN_PASSWORD:
            session['is_admin'] = True
            flash('Logged in as admin', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('is_admin', None)
    flash('Logged out', 'info')
    return redirect(url_for('index'))

def admin_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*a, **kw):
        if not session.get('is_admin'):
            flash('Admin login required', 'warning')
            return redirect(url_for('admin_login'))
        return fn(*a, **kw)
    return wrapper

# ---------- Admin dashboard ----------
@app.route('/admin')
@admin_required
def admin_dashboard():
    all_tournaments = list(tournaments.find().sort("created_at", -1))
    return render_template('admin.html', tournaments=all_tournaments)

@app.route('/admin/tournament/create', methods=['GET', 'POST'])
@admin_required
def create_tournament():
    if request.method == 'POST':
        name = request.form.get('name')
        desc = request.form.get('description')
        tournaments.insert_one({
            "name": name,
            "description": desc,
            "created_at": datetime.utcnow()
        })
        flash('Tournament created', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('create_tournament.html')

@app.route('/admin/team/create/<tid>', methods=['GET', 'POST'])
@admin_required
def create_team(tid):
    if request.method == 'POST':
        name = request.form.get('name')
        coach = request.form.get('coach')
        teams.insert_one({
            "tournament_id": ObjectId(tid),
            "name": name,
            "coach": coach,
            "created_at": datetime.utcnow()
        })
        flash('Team registered', 'success')
        return redirect(url_for('view_tournament', tid=tid))
    tour = tournaments.find_one({"_id": ObjectId(tid)})
    return render_template('create_team.html', tournament=tour)

@app.route('/admin/match/schedule/<tid>', methods=['GET', 'POST'])
@admin_required
def schedule_match(tid):
    tour = tournaments.find_one({"_id": ObjectId(tid)})
    tour_teams = list(teams.find({"tournament_id": ObjectId(tid)}))
    if request.method == 'POST':
        team_a = request.form.get('team_a')
        team_b = request.form.get('team_b')
        when = request.form.get('match_time')
        try:
            match_time = datetime.fromisoformat(when)
        except Exception:
            match_time = datetime.utcnow()
        matches.insert_one({
            "tournament_id": ObjectId(tid),
            "team_a": ObjectId(team_a),
            "team_b": ObjectId(team_b),
            "match_time": match_time,
            "score": None,
            "created_at": datetime.utcnow()
        })
        flash('Match scheduled', 'success')
        return redirect(url_for('view_tournament', tid=tid))
    return render_template('schedule_match.html', tournament=tour, teams=tour_teams)

@app.route('/admin/match/<mid>/score', methods=['GET', 'POST'])
@admin_required
def update_score(mid):
    m = matches.find_one({"_id": ObjectId(mid)})
    if request.method == 'POST':
        a = request.form.get('score_a', '0')
        b = request.form.get('score_b', '0')
        matches.update_one({"_id": ObjectId(mid)}, {"$set": {"score": {"a": int(a), "b": int(b)}}})
        flash('Score updated', 'success')
        return redirect(url_for('view_tournament', tid=str(m['tournament_id'])))
    team_a = teams.find_one({"_id": m['team_a']})
    team_b = teams.find_one({"_id": m['team_b']})
    return render_template('update_score.html', match=m, team_a=team_a, team_b=team_b)

# ---------- API ----------
@app.route('/api/tournament/<tid>/matches')
def api_matches(tid):
    tour_matches = list(matches.find({"tournament_id": ObjectId(tid)}).sort("match_time", 1))
    def serialize(m):
        return {
            "id": str(m['_id']),
            "team_a": str(m['team_a']),
            "team_b": str(m['team_b']),
            "match_time": m.get('match_time').isoformat() if m.get('match_time') else None,
            "score": m.get('score')
        }
    return {"matches": [serialize(m) for m in tour_matches]}

if __name__ == '__main__':
    app.run(debug=True)
