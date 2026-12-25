import os
import sys
import base64
import sqlite3
from datetime import datetime, timedelta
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
app.permanent_session_lifetime = timedelta(days=30)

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
CREATE TABLE IF NOT EXISTS login_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    username TEXT NOT NULL,
    action TEXT NOT NULL,
    ip TEXT DEFAULT '',
    user_agent TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
"""

GIFTS = [
    ("heart",    "Сердечко",    "❤️", 15,    "common",    "Heart",    "Glow",    "red",    "Тёплое сердечко для близких", 0),
    ("duck",     "Утка",        "🦆", 25,    "common",    "Duck",     "Stars",   "black",  "Резиновая утка-талисман", 0),
    ("rose",     "Роза",        "🌹", 35,    "common",    "Rose",     "Neon",    "pink",   "Красная роза с неоновой подсветкой", 0),
    ("bear",     "Мишка",       "🐻", 40,    "common",    "Bear",     "Honey",   "brown",  "Плюшевый мишка-друг", 0),
    ("cake",     "Тортик",      "🎂", 50,    "common",    "Cake",     "Candle",  "yellow", "Праздничный торт со свечой", 0),
    ("tree",     "Ёлка",        "🎄", 60,    "rare",      "Tree",     "Snow",    "green",  "Новогодняя ёлка с гирляндами", 0),
    ("fire",     "Огонь",       "🔥", 80,    "rare",      "Flame",    "Sparks",  "red",    "Пламя с искрами", 0),
    ("star",     "Звезда",      "⭐", 100,   "rare",      "Star",     "Prism",   "blue",   "Сияющая звезда", 0),
    ("moon",     "Луна",        "🌙", 120,   "rare",      "Moon",     "Crater",  "purple", "Лунный серп с кратерами", 0),
    ("sun",      "Солнце",      "☀️", 140,   "epic",      "Sun",      "Rays",    "orange", "Солнце с лучами", 0),
    ("crown",    "Корона",      "👑", 150,   "epic",      "Crown",    "Royal",   "gold",   "Королевская корона", 0),
    ("diamond",  "Алмаз",       "💎", 500,   "epic",      "Diamond",  "Prism",   "cyan",   "Огранённый алмаз", 111),
    ("rocket",   "Ракета",      "🚀", 600,   "epic",      "Rocket",   "Flame",   "black",  "Космическая ракета", 77),
    ("trophy",   "Кубок",       "🏆", 800,   "legendary", "Trophy",   "Gold",    "gold",   "Кубок победителя", 50),
    ("ring",     "Кольцо",      "💍", 900,   "legendary", "Ring",     "Shine",   "silver", "Кольцо с бриллиантом", 33),
    ("unicorn",  "Единорог",    "🦄", 1200,  "legendary", "Unicorn",  "Rainbow", "pink",   "Волшебный единорог", 11),
    ("phoenix",  "Феникс",      "🔥", 1500,  "legendary", "Phoenix",  "Ember",   "red",    "Огненный феникс", 5),
    ("galaxy",   "Галактика",   "🌌", 2000,  "legendary", "Galaxy",   "Nebula",  "black",  "Целая галактика в подарок", 3),
    ("nebula",   "Туманность",  "🌠", 2500,  "legendary", "Nebula",   "Stars",   "purple", "Космическая туманность", 10),
    ("comet",    "Комета",      "☄️", 2800,  "legendary", "Comet",    "Tail",    "cyan",   "Летящая комета", 8),
    ("supernova","Сверхновая",  "💥", 3200,  "legendary", "Supernova","Burst",   "orange", "Взрыв сверхновой", 5),
    ("blackhole","Чёрная дыра", "🕳️", 3500,  "legendary", "Blackhole","Vortex",  "black",  "Затягивающая чёрная дыра", 4),
    ("aurora",   "Аврора",      "🌌", 3000,  "legendary", "Aurora",   "Waves",   "green",  "Северное сияние", 6),
    ("meteor",   "Метеорит",    "☄️", 2400,  "legendary", "Meteor",   "Crater",  "brown",  "Пылающий метеорит", 9),
]

LIMITED_CODES = {
    "diamond", "rocket", "trophy", "ring", "unicorn",
    "phoenix", "galaxy", "nebula", "comet", "supernova",
    "blackhole", "aurora", "meteor",
}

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

BG_PATTERNS = {
    "black":  "repeating-linear-gradient(45deg, rgba(255,255,255,.04) 0 6px, transparent 6px 14px)",
    "red":    "repeating-linear-gradient(135deg, rgba(255,255,255,.07) 0 8px, transparent 8px 18px)",
    "green":  "radial-gradient(circle at 20% 20%, rgba(255,255,255,.12) 0 3px, transparent 4px), radial-gradient(circle at 70% 60%, rgba(255,255,255,.1) 0 2px, transparent 3px)",
    "pink":   "repeating-linear-gradient(90deg, rgba(255,255,255,.08) 0 2px, transparent 2px 12px)",
    "purple": "radial-gradient(circle at 30% 30%, rgba(255,255,255,.14) 0 2px, transparent 3px), radial-gradient(circle at 80% 70%, rgba(255,255,255,.12) 0 2px, transparent 3px)",
    "blue":   "linear-gradient(45deg, rgba(255,255,255,.06) 25%, transparent 25% 75%, rgba(255,255,255,.06) 75%)",
    "gold":   "repeating-linear-gradient(45deg, rgba(255,235,150,.1) 0 5px, transparent 5px 15px)",
    "silver": "repeating-linear-gradient(90deg, rgba(255,255,255,.08) 0 4px, transparent 4px 16px)",
    "brown":  "repeating-linear-gradient(0deg, rgba(255,255,255,.05) 0 6px, transparent 6px 16px)",
    "yellow": "radial-gradient(circle at 25% 25%, rgba(255,255,255,.15) 0 3px, transparent 4px), radial-gradient(circle at 75% 75%, rgba(255,255,255,.12) 0 3px, transparent 4px)",
    "orange": "repeating-linear-gradient(135deg, rgba(255,255,255,.08) 0 6px, transparent 6px 14px)",
    "cyan":   "linear-gradient(135deg, rgba(255,255,255,.08) 25%, transparent 25% 75%, rgba(255,255,255,.08) 75%)",
}

GIFT_SVGS = {
    "heart": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g1" cx="35%" cy="30%"><stop offset="0%" stop-color="#ff8aa8"/><stop offset="60%" stop-color="#e0345e"/><stop offset="100%" stop-color="#7a0f2a"/></radialGradient></defs><path d="M50 84 C20 62 10 44 14 30 C18 16 34 12 50 28 C66 12 82 16 86 30 C90 44 80 62 50 84Z" fill="url(#g1)" stroke="#ffd0dc" stroke-width="3"/><ellipse cx="34" cy="30" rx="8" ry="5" fill="#fff" opacity=".55"/></svg>',
    "duck": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffe066"/><stop offset="100%" stop-color="#e0a800"/></linearGradient></defs><ellipse cx="50" cy="68" rx="30" ry="20" fill="url(#g2)" stroke="#b8860b" stroke-width="3"/><circle cx="66" cy="40" r="16" fill="url(#g2)" stroke="#b8860b" stroke-width="3"/><path d="M80 40 L94 44 L80 48Z" fill="#ff7a00"/><circle cx="70" cy="36" r="2.5" fill="#222"/></svg>',
    "rose": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g3" cx="40%" cy="30%"><stop offset="0%" stop-color="#ff7aa8"/><stop offset="100%" stop-color="#8a0f3c"/></radialGradient></defs><path d="M50 78 C48 62 48 50 50 40" stroke="#2f8a3f" stroke-width="6" fill="none"/><path d="M50 60 C38 56 32 60 28 66" stroke="#2f8a3f" stroke-width="5" fill="none"/><circle cx="50" cy="34" r="20" fill="url(#g3)" stroke="#ffd0dc" stroke-width="2"/><path d="M40 30 C46 24 56 24 62 30 C56 36 44 36 40 30Z" fill="#ffd0dc" opacity=".5"/></svg>',
    "bear": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g4" cx="40%" cy="30%"><stop offset="0%" stop-color="#c98a4a"/><stop offset="100%" stop-color="#6a3a14"/></radialGradient></defs><circle cx="28" cy="30" r="12" fill="url(#g4)"/><circle cx="72" cy="30" r="12" fill="url(#g4)"/><circle cx="50" cy="52" r="28" fill="url(#g4)" stroke="#4a260c" stroke-width="3"/><ellipse cx="50" cy="60" rx="12" ry="9" fill="#e8c39a"/><circle cx="40" cy="46" r="3.5" fill="#222"/><circle cx="60" cy="46" r="3.5" fill="#222"/><ellipse cx="50" cy="56" rx="4" ry="3" fill="#222"/></svg>',
    "cake": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g5" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffe6ef"/><stop offset="100%" stop-color="#ff8ab0"/></linearGradient></defs><rect x="22" y="52" width="56" height="28" rx="8" fill="url(#g5)" stroke="#c9527a" stroke-width="3"/><rect x="22" y="44" width="56" height="12" rx="6" fill="#fff6fa" stroke="#c9527a" stroke-width="2"/><rect x="46" y="24" width="8" height="20" rx="4" fill="#ffcf4a"/><ellipse cx="50" cy="20" rx="4" ry="6" fill="#ff9d2e"/><circle cx="34" cy="60" r="3" fill="#e0345e"/><circle cx="50" cy="64" r="3" fill="#e0345e"/><circle cx="66" cy="60" r="3" fill="#e0345e"/></svg>',
    "tree": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g6" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#4fd06a"/><stop offset="100%" stop-color="#0f5a24"/></linearGradient></defs><rect x="46" y="74" width="8" height="16" fill="#6a3a14"/><path d="M50 14 L70 44 L60 44 L76 68 L24 68 L40 44 L30 44Z" fill="url(#g6)" stroke="#0a3a16" stroke-width="3"/><circle cx="50" cy="18" r="4" fill="#ffd54a"/><circle cx="38" cy="46" r="2.5" fill="#ff5a5a"/><circle cx="62" cy="58" r="2.5" fill="#5ad0ff"/></svg>',
    "fire": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g7" cx="50%" cy="70%"><stop offset="0%" stop-color="#fff2a8"/><stop offset="45%" stop-color="#ff9d2e"/><stop offset="100%" stop-color="#c92a0f"/></radialGradient></defs><path d="M50 12 C62 32 76 42 70 62 C66 78 58 86 50 88 C42 86 34 78 30 62 C24 42 38 32 50 12Z" fill="url(#g7)" stroke="#ffd0a0" stroke-width="2"/><path d="M50 40 C56 50 60 58 58 68 C56 76 53 80 50 82 C47 80 44 76 42 68 C40 58 44 50 50 40Z" fill="#fff6c8" opacity=".85"/></svg>',
    "star": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g8" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#fff6a8"/><stop offset="100%" stop-color="#f0a800"/></linearGradient></defs><path d="M50 12 L61 38 L89 41 L68 60 L75 88 L50 73 L25 88 L32 60 L11 41 L39 38Z" fill="url(#g8)" stroke="#b87a00" stroke-width="3"/><circle cx="50" cy="50" r="4" fill="#fff" opacity=".7"/></svg>',
    "moon": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g9" cx="40%" cy="35%"><stop offset="0%" stop-color="#f6f0ff"/><stop offset="100%" stop-color="#8a7ab8"/></radialGradient></defs><path d="M62 14 A38 38 0 1 0 86 66 A30 30 0 1 1 62 14Z" fill="url(#g9)" stroke="#c8b8ff" stroke-width="3"/><circle cx="34" cy="46" r="4" fill="#c0b0e8" opacity=".6"/><circle cx="44" cy="64" r="3" fill="#c0b0e8" opacity=".6"/></svg>',
    "sun": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g10" cx="50%" cy="50%"><stop offset="0%" stop-color="#fff6a8"/><stop offset="100%" stop-color="#ff8a00"/></radialGradient></defs><g stroke="#ffcf4a" stroke-width="4" stroke-linecap="round"><line x1="50" y1="6" x2="50" y2="20"/><line x1="50" y1="80" x2="50" y2="94"/><line x1="6" y1="50" x2="20" y2="50"/><line x1="80" y1="50" x2="94" y2="50"/><line x1="19" y1="19" x2="29" y2="29"/><line x1="71" y1="71" x2="81" y2="81"/><line x1="81" y1="19" x2="71" y2="29"/><line x1="29" y1="71" x2="19" y2="81"/></g><circle cx="50" cy="50" r="22" fill="url(#g10)" stroke="#c95a00" stroke-width="3"/><circle cx="42" cy="46" r="3" fill="#7a3a00"/><circle cx="58" cy="46" r="3" fill="#7a3a00"/><path d="M42 58 Q50 64 58 58" stroke="#7a3a00" stroke-width="2.5" fill="none"/></svg>',
    "crown": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g11" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffe680"/><stop offset="100%" stop-color="#c98a00"/></linearGradient></defs><path d="M18 70 L24 30 L40 50 L50 20 L60 50 L76 30 L82 70Z" fill="url(#g11)" stroke="#8a5a00" stroke-width="3"/><rect x="18" y="70" width="64" height="10" rx="4" fill="#e0a800" stroke="#8a5a00" stroke-width="2"/><circle cx="50" cy="20" r="4" fill="#ff4a6a"/><circle cx="24" cy="30" r="3" fill="#4aa3ff"/><circle cx="76" cy="30" r="3" fill="#4aa3ff"/></svg>',
    "diamond": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g12" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#d8fbff"/><stop offset="50%" stop-color="#6ad8ff"/><stop offset="100%" stop-color="#1a6ab8"/></linearGradient></defs><path d="M30 24 L70 24 L88 44 L50 86 L12 44Z" fill="url(#g12)" stroke="#e8fbff" stroke-width="3"/><path d="M30 24 L50 44 L70 24" stroke="#fff" stroke-width="2" fill="none" opacity=".7"/><path d="M12 44 L88 44" stroke="#fff" stroke-width="2" opacity=".5"/><path d="M50 44 L50 86" stroke="#fff" stroke-width="2" opacity=".4"/></svg>',
    "rocket": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g13" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#f0f4ff"/><stop offset="100%" stop-color="#8a9ac8"/></linearGradient></defs><path d="M50 10 C64 26 68 44 64 62 L36 62 C32 44 36 26 50 10Z" fill="url(#g13)" stroke="#4a5a8a" stroke-width="3"/><circle cx="50" cy="36" r="8" fill="#5ad0ff" stroke="#2a6a9a" stroke-width="2"/><path d="M36 54 L22 70 L36 68Z" fill="#e0345e"/><path d="M64 54 L78 70 L64 68Z" fill="#e0345e"/><path d="M44 64 Q50 90 56 64Z" fill="#ffb03a"/></svg>',
    "trophy": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g14" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#fff0a8"/><stop offset="100%" stop-color="#c98a00"/></linearGradient></defs><path d="M30 18 H70 V44 C70 58 60 66 50 68 C40 66 30 58 30 44Z" fill="url(#g14)" stroke="#8a5a00" stroke-width="3"/><path d="M30 24 H16 C16 40 24 46 32 46" stroke="#c98a00" stroke-width="5" fill="none"/><path d="M70 24 H84 C84 40 76 46 68 46" stroke="#c98a00" stroke-width="5" fill="none"/><rect x="44" y="68" width="12" height="14" fill="#c98a00"/><rect x="32" y="82" width="36" height="8" rx="3" fill="#8a5a00"/></svg>',
    "ring": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g15" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#f4f6ff"/><stop offset="100%" stop-color="#8a94b8"/></linearGradient></defs><ellipse cx="50" cy="64" rx="26" ry="18" fill="none" stroke="url(#g15)" stroke-width="8"/><path d="M40 36 L50 18 L60 36 L50 44Z" fill="#9ae8ff" stroke="#4ab0e0" stroke-width="3"/><circle cx="50" cy="30" r="3" fill="#fff" opacity=".8"/></svg>',
    "unicorn": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g16" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#ffd0f0"/><stop offset="50%" stop-color="#c8a8ff"/><stop offset="100%" stop-color="#8ae8ff"/></linearGradient></defs><path d="M34 74 C26 60 30 44 44 36 L58 28 L54 42 C66 44 74 54 72 66 C70 76 58 82 46 80Z" fill="url(#g16)" stroke="#6a5a9a" stroke-width="3"/><path d="M58 28 L70 12 L64 30Z" fill="#ffd54a" stroke="#c98a00" stroke-width="2"/><circle cx="62" cy="46" r="2.5" fill="#222"/></svg>',
    "phoenix": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g17" cx="50%" cy="50%"><stop offset="0%" stop-color="#fff0a8"/><stop offset="50%" stop-color="#ff7a2e"/><stop offset="100%" stop-color="#a81a0a"/></radialGradient></defs><path d="M50 14 C64 28 78 34 84 52 C74 48 66 50 60 58 C68 66 68 78 58 86 C56 74 52 70 50 70 C48 70 44 74 42 86 C32 78 32 66 40 58 C34 50 26 48 16 52 C22 34 36 28 50 14Z" fill="url(#g17)" stroke="#ffd0a0" stroke-width="2"/><circle cx="50" cy="46" r="6" fill="#fff6c8" opacity=".8"/></svg>',
    "galaxy": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g18" cx="50%" cy="50%"><stop offset="0%" stop-color="#fff"/><stop offset="35%" stop-color="#b88aff"/><stop offset="100%" stop-color="#1a0a4a"/></radialGradient></defs><circle cx="50" cy="50" r="38" fill="url(#g18)" stroke="#8a6aff" stroke-width="2"/><path d="M50 50 C36 44 28 52 30 60 C32 68 44 70 50 64 C58 56 66 50 62 42 C58 34 46 34 42 40" stroke="#fff" stroke-width="2.5" fill="none" opacity=".8"/><circle cx="24" cy="26" r="1.5" fill="#fff"/><circle cx="78" cy="30" r="1.5" fill="#fff"/><circle cx="72" cy="76" r="1.5" fill="#fff"/></svg>',
    "nebula": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g19" cx="50%" cy="50%"><stop offset="0%" stop-color="#fff"/><stop offset="35%" stop-color="#d08aff"/><stop offset="100%" stop-color="#2a0a6a"/></radialGradient></defs><circle cx="50" cy="50" r="40" fill="url(#g19)" opacity=".9"/><circle cx="30" cy="30" r="2" fill="#fff"/><circle cx="70" cy="40" r="1.5" fill="#fff"/><circle cx="60" cy="70" r="2" fill="#fff"/><circle cx="40" cy="65" r="1" fill="#fff"/></svg>',
    "comet": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g20" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fff"/><stop offset="60%" stop-color="#6ad8ff"/><stop offset="100%" stop-color="#1a4a8a"/></linearGradient></defs><path d="M70 20 C84 34 80 58 58 78 C46 88 34 82 32 72 C28 60 40 50 50 40 C60 30 64 24 70 20Z" fill="url(#g20)" stroke="#bfeaff" stroke-width="3"/><path d="M70 20 L90 10" stroke="#fff" stroke-width="3"/><circle cx="62" cy="36" r="4" fill="#fff" opacity=".9"/></svg>',
    "supernova": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g21" cx="50%" cy="50%"><stop offset="0%" stop-color="#fff6a8"/><stop offset="50%" stop-color="#ff7a2e"/><stop offset="100%" stop-color="#a81a0a"/></radialGradient></defs><path d="M50 10 L56 40 L86 26 L64 50 L90 70 L58 60 L50 90 L42 60 L10 70 L36 50 L14 26 L44 40Z" fill="url(#g21)" stroke="#ffd0a0" stroke-width="2"/><circle cx="50" cy="50" r="10" fill="#fff" opacity=".8"/></svg>',
    "blackhole": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g22" cx="50%" cy="50%"><stop offset="0%" stop-color="#000"/><stop offset="55%" stop-color="#3a0a6a"/><stop offset="100%" stop-color="#8a4aff"/></radialGradient></defs><circle cx="50" cy="50" r="38" fill="url(#g22)" stroke="#c0a0ff" stroke-width="3"/><circle cx="50" cy="50" r="18" fill="#000"/><circle cx="50" cy="50" r="28" fill="none" stroke="#fff" stroke-width="2" opacity=".6"/></svg>',
    "aurora": '<svg viewBox="0 0 100 100"><defs><linearGradient id="g23" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#8affd0"/><stop offset="50%" stop-color="#5ab8ff"/><stop offset="100%" stop-color="#8a5aff"/></linearGradient></defs><path d="M10 70 C30 20 50 80 70 30 C80 10 90 60 90 70 L90 90 L10 90Z" fill="url(#g23)" opacity=".9" stroke="#e0f0ff" stroke-width="2"/><circle cx="30" cy="30" r="1.5" fill="#fff"/><circle cx="70" cy="20" r="1.5" fill="#fff"/></svg>',
    "meteor": '<svg viewBox="0 0 100 100"><defs><radialGradient id="g24" cx="50%" cy="50%"><stop offset="0%" stop-color="#ffd08a"/><stop offset="60%" stop-color="#a84a0a"/><stop offset="100%" stop-color="#3a1a05"/></radialGradient></defs><circle cx="50" cy="52" r="26" fill="url(#g24)" stroke="#ffe0a0" stroke-width="3"/><path d="M74 26 L94 12" stroke="#ffb03a" stroke-width="4" stroke-linecap="round"/><circle cx="40" cy="44" r="4" fill="#3a1a05" opacity=".6"/><circle cx="58" cy="60" r="5" fill="#3a1a05" opacity=".6"/></svg>',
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

    add_col("users", "display_name", "ALTER TABLE users ADD COLUMN display_name TEXT DEFAULT ''")
    add_col("users", "bio", "ALTER TABLE users ADD COLUMN bio TEXT DEFAULT ''")
    add_col("users", "phone", "ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")
    add_col("users", "birth_date", "ALTER TABLE users ADD COLUMN birth_date TEXT DEFAULT ''")
    add_col("users", "work_hours", "ALTER TABLE users ADD COLUMN work_hours TEXT DEFAULT ''")
    add_col("users", "bg_theme", "ALTER TABLE users ADD COLUMN bg_theme TEXT DEFAULT 'green'")
    add_col("users", "avatar_emoji", "ALTER TABLE users ADD COLUMN avatar_emoji TEXT DEFAULT ''")
    add_col("users", "avatar_data", "ALTER TABLE users ADD COLUMN avatar_data TEXT DEFAULT ''")
    add_col("users", "last_seen", "ALTER TABLE users ADD COLUMN last_seen TEXT DEFAULT ''")
    add_col("gifts", "model", "ALTER TABLE gifts ADD COLUMN model TEXT DEFAULT ''")
    add_col("gifts", "pattern", "ALTER TABLE gifts ADD COLUMN pattern TEXT DEFAULT ''")
    add_col("gifts", "bg_style", "ALTER TABLE gifts ADD COLUMN bg_style TEXT DEFAULT ''")
    add_col("gifts", "description", "ALTER TABLE gifts ADD COLUMN description TEXT DEFAULT ''")
    add_col("gifts", "max_supply", "ALTER TABLE gifts ADD COLUMN max_supply INTEGER NOT NULL DEFAULT 0")
    add_col("user_gifts", "serial_no", "ALTER TABLE user_gifts ADD COLUMN serial_no INTEGER NOT NULL DEFAULT 0")
    add_col("messages", "gift_id", "ALTER TABLE messages ADD COLUMN gift_id INTEGER")
    add_col("channels", "description", "ALTER TABLE channels ADD COLUMN description TEXT DEFAULT ''")
    add_col("channels", "created_at", "ALTER TABLE channels ADD COLUMN created_at TEXT DEFAULT ''")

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
             "Roma Shpakov #FLINRP", "@Bydy02 Manager, write to him", "+7 (999) 000-00-00", 1000000, now()),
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
    db = get_db()
    u = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if u:
        last = u["last_seen"] or ""
        try:
            dt = datetime.strptime(last, "%Y-%m-%d %H:%M:%S")
            need_update = (datetime.now() - dt).total_seconds() > 60
        except ValueError:
            need_update = True
        if need_update:
            db.execute("UPDATE users SET last_seen = ? WHERE id = ?", (now(), uid))
            db.commit()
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


def log_auth(db, user_id, username, action):
    try:
        db.execute(
            "INSERT INTO login_logs (user_id, username, action, ip, user_agent, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, username, action,
             request.remote_addr or "",
             (request.headers.get("User-Agent") or "")[:200],
             now()),
        )
        db.commit()
    except Exception:
        db.rollback()


@app.context_processor
def inject_user():
    return {
        "me": current_user(),
        "BG_STYLES": BG_STYLES,
        "BG_PATTERNS": BG_PATTERNS,
        "GIFT_SVGS": GIFT_SVGS,
        "LIMITED_CODES": LIMITED_CODES,
    }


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
    q = (request.args.get("q") or "").strip().lstrip("@")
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
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        phone = (request.form.get("phone") or "").strip()
        if not (3 <= len(username) <= 30) or not username.replace("_", "").isalnum():
            flash("Имя: 3–30 символов, буквы/цифры/подчёркивание.")
            return redirect(url_for("register"))
        if len(password) < 6:
            flash("Пароль минимум 6 символов.")
            return redirect(url_for("register"))
        if not phone:
            flash("Укажи номер телефона.")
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
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session.permanent = True
            log_auth(db, user["id"], user["username"], "login")
            return redirect(url_for("feed"))
        log_auth(db, None, username, "login_failed")
        flash("Неверный логин или пароль.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    db = get_db()
    uid = session.get("user_id")
    if uid:
        u = db.execute("SELECT username FROM users WHERE id = ?", (uid,)).fetchone()
        if u:
            log_auth(db, uid, u["username"], "logout")
    session.clear()
    return redirect(url_for("login"))


@app.route("/auth/logs")
@admin_required
def auth_logs():
    db = get_db()
    rows = db.execute("SELECT * FROM login_logs ORDER BY id DESC LIMIT 200").fetchall()
    return render_template("auth_logs.html", rows=rows)


@app.route("/post", methods=["POST"])
@login_required
def create_post():
    content = (request.form.get("content") or "").strip()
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
        content = (request.form.get("content") or "").strip()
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
    me_row = current_user()

    if request.method == "POST":
        new_username = (request.form.get("new_username") or "").strip()
        if new_username and new_username != me_row["username"]:
            if not (3 <= len(new_username) <= 30) or not new_username.replace("_", "").isalnum():
                flash("Новый username: 3–30 символов, буквы/цифры/подчёркивание.")
                return redirect(url_for("settings"))
            exists = db.execute("SELECT id FROM users WHERE username = ? AND id != ?",
                                (new_username, session["user_id"])).fetchone()
            if exists:
                flash("Этот username уже занят.")
                return redirect(url_for("settings"))
            db.execute("UPDATE users SET username = ? WHERE id = ?",
                       (new_username, session["user_id"]))
            db.commit()

        phone = me_row["phone"] or ""
        if me_row["is_admin"]:
            new_phone = (request.form.get("phone") or "").strip()
            if new_phone:
                phone = new_phone
        elif not phone:
            new_phone = (request.form.get("phone") or "").strip()
            if new_phone:
                phone = new_phone

        avatar_data = me_row["avatar_data"] or ""
        file = request.files.get("avatar_file")
        if file and file.filename:
            raw = file.read()
            if len(raw) <= 2 * 1024 * 1024:
                mime = file.mimetype or "image/png"
                b64 = base64.b64encode(raw).decode()
                avatar_data = f"data:{mime};base64,{b64}"

        display_name = (request.form.get("display_name") or "").strip()
        bio = (request.form.get("bio") or "").strip()
        birth_date = (request.form.get("birth_date") or "").strip()
        work_hours = (request.form.get("work_hours") or "").strip()
        bg_theme = (request.form.get("bg_theme") or "green").strip()
        avatar_emoji = (request.form.get("avatar_emoji") or "").strip()[:8]

        try:
            db.execute(
                "UPDATE users SET display_name=?, bio=?, phone=?, birth_date=?, work_hours=?, "
                "bg_theme=?, avatar_emoji=?, avatar_data=? WHERE id=?",
                (display_name, bio, phone, birth_date, work_hours, bg_theme,
                 avatar_emoji, avatar_data, session["user_id"]),
            )
            db.commit()
            flash("Профиль обновлён.")
        except Exception as e:
            db.rollback()
            flash(f"Ошибка сохранения: {e}")

        g.pop("db", None)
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
               g.bg_style AS gift_bg, g.model AS gift_model, g.pattern AS gift_pattern,
               g.code AS gift_code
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
    content = (request.form.get("content") or "").strip()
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
        name = (request.form.get("name") or "").strip().lstrip("@").lower()
        title = (request.form.get("title") or "").strip()
        desc = (request.form.get("description") or "").strip()

        if not (3 <= len(name) <= 32):
            flash("Имя канала: 3–32 символа.")
            return redirect(url_for("create_channel"))
        if not name.replace("_", "").isalnum() or not name.isascii():
            flash("Имя канала: только латиница, цифры и подчёркивание.")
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
            db.rollback()
            flash("Имя канала уже занято.")
            return redirect(url_for("create_channel"))
        except Exception as e:
            db.rollback()
            flash(f"Ошибка создания канала: {e}")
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
    can_post = (ch["owner_id"] == session["user_id"]) or (current_user()["is_admin"] == 1)
    return render_template("channel.html", ch=ch, posts=posts, members=members, joined=joined, can_post=can_post)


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
    content = (request.form.get("content") or "").strip()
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
    username = (request.form.get("username") or "").strip()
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
