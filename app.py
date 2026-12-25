import os
import sys
import base64
import sqlite3
from datetime import datetime
from flask import Flask, g, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash


def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


_DATA_DIR = os.environ.get("RAILWAY_VOLUME_MOUNT_PATH", os.path.dirname(os.path.abspath(__file__)))
os.makedirs(_DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(_DATA_DIR, "stars.db")

app = Flask(__name__, template_folder=resource_path("templates"))
app.secret_key = os.environ.get("SECRET_KEY", "stars-secret-key-change-me")

ADMIN_USERNAME = "roma"
ADMIN_PASSWORD = "3322ROMAS@@!R22"
BOT_USERNAME = "swill"
BOT_PASSWORD = "swill_bot_no_login_000"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    display_name TEXT DEFAULT '',
    bio TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    birth_date TEXT DEFAULT '',
    work_hours TEXT DEFAULT '',
    stars_balance INTEGER NOT NULL DEFAULT 0,
    is_admin INTEGER NOT NULL DEFAULT 0,
    bg_theme TEXT DEFAULT 'green',
    avatar_emoji TEXT DEFAULT '',
    avatar_data TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    last_seen TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS likes (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, post_id)
);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS follows (
    follower_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    following_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY (follower_id, following_id)
);
CREATE TABLE IF NOT EXISTS gifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    emoji TEXT NOT NULL,
    price INTEGER NOT NULL,
    rarity TEXT NOT NULL DEFAULT 'common',
    model TEXT DEFAULT '',
    pattern TEXT DEFAULT '',
    bg_style TEXT DEFAULT '',
    description TEXT DEFAULT '',
    max_supply INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS user_gifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    gift_id INTEGER NOT NULL REFERENCES gifts(id),
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    from_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    serial_no INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_a INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    user_b INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    UNIQUE(user_a, user_b)
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    gift_id INTEGER REFERENCES gifts(id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS channel_members (
    channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (channel_id, user_id)
);
CREATE TABLE IF NOT EXISTS channel_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

GIFTS = [
    ("heart",   "Сердечко",   "❤️", 15,   "common",    "Heart",   "Glow",    "red",    "Тёплое сердечко для близких", 0),
    ("duck",    "Утка",       "🦆", 25,   "common",    "Duck",    "Stars",   "black",  "Резиновая утка-талисман", 0),
    ("rose",    "Роза",       "🌹", 35,   "common",    "Rose",    "Neon",    "pink",   "Красная роза с неоновой подсветкой", 0),
    ("bear",    "Мишка",      "🐻", 40,   "common",    "Bear",    "Honey",   "brown",  "Плюшевый мишка-друг", 0),
    ("cake",    "Тортик",     "🎂", 50,   "common",    "Cake",    "Candle",  "yellow", "Праздничный торт со свечой", 0),
    ("tree",    "Ёлка",       "🎄", 60,   "rare",      "Tree",    "Snow",    "green",  "Новогодняя ёлка с гирляндами", 0),
    ("fire",    "Огонь",      "🔥", 80,   "rare",      "Flame",   "Sparks",  "red",    "Пламя с искрами", 0),
    ("star",    "Звезда",     "⭐", 100,  "rare",      "Star",    "Prism",   "blue",   "Сияющая звезда", 0),
    ("moon",    "Луна",       "🌙", 120,  "rare",      "Moon",    "Crater",  "purple", "Лунный серп с кратерами", 0),
    ("sun",     "Солнце",     "☀️", 140,  "epic",      "Sun",     "Rays",    "orange", "Солнце с лучами", 0),
    ("crown",   "Корона",     "👑", 150,  "epic",      "Crown",   "Royal",   "gold",   "Королевская корона", 0),
    ("diamond", "Алмаз",      "💎", 500,  "epic",      "Diamond", "Prism",   "cyan",   "Огранённый алмаз", 111),
    ("rocket",  "Ракета",     "🚀", 600,  "epic",      "Rocket",  "Flame",   "black",  "Космическая ракета", 77),
    ("trophy",  "Кубок",      "🏆", 800,  "legendary", "Trophy",  "Gold",    "gold",   "Кубок победителя", 50),
    ("ring",    "Кольцо",     "💍", 900,  "legendary", "Ring",    "Shine",   "silver", "Кольцо с бриллиантом", 33),
    ("unicorn", "Единорог",   "🦄", 1200, "legendary", "Unicorn", "Rainbow", "pink",   "Волшебный единорог", 11),
    ("phoenix", "Феникс",     "🔥", 1500, "legendary", "Phoenix", "Ember",   "red",    "Огненный феникс", 5),
    ("galaxy",  "Галактика",  "🌌", 2000, "legendary", "Galaxy",  "Nebula",  "black",  "Целая галактика в подарок", 3),
]

BG_STYLES = {
    "black":  "linear-gradient(135deg, #0b0b0f, #1b1b25)",
    "red":    "linear-gradient(135deg, #3a0a0a, #7a1111)",
    "green":  "linear-gradient(135deg, #1f3d1f, #3f7a3f)",
    "pink":   "linear-gradient(135deg, #3d102c, #8a1f5c)",
    "purple": "linear-gradient(135deg, #1e103d, #4b1f8a)",
    "blue":   "linear-gradient(135deg, #0a1a3a, #1f4a8a)",
    "gold":   "linear-gradient(135deg, #3a2a05, #8a6a10)",
    "silver": "linear-gradient(135deg, #22222a, #66667a)",
    "brown":  "linear-gradient(135deg, #2a1a0a, #5a3a1a)",
    "yellow": "linear-gradient(135deg, #3a3205, #8a7a10)",
    "orange": "linear-gradient(135deg, #3a1f05, #8a4a10)",
    "cyan":   "linear-gradient(135deg, #052a3a, #107a8a)",
}


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)

    def add_col(table, col, ddl):
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
        if col not in cols:
            conn.execute(ddl)

    add_col("users", "bg_theme", "ALTER TABLE users ADD COLUMN bg_theme TEXT DEFAULT 'green'")
    add_col("users", "avatar_emoji", "ALTER TABLE users ADD COLUMN avatar_emoji TEXT DEFAULT ''")
    add_col("users", "avatar_data", "ALTER TABLE users ADD COLUMN avatar_data TEXT DEFAULT ''")
    add_col("users", "phone", "ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")
    add_col("users", "birth_date", "ALTER TABLE users ADD COLUMN birth_date TEXT DEFAULT ''")
    add_col("users", "work_hours", "ALTER TABLE users ADD COLUMN work_hours TEXT DEFAULT ''")
    add_col("users", "last_seen", "ALTER TABLE users ADD COLUMN last_seen TEXT DEFAULT ''")
    add_col("gifts", "model", "ALTER TABLE gifts ADD COLUMN model TEXT DEFAULT ''")
    add_col("gifts", "pattern", "ALTER TABLE gifts ADD COLUMN pattern TEXT DEFAULT ''")
    add_col("gifts", "bg_style", "ALTER TABLE gifts ADD COLUMN bg_style TEXT DEFAULT ''")
    add_col("gifts", "description", "ALTER TABLE gifts ADD COLUMN description TEXT DEFAULT ''")
    add_col("gifts", "max_supply", "ALTER TABLE gifts ADD COLUMN max_supply INTEGER NOT NULL DEFAULT 0")
    add_col("user_gifts", "serial_no", "ALTER TABLE user_gifts ADD COLUMN serial_no INTEGER NOT NULL DEFAULT 0")
    add_col("messages", "gift_id", "ALTER TABLE messages ADD COLUMN gift_id INTEGER")

    for code, name, emoji, price, rarity, model, pattern, bg, desc, supply in GIFTS:
        row = conn.execute("SELECT id FROM gifts WHERE code = ?", (code,)).fetchone()
        if row:
            conn.execute(
                "UPDATE gifts SET name=?, emoji=?, price=?, rarity=?, model=?, pattern=?, bg_style=?, description=?, max_supply=? WHERE code=?",
                (name, emoji, price, rarity, model, pattern, bg, desc, supply, code),
            )
        else:
            conn.execute(
                "INSERT INTO gifts (code, name, emoji, price, rarity, model, pattern, bg_style, description, max_supply) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (code, name, emoji, price, rarity, model, pattern, bg, desc, supply),
            )

    existing = conn.execute("SELECT id FROM users WHERE username = ?", (ADMIN_USERNAME,)).fetchone()
    if not existing:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, display_name, bio, phone, stars_balance, is_admin, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 1, ?)",
            (ADMIN_USERNAME, generate_password_hash(ADMIN_PASSWORD),
             "Roma Shpakov #FLINRP", "@Bydy02 Manager, write to him", "+56 9 4717 5379", 1000000, now()),
        )
        uid = cur.lastrowid
        conn.execute("INSERT INTO transactions (user_id, amount, reason, created_at) VALUES (?, ?, ?, ?)",
                     (uid, 1000000, "creator balance", now()))
    else:
        conn.execute(
            "UPDATE users SET password_hash = ?, display_name = ?, is_admin = 1 WHERE username = ?",
            (generate_password_hash(ADMIN_PASSWORD), "Roma Shpakov #FLINRP", ADMIN_USERNAME),
        )

    bot = conn.execute("SELECT id FROM users WHERE username = ?", (BOT_USERNAME,)).fetchone()
    if not bot:
        conn.execute(
            "INSERT INTO users (username, password_hash, display_name, bio, stars_balance, is_admin, created_at) "
            "VALUES (?, ?, ?, ?, 0, 0, ?)",
            (BOT_USERNAME, generate_password_hash(BOT_PASSWORD), "ИИ-помощник",
             "удаляю чаты и включаю музыку", now()),
        )
    conn.commit()
    conn.close()


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    u = get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if u:
        get_db().execute("UPDATE users SET last_seen = ? WHERE id = ?", (now(), uid))
        get_db().commit()
    return u


def login_required(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        u = current_user()
        if not u or not u["is_admin"]:
            abort(403)
        return f(*args, **kwargs)
    return wrapper


def add_stars(db, user_id, amount, reason):
    db.execute("UPDATE users SET stars_balance = stars_balance + ? WHERE id = ?", (amount, user_id))
    db.execute("INSERT INTO transactions (user_id, amount, reason, created_at) VALUES (?, ?, ?, ?)",
               (user_id, amount, reason, now()))


def get_or_create_chat(db, u1, u2):
    a, b = (u1, u2) if u1 < u2 else (u2, u1)
    row = db.execute("SELECT * FROM chats WHERE user_a = ? AND user_b = ?", (a, b)).fetchone()
    if row:
        return row
    cur = db.execute("INSERT INTO chats (user_a, user_b, created_at) VALUES (?, ?, ?)", (a, b, now()))
    db.commit()
    return db.execute("SELECT * FROM chats WHERE id = ?", (cur.lastrowid,)).fetchone()


def next_serial(db, gift_id, max_supply):
    if not max_supply:
        return 0
    used = db.execute("SELECT COUNT(*) FROM user_gifts WHERE gift_id = ? AND serial_no > 0",
                      (gift_id,)).fetchone()[0]
    if used >= max_supply:
        return None
    return used + 1


@app.context_processor
def inject_user():
    return {"me": current_user(), "BG_STYLES": BG_STYLES}


@app.template_filter("fmt_time")
def fmt_time(value):
    if not value:
        return ""
    try:
        dt = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return value
    today = datetime.now().date()
    if dt.date() == today:
        return "сегодня " + dt.strftime("%H:%M")
    if (today - dt.date()).days == 1:
        return "вчера " + dt.strftime("%H:%M")
    return dt.strftime("%d.%m.%Y %H:%M")


@app.template_filter("last_seen")
def last_seen(value):
    if not value:
        return "был(а) недавно"
    try:
        dt = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return "был(а) недавно"
    diff = (datetime.now() - dt).total_seconds()
    if diff < 120:
        return "в сети"
    if diff < 3600:
        return f"был(а) {int(diff // 60)} мин назад"
    if diff < 86400:
        return f"был(а) {int(diff // 3600)} ч назад"
    return "был(а) давно"


def bot_reply(db, chat_id, bot_id, text):
    t = (text or "").strip().lower()
    if any(k in t for k in ["удали чат", "очисти чат", "удалить чат", "стереть чат"]):
        db.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
        db.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
        db.commit()
        return
    if any(k in t for k in ["включи", "музыка", "music", "play"]):
        query = text
        for k in ["включи", "музыка", "music", "play", "песню", "трек"]:
            query = query.replace(k, "").strip()
        if not query:
            query = "lofi"
        q_plus = query.replace(" ", "+")
        q_url = query.replace(" ", "%20")
        yt = f"https://www.youtube.com/embed?listType=search&list={q_plus}"
        sc = f"https://w.soundcloud.com/player/?url=https%3A//soundcloud.com/search%3Fq%3D{q_url}"
        reply = (
            f"🎵 Включаю: {query}\n"
            f"<iframe width='100%' height='180' src='{yt}' frameborder='0' allowfullscreen></iframe>\n"
            f"<iframe width='100%' height='120' src='{sc}' frameborder='0'></iframe>"
        )
    elif any(k in t for k in ["привет", "hello", "hi"]):
        reply = "Привет! Я SWILL. Напиши «включи <песня>» или «удали чат»."
    elif any(k in t for k in ["помощь", "help", "команды", "кто ты"]):
        reply = ("Я SWILL — ИИ-помощник STARS.\n"
                 "• включи <запрос> — музыка\n"
                 "• удали чат — очистить чат")
    else:
        reply = "Напиши «помощь»."
    db.execute("INSERT INTO messages (chat_id, sender_id, content, created_at) VALUES (?, ?, ?, ?)",
               (chat_id, bot_id, reply, now()))
    db.commit()


@app.route("/search")
@login_required
def search():
    q = (request.args.get("q") or "").strip()
    db = get_db()
    users = []
    posts = []
    if q:
        like = f"%{q}%"
        users = db.execute(
            "SELECT * FROM users WHERE username LIKE ? OR display_name LIKE ? OR bio LIKE ? "
            "ORDER BY username ASC LIMIT 50",
            (like, like, like),
        ).fetchall()
        posts = db.execute(
            "SELECT p.*, u.username, u.display_name FROM posts p JOIN users u ON u.id = p.user_id "
            "WHERE p.content LIKE ? ORDER BY p.id DESC LIMIT 50",
            (like,),
        ).fetchall()
    return render_template("search.html", q=q, users=users, posts=posts)


@app.route("/contacts")
@login_required
def contacts():
    db = get_db()
    uid = session["user_id"]
    following = db.execute("""
        SELECT u.* FROM follows f JOIN users u ON u.id = f.following_id
        WHERE f.follower_id = ? ORDER BY u.username ASC
    """, (uid,)).fetchall()
    followers = db.execute("""
        SELECT u.* FROM follows f JOIN users u ON u.id = f.follower_id
        WHERE f.following_id = ? ORDER BY u.username ASC
    """, (uid,)).fetchall()
    return render_template("contacts.html", following=following, followers=followers)


@app.route("/")
@login_required
def feed():
    db = get_db()
    posts = db.execute("""
        SELECT p.*, u.username, u.display_name, u.avatar_emoji, u.avatar_data,
               (SELECT COUNT(*) FROM likes WHERE post_id = p.id) AS likes_count,
               (SELECT COUNT(*) FROM comments WHERE post_id = p.id) AS comments_count,
               EXISTS(SELECT 1 FROM likes WHERE post_id = p.id AND user_id = ?) AS liked
        FROM posts p JOIN users u ON u.id = p.user_id
        ORDER BY p.id DESC LIMIT 100
    """, (session["user_id"],)).fetchall()
    return render_template("feed.html", posts=posts)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        if not (3 <= len(username) <= 30) or not username.replace("_", "").isalnum():
            flash("Имя: 3–30 символов, буквы/цифры/подчёркивание.")
            return redirect(url_for("register"))
        if len(password) < 6:
            flash("Пароль минимум 6 символов.")
            return redirect(url_for("register"))
        if not phone:
            flash("Укажи номер телефона (можно любой).")
            return redirect(url_for("register"))
        db = get_db()
        try:
            cur = db.execute(
                "INSERT INTO users (username, password_hash, phone, stars_balance, created_at) VALUES (?, ?, ?, ?, ?)",
                (username, generate_password_hash(password), phone, 100, now()),
            )
            uid = cur.lastrowid
            db.execute("INSERT INTO transactions (user_id, amount, reason, created_at) VALUES (?, ?, ?, ?)",
                       (uid, 100, "welcome bonus", now()))
            db.commit()
        except sqlite3.IntegrityError:
            flash("Имя занято.")
            return redirect(url_for("register"))
        flash("Аккаунт создан. Войди.")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            return redirect(url_for("feed"))
        flash("Неверный логин или пароль.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/post", methods=["POST"])
@login_required
def create_post():
    content = request.form.get("content", "").strip()
    if content and len(content) <= 1000:
        db = get_db()
        db.execute("INSERT INTO posts (user_id, content, created_at) VALUES (?, ?, ?)",
                   (session["user_id"], content, now()))
        db.commit()
    return redirect(url_for("feed"))


@app.route("/post/<int:post_id>/like", methods=["POST"])
@login_required
def toggle_like(post_id):
    db = get_db()
    ex = db.execute("SELECT 1 FROM likes WHERE user_id = ? AND post_id = ?",
                    (session["user_id"], post_id)).fetchone()
    if ex:
        db.execute("DELETE FROM likes WHERE user_id = ? AND post_id = ?", (session["user_id"], post_id))
    else:
        db.execute("INSERT INTO likes (user_id, post_id) VALUES (?, ?)", (session["user_id"], post_id))
    db.commit()
    return redirect(request.referrer or url_for("feed"))


@app.route("/post/<int:post_id>", methods=["GET", "POST"])
@login_required
def post_detail(post_id):
    db = get_db()
    post = db.execute("""
        SELECT p.*, u.username, u.display_name, u.avatar_data,
               (SELECT COUNT(*) FROM likes WHERE post_id = p.id) AS likes_count,
               EXISTS(SELECT 1 FROM likes WHERE post_id = p.id AND user_id = ?) AS liked
        FROM posts p JOIN users u ON u.id = p.user_id WHERE p.id = ?
    """, (session["user_id"], post_id)).fetchone()
    if not post:
        abort(404)
    if request.method == "POST":
        content = request.form.get("content", "").strip()
        if content:
            db.execute("INSERT INTO comments (user_id, post_id, content, created_at) VALUES (?, ?, ?, ?)",
                       (session["user_id"], post_id, content, now()))
            db.commit()
        return redirect(url_for("post_detail", post_id=post_id))
    comments = db.execute("""
        SELECT c.*, u.username FROM comments c JOIN users u ON u.id = c.user_id
        WHERE c.post_id = ? ORDER BY c.id ASC
    """, (post_id,)).fetchall()
    return render_template("post.html", post=post, comments=comments)


@app.route("/u/<username>")
@login_required
def profile(username):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if not user:
        abort(404)
    posts = db.execute("""
        SELECT p.*, u.username, u.display_name, u.avatar_data,
               (SELECT COUNT(*) FROM likes WHERE post_id = p.id) AS likes_count,
               (SELECT COUNT(*) FROM comments WHERE post_id = p.id) AS comments_count,
               EXISTS(SELECT 1 FROM likes WHERE post_id = p.id AND user_id = ?) AS liked
        FROM posts p JOIN users u ON u.id = p.user_id
        WHERE p.user_id = ? ORDER BY p.id DESC
    """, (session["user_id"], user["id"])).fetchall()
    followers = db.execute("SELECT COUNT(*) FROM follows WHERE following_id = ?", (user["id"],)).fetchone()[0]
    following = db.execute("SELECT COUNT(*) FROM follows WHERE follower_id = ?", (user["id"],)).fetchone()[0]
    is_following = db.execute("SELECT 1 FROM follows WHERE follower_id = ? AND following_id = ?",
                              (session["user_id"], user["id"])).fetchone() is not None
    gifts = db.execute("""
        SELECT g.*, ug.serial_no, ug.created_at, u.username AS from_username
        FROM user_gifts ug JOIN gifts g ON g.id = ug.gift_id
        LEFT JOIN users u ON u.id = ug.from_id
        WHERE ug.owner_id = ? ORDER BY ug.id DESC
    """, (user["id"],)).fetchall()
    floating = gifts[:8]
    gift_catalog = db.execute("""
        SELECT g.*,
               (SELECT COUNT(*) FROM user_gifts WHERE gift_id = g.id AND serial_no > 0) AS sold
        FROM gifts g ORDER BY g.price
    """).fetchall()
    channels = db.execute("""
        SELECT c.*, (SELECT COUNT(*) FROM channel_members WHERE channel_id = c.id) AS members
        FROM channels c WHERE c.owner_id = ? ORDER BY c.id DESC
    """, (user["id"],)).fetchall()
    return render_template("profile.html", user=user, posts=posts,
                           followers=followers, following=following,
                           is_following=is_following, gifts=gifts,
                           floating=floating, gift_catalog=gift_catalog,
                           channels=channels)


@app.route("/u/<username>/follow", methods=["POST"])
@login_required
def toggle_follow(username):
    db = get_db()
    user = db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if not user:
        abort(404)
    ex = db.execute("SELECT 1 FROM follows WHERE follower_id = ? AND following_id = ?",
                    (session["user_id"], user["id"])).fetchone()
    if ex:
        db.execute("DELETE FROM follows WHERE follower_id = ? AND following_id = ?",
                   (session["user_id"], user["id"]))
    else:
        db.execute("INSERT INTO follows (follower_id, following_id) VALUES (?, ?)",
                   (session["user_id"], user["id"]))
    db.commit()
    return redirect(url_for("profile", username=username))


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    db = get_db()
    if request.method == "POST":
        new_username = request.form.get("new_username", "").strip()
        if new_username and new_username != current_user()["username"]:
            if not (3 <= len(new_username) <= 30) or not new_username.replace("_", "").isalnum():
                flash("Новый username: 3–30 символов, буквы/цифры/подчёркивание.")
                return redirect(url_for("settings"))
            exists = db.execute("SELECT id FROM users WHERE username = ? AND id != ?",
                                (new_username, session["user_id"])).fetchone()
            if exists:
                flash("Этот username уже занят.")
                return redirect(url_for("settings"))
            db.execute("UPDATE users SET username = ? WHERE id = ?", (new_username, session["user_id"]))
            db.commit()

        avatar_data = current_user()["avatar_data"]
        file = request.files.get("avatar_file")
        if file and file.filename:
            raw = file.read()
            if len(raw) <= 2 * 1024 * 1024:
                mime = file.mimetype or "image/png"
                b64 = base64.b64encode(raw).decode()
                avatar_data = f"data:{mime};base64,{b64}"

        db.execute(
            "UPDATE users SET display_name=?, bio=?, birth_date=?, work_hours=?, bg_theme=?, avatar_emoji=?, avatar_data=? WHERE id=?",
            (
                request.form.get("display_name", "").strip(),
                request.form.get("bio", "").strip(),
                request.form.get("birth_date", "").strip(),
                request.form.get("work_hours", "").strip(),
                request.form.get("bg_theme", "green"),
                request.form.get("avatar_emoji", "").strip()[:4],
                avatar_data,
                session["user_id"],
            ),
        )
        db.commit()
        flash("Профиль обновлён.")
        return redirect(url_for("profile", username=current_user()["username"]))
    return render_template("settings.html")


@app.route("/shop")
@login_required
def shop():
    db = get_db()
    gifts = db.execute("""
        SELECT g.*,
               (SELECT COUNT(*) FROM user_gifts WHERE gift_id = g.id AND serial_no > 0) AS sold
        FROM gifts g ORDER BY g.price ASC
    """).fetchall()
    owned = db.execute("SELECT gift_id, COUNT(*) AS cnt FROM user_gifts WHERE owner_id = ? GROUP BY gift_id",
                       (session["user_id"],)).fetchall()
    owned_map = {r["gift_id"]: r["cnt"] for r in owned}
    return render_template("shop.html", gifts=gifts, owned_map=owned_map)


@app.route("/shop/buy/<int:gift_id>", methods=["POST"])
@login_required
def buy_gift(gift_id):
    db = get_db()
    gift = db.execute("SELECT * FROM gifts WHERE id = ?", (gift_id,)).fetchone()
    if not gift:
        abort(404)
    me = db.execute("SELECT stars_balance FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    if me["stars_balance"] < gift["price"]:
        flash("Недостаточно звёзд.")
        return redirect(url_for("shop"))
    serial = next_serial(db, gift["id"], gift["max_supply"])
    if serial is None:
        flash(f"Лимит {gift['name']} исчерпан.")
        return redirect(url_for("shop"))
    db.execute("UPDATE users SET stars_balance = stars_balance - ? WHERE id = ?",
               (gift["price"], session["user_id"]))
    db.execute("INSERT INTO user_gifts (gift_id, owner_id, serial_no, created_at) VALUES (?, ?, ?, ?)",
               (gift_id, session["user_id"], serial, now()))
    db.execute("INSERT INTO transactions (user_id, amount, reason, created_at) VALUES (?, ?, ?, ?)",
               (session["user_id"], -gift["price"], f"buy {gift['code']}", now()))
    db.commit()
    flash(f"Куплено: {gift['name']} {gift['emoji']}")
    return redirect(url_for("shop"))


@app.route("/u/<username>/gift/<int:gift_id>", methods=["POST"])
@login_required
def send_gift(username, gift_id):
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    gift = db.execute("SELECT * FROM gifts WHERE id = ?", (gift_id,)).fetchone()
    if not target or not gift:
        abort(404)
    if target["id"] == session["user_id"]:
        flash("Себе — только через магазин.")
        return redirect(url_for("shop"))
    me = db.execute("SELECT stars_balance FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    if me["stars_balance"] < gift["price"]:
        flash("Недостаточно звёзд.")
        return redirect(url_for("profile", username=username))
    serial = next_serial(db, gift["id"], gift["max_supply"])
    if serial is None:
        flash(f"Лимит {gift['name']} исчерпан.")
        return redirect(url_for("profile", username=username))
    db.execute("UPDATE users SET stars_balance = stars_balance - ? WHERE id = ?",
               (gift["price"], session["user_id"]))
    db.execute("INSERT INTO user_gifts (gift_id, owner_id, from_id, serial_no, created_at) VALUES (?, ?, ?, ?, ?)",
               (gift_id, target["id"], session["user_id"], serial, now()))
    db.execute("INSERT INTO transactions (user_id, amount, reason, created_at) VALUES (?, ?, ?, ?)",
               (session["user_id"], -gift["price"], f"gift {gift['code']} -> @{username}", now()))

    chat = get_or_create_chat(db, session["user_id"], target["id"])
    db.execute("INSERT INTO messages (chat_id, sender_id, content, gift_id, created_at) VALUES (?, ?, ?, ?, ?)",
               (chat["id"], session["user_id"], f"Подарок: {gift['name']} {gift['emoji']}", gift_id, now()))
    db.commit()
    flash(f"Подарок отправлен @{username}: {gift['emoji']}")
    return redirect(url_for("profile", username=username))


@app.route("/transactions")
@login_required
def transactions():
    db = get_db()
    rows = db.execute("SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC LIMIT 100",
                      (session["user_id"],)).fetchall()
    return render_template("transactions.html", rows=rows)


@app.route("/chats")
@login_required
def chat_list():
    db = get_db()
    uid = session["user_id"]
    rows = db.execute("""
        SELECT c.*, CASE WHEN c.user_a = ? THEN c.user_b ELSE c.user_a END AS other_id
        FROM chats c WHERE c.user_a = ? OR c.user_b = ? ORDER BY c.id DESC
    """, (uid, uid, uid)).fetchall()
    items = []
    for r in rows:
        other = db.execute("SELECT * FROM users WHERE id = ?", (r["other_id"],)).fetchone()
        last = db.execute("SELECT * FROM messages WHERE chat_id = ? ORDER BY id DESC LIMIT 1",
                          (r["id"],)).fetchone()
        items.append({"chat": r, "other": other, "last": last})
    return render_template("chat_list.html", items=items)


@app.route("/chats/with/<username>")
@login_required
def chat_with(username):
    db = get_db()
    other = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if not other or other["id"] == session["user_id"]:
        abort(404)
    chat = get_or_create_chat(db, session["user_id"], other["id"])
    messages = db.execute("""
        SELECT m.*, u.username, g.emoji AS gift_emoji, g.name AS gift_name,
               g.bg_style AS gift_bg, g.model AS gift_model, g.pattern AS gift_pattern
        FROM messages m JOIN users u ON u.id = m.sender_id
        LEFT JOIN gifts g ON g.id = m.gift_id
        WHERE m.chat_id = ? ORDER BY m.id ASC
    """, (chat["id"],)).fetchall()
    return render_template("chat.html", other=other, messages=messages, chat=chat)


@app.route("/chats/<int:chat_id>/send", methods=["POST"])
@login_required
def send_message(chat_id):
    db = get_db()
    chat = db.execute("SELECT * FROM chats WHERE id = ?", (chat_id,)).fetchone()
    if not chat or session["user_id"] not in (chat["user_a"], chat["user_b"]):
        abort(404)
    content = request.form.get("content", "").strip()
    if content:
        db.execute("INSERT INTO messages (chat_id, sender_id, content, created_at) VALUES (?, ?, ?, ?)",
                   (chat_id, session["user_id"], content, now()))
        db.commit()
    other_id = chat["user_b"] if chat["user_a"] == session["user_id"] else chat["user_a"]
    other = db.execute("SELECT * FROM users WHERE id = ?", (other_id,)).fetchone()
    if other and other["username"] == BOT_USERNAME:
        bot_reply(db, chat_id, other["id"], content)
    if other:
        return redirect(url_for("chat_with", username=other["username"]))
    return redirect(url_for("chat_list"))


# ---------- Каналы ----------

@app.route("/channels")
@login_required
def channels():
    db = get_db()
    uid = session["user_id"]
    all_channels = db.execute("""
        SELECT c.*, u.username AS owner_username,
               (SELECT COUNT(*) FROM channel_members WHERE channel_id = c.id) AS members,
               EXISTS(SELECT 1 FROM channel_members WHERE channel_id = c.id AND user_id = ?) AS joined
        FROM channels c JOIN users u ON u.id = c.owner_id
        ORDER BY c.id DESC
    """, (uid,)).fetchall()
    my_channels = db.execute("""
        SELECT c.*, (SELECT COUNT(*) FROM channel_members WHERE channel_id = c.id) AS members
        FROM channels c WHERE c.owner_id = ? ORDER BY c.id DESC
    """, (uid,)).fetchall()
    return render_template("channels.html", all_channels=all_channels, my_channels=my_channels)


@app.route("/channels/create", methods=["GET", "POST"])
@login_required
def create_channel():
    if request.method == "POST":
        name = request.form.get("name", "").strip().lstrip("@")
        title = request.form.get("title", "").strip()
        desc = request.form.get("description", "").strip()
        if not (3 <= len(name) <= 32) or not name.replace("_", "").isalnum():
            flash("Имя канала: 3–32 символа, буквы/цифры/подчёркивание.")
            return redirect(url_for("create_channel"))
        if not title:
            flash("Название канала обязательно.")
            return redirect(url_for("create_channel"))
        db = get_db()
        try:
            cur = db.execute(
                "INSERT INTO channels (owner_id, name, title, description, created_at) VALUES (?, ?, ?, ?, ?)",
                (session["user_id"], name, title, desc, now()),
            )
            cid = cur.lastrowid
            db.execute("INSERT INTO channel_members (channel_id, user_id, created_at) VALUES (?, ?, ?)",
                       (cid, session["user_id"], now()))
            db.commit()
            flash("Канал создан.")
            return redirect(url_for("channel_view", name=name))
        except sqlite3.IntegrityError:
            flash("Имя канала уже занято.")
            return redirect(url_for("create_channel"))
    return render_template("channel_create.html")


@app.route("/c/<name>")
@login_required
def channel_view(name):
    db = get_db()
    ch = db.execute("""
        SELECT c.*, u.username AS owner_username, u.avatar_data AS owner_avatar
        FROM channels c JOIN users u ON u.id = c.owner_id
        WHERE c.name = ?
    """, (name,)).fetchone()
    if not ch:
        abort(404)
    posts = db.execute("""
        SELECT p.*, u.username, u.display_name, u.avatar_data
        FROM channel_posts p JOIN users u ON u.id = p.user_id
        WHERE p.channel_id = ? ORDER BY p.id DESC
    """, (ch["id"],)).fetchall()
    members = db.execute("SELECT COUNT(*) FROM channel_members WHERE channel_id = ?", (ch["id"],)).fetchone()[0]
    joined = db.execute("SELECT 1 FROM channel_members WHERE channel_id = ? AND user_id = ?",
                        (ch["id"], session["user_id"])).fetchone() is not None
    return render_template("channel.html", ch=ch, posts=posts, members=members, joined=joined)


@app.route("/c/<name>/join", methods=["POST"])
@login_required
def channel_join(name):
    db = get_db()
    ch = db.execute("SELECT * FROM channels WHERE name = ?", (name,)).fetchone()
    if not ch:
        abort(404)
    ex = db.execute("SELECT 1 FROM channel_members WHERE channel_id = ? AND user_id = ?",
                    (ch["id"], session["user_id"])).fetchone()
    if ex:
        db.execute("DELETE FROM channel_members WHERE channel_id = ? AND user_id = ?",
                   (ch["id"], session["user_id"]))
    else:
        db.execute("INSERT INTO channel_members (channel_id, user_id, created_at) VALUES (?, ?, ?)",
                   (ch["id"], session["user_id"], now()))
    db.commit()
    return redirect(url_for("channel_view", name=name))


@app.route("/c/<name>/post", methods=["POST"])
@login_required
def channel_post(name):
    db = get_db()
    ch = db.execute("SELECT * FROM channels WHERE name = ?", (name,)).fetchone()
    if not ch:
        abort(404)
    if ch["owner_id"] != session["user_id"] and not current_user()["is_admin"]:
        abort(403)
    content = request.form.get("content", "").strip()
    if content:
        db.execute("INSERT INTO channel_posts (channel_id, user_id, content, created_at) VALUES (?, ?, ?, ?)",
                   (ch["id"], session["user_id"], content, now()))
        db.commit()
    return redirect(url_for("channel_view", name=name))


@app.route("/c/<name>/delete", methods=["POST"])
@login_required
def channel_delete(name):
    db = get_db()
    ch = db.execute("SELECT * FROM channels WHERE name = ?", (name,)).fetchone()
    if not ch:
        abort(404)
    if ch["owner_id"] != session["user_id"] and not current_user()["is_admin"]:
        abort(403)
    db.execute("DELETE FROM channels WHERE id = ?", (ch["id"],))
    db.commit()
    flash("Канал удалён.")
    return redirect(url_for("channels"))


@app.route("/admin/channels")
@admin_required
def admin_channels():
    db = get_db()
    channels = db.execute("""
        SELECT c.*, u.username AS owner_username,
               (SELECT COUNT(*) FROM channel_members WHERE channel_id = c.id) AS members,
               (SELECT COUNT(*) FROM channel_posts WHERE channel_id = c.id) AS posts
        FROM channels c JOIN users u ON u.id = c.owner_id
        ORDER BY c.id DESC
    """).fetchall()
    return render_template("admin_channels.html", channels=channels)


@app.route("/admin/channels/<int:cid>/delete", methods=["POST"])
@admin_required
def admin_channel_delete(cid):
    db = get_db()
    db.execute("DELETE FROM channels WHERE id = ?", (cid,))
    db.commit()
    flash("Канал удалён админом.")
    return redirect(url_for("admin_channels"))


@app.route("/admin")
@admin_required
def admin_panel():
    db = get_db()
    users = db.execute("SELECT * FROM users ORDER BY id ASC").fetchall()
    return render_template("admin.html", users=users)


@app.route("/admin/give", methods=["POST"])
@admin_required
def admin_give():
    db = get_db()
    username = request.form.get("username", "").strip()
    try:
        amount = int(request.form.get("amount", "0"))
    except ValueError:
        flash("Сумма должна быть числом.")
        return redirect(url_for("admin_panel"))
    user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if not user:
        flash("Пользователь не найден.")
        return redirect(url_for("admin_panel"))
    add_stars(db, user["id"], amount, "admin grant")
    db.commit()
    flash(f"@{username}: {'+' if amount > 0 else ''}{amount} ⭐")
    return redirect(url_for("admin_panel"))


@app.route("/manifest.json")
def manifest():
    return {
        "name": "STARS",
        "short_name": "STARS",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#0e0e16",
        "theme_color": "#0e0e16",
        "icons": [],
    }, 200, {"Content-Type": "application/manifest+json"}


@app.route("/sw.js")
def sw():
    js = "self.addEventListener('install',()=>self.skipWaiting());self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));"
    return js, 200, {"Content-Type": "application/javascript"}


try:
    init_db()
except Exception as e:
    print("init_db error:", e)


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=False, host="0.0.0.0", port=port)
