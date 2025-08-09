
from flask import Flask, render_template, request, redirect, url_for, session
from datetime import timedelta, datetime
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__)
app.secret_key = "dev-secret-change-me"
app.permanent_session_lifetime = timedelta(hours=3)

DB_PATH = os.path.join(os.path.dirname(__file__), "users.db")

# ---------------------------
# DB helpers
# ---------------------------
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS leaderboard (
                username TEXT PRIMARY KEY,
                best_score INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.commit()

def get_user(username):
    with db() as conn:
        cur = conn.execute("SELECT * FROM users WHERE username = ?", (username,))
        return cur.fetchone()

def create_user(username, password):
    if get_user(username):
        return False, "Username already exists."
    pwd_hash = generate_password_hash(password)
    with db() as conn:
        conn.execute(
            "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
            (username, pwd_hash, datetime.utcnow().isoformat())
        )
        conn.commit()
    return True, None

def validate_user(username, password):
    row = get_user(username)
    if not row:
        return False
    return check_password_hash(row["password_hash"], password)

def update_leaderboard(username, score):
    with db() as conn:
        cur = conn.execute("SELECT best_score FROM leaderboard WHERE username = ?", (username,))
        row = cur.fetchone()
        if row is None:
            conn.execute("INSERT INTO leaderboard (username, best_score) VALUES (?, ?)", (username, score))
        else:
            best = row["best_score"]
            if score > best:
                conn.execute("UPDATE leaderboard SET best_score = ? WHERE username = ?", (score, username))
        conn.commit()

def get_leaderboard():
    with db() as conn:
        cur = conn.execute("SELECT username, best_score FROM leaderboard ORDER BY best_score DESC, username ASC")
        return cur.fetchall()

# ---------------------------
# Quiz content
# ---------------------------
QUESTIONS = [
    {"id": 1, "text": "Which language does Flask use?", "options": ["Python", "Java", "C#", "Go"], "answer": "Python"},
    {"id": 2, "text": "Jinja2 is primarily used for…", "options": ["Databases", "Templating", "Networking", "Image Processing"], "answer": "Templating"},
    {"id": 3, "text": "Which HTTP method is typically used to submit forms?", "options": ["PUT", "GET", "POST", "DELETE"], "answer": "POST"},
]

def current_user():
    uname = session.get("username")
    # user must exist in DB to be considered logged in
    if uname and get_user(uname):
        return uname
    return None

# ---------------------------
# Routes
# ---------------------------
@app.route("/")
def home():
    user = current_user()
    return render_template("home.html", user=user)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if validate_user(username, password):
            session.permanent = True
            session["username"] = username
            session.pop("last_score", None)
            return redirect(url_for("quiz"))
        return render_template("login.html", error="Invalid credentials. Try again.")

    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        confirm  = request.form.get("confirm", "").strip()

        if not username or not password:
            return render_template("register.html", error="Username and password are required.")
        if password != confirm:
            return render_template("register.html", error="Passwords do not match.")

        ok, err = create_user(username, password)
        if not ok:
            return render_template("register.html", error=err)

        # Auto-login after registration
        session["username"] = username
        return redirect(url_for("quiz"))

    return render_template("register.html")

@app.route("/quiz", methods=["GET", "POST"])
def quiz():
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    if request.method == "POST":
        score = 0
        for q in QUESTIONS:
            picked = request.form.get(f"q{q['id']}")
            if picked == q["answer"]:
                score += 1

        session["last_score"] = score
        update_leaderboard(user, score)
        return redirect(url_for("result"))

    return render_template("quiz.html", user=user, questions=QUESTIONS)

@app.route("/result")
def result():
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    score = session.get("last_score")
    if score is None:
        return redirect(url_for("quiz"))

    total = len(QUESTIONS)

    # Personalized messages (optional demo)
    u = user.lower()
    if u == "aaron":
        message = "Top performance! You're on fire 🔥"
        css_class = "topper"
    elif u == "harshit":
        message = "Not bad, but push a bit harder 💪"
        css_class = "needs-improvement"
    else:
        message = "Nice! You're on the right track ✅"
        css_class = "on-track"

    return render_template(
        "result.html",
        user=user,
        score=score,
        total=total,
        message=message,
        result_class=css_class
    )

@app.route("/leaderboard")
def leaderboard():
    board = get_leaderboard()
    return render_template("leaderboard.html", board=board)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
