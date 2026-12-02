# Golf League Scorer – Backend Version

True multi-user app. Scores are stored on the server and shared across all phones. Each golfer can only edit their own scores.

## Default Logins
| Username | Password | Access |
|----------|----------|--------|
| golfer1–golfer7 | pass1–pass7 | Own scores only |
| admin | admin | Full access |

## Run Locally
```bash
cd golf-league-backend
pip install -r requirements.txt
python app.py
```
Then open http://localhost:5000 on your phone (same Wi-Fi) or computer.

## Deploy for Free (public URL + QR code)
Recommended free hosts:
- **Render.com** (easiest)
- **Railway.app**
- **Fly.io**

### Render.com steps
1. Push this folder to a GitHub repo.
2. Go to render.com → New → Web Service → connect the repo.
3. Build command: `pip install -r requirements.txt`
4. Start command: `python app.py`
5. Deploy. You’ll get a public URL like `https://golf-league-xxxx.onrender.com`
6. Send me that URL and I’ll generate a QR code for the players.

## Data
All data is stored in `golf_league.db` (SQLite). Back it up if you want.

## Security note
Change the `app.secret_key` in `app.py` before deploying publicly.
