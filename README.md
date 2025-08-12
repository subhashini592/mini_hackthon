# Multi-Role Sports Tournament Manager

Simple Flask app using MongoDB (pymongo) as the datastore (no SQL).
Features:
- Admin: create tournaments, register teams, schedule matches, update scores.
- User: view fixtures, team stats, and leaderboards.

## Quick start

1. Install dependencies:
```
pip install -r requirements.txt
```

2. Set `MONGO_URI` environment variable (optional). Example local:
```
export MONGO_URI="mongodb://localhost:27017/"
```
Or use a MongoDB Atlas connection string.

3. Run the app:
```
python app.py
```

4. Open http://127.0.0.1:5000

## Admin login
- Username: `admin`
- Password: `adminpass`

(You can change these in `app.py`.)

