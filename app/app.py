
import os
import sqlite3
from flask import Flask, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
app = Flask(__name__)
@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"

    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "frame-ancestors 'none'; "
        "form-action 'self'; "
        "base-uri 'self'"
    )

    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )

    response.headers["Cache-Control"] = "no-store"

    return response

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[]
)
app.secret_key = os.environ.get("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("SECRET_KEY environment variable is required")

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "false").lower() == "true"

app.config["DATABASE"] = os.path.join(
    os.path.dirname(__file__), "securebank.db"
)


def get_db():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                balance REAL DEFAULT 1000.0
            )
        """)


@app.route("/")
def home():
    return jsonify({
        "application": "SecureBank",
        "status": "running",
        "version": "1.0"
    })


@app.route("/health")
def health():
    return jsonify({"status": "healthy"})


@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or len(password) < 8:
        return jsonify({
            "error": "Username required and password must have 8 characters minimum"
        }), 400

    hashed_password = generate_password_hash(password)

    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, hashed_password)
            )

        return jsonify({
            "message": "Account created successfully"
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "Username already exists"
        }), 409


@app.route("/login", methods=["POST"])
@limiter.limit("5 per minute")
def login():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "")
    password = data.get("password", "")

    with get_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()

    if user and check_password_hash(user["password"], password):
        session.clear()
        session["user_id"] = user["id"]

        return jsonify({
            "message": "Login successful",
            "user_id": user["id"]
        }), 200

    return jsonify({
        "error": "Invalid credentials"
    }), 401


@app.route("/api/balance/<int:user_id>")
def balance(user_id):
    logged_user_id = session.get("user_id")

    if logged_user_id is None:
        return jsonify({
            "error": "Authentication required"
        }), 401

    if logged_user_id != user_id:
        return jsonify({
            "error": "Access forbidden"
        }), 403

    with get_db() as conn:
        user = conn.execute(
            "SELECT username, balance FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

    if not user:
        return jsonify({
            "error": "User not found"
        }), 404

    return jsonify({
        "username": user["username"],
        "balance": user["balance"]
    })


if __name__ == "__main__":
    init_db()
    app.run(
        host=os.environ.get("APP_HOST", "127.0.0.1"),
        port=5000,
        debug=False
    )

