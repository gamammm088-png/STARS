import os
import sys
import base64
import sqlite3
from datetime import datetime
from flask import Flask, g, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash
from jinja2 import DictLoader

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "stars-secret-key-change-me")

ADMIN_USERNAME = "roma"
ADMIN_PASSWORD = "3322ROMAS@@!R22"
BOT_USERNAME = "swill"
BOT_PASSWORD = "swill_bot_no_login_000"

_DATA_DIR = os.environ.get("RAILWAY_VOLUME_MOUNT_PATH", os.path.dirname(os.path.abspath(__file__)))
os.makedirs(_DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(_DATA_DIR, "stars.db")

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

BASE_HTML = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#17212b">
<title>STARS</title>
<link rel="manifest" href="/manifest.json">
<style>
  :root {
    --bg: #0e1621; --header: #17212b; --card: #1e2a36; --card2: #253340;
    --text: #ffffff; --muted: #7d8e9e; --accent: #5eb5f7; --blue: #2ea6ff;
    --border: #2b3a47; --msg-me: #2b5278; --msg-other: #182533; --red: #ef5b5b;
    --r-xl: 28px; --r-lg: 24px; --r-md: 20px; --r-sm: 16px; --r-pill: 999px;
  }
  html[data-theme="light"] {
    --bg: #eef3f8; --header: #ffffff; --card: #ffffff; --card2: #f2f6fa;
    --text: #141c24; --muted: #6c7a89; --accent: #2b7de9; --blue: #2b7de9;
    --border: #dbe3ec; --msg-me: #d6ebff; --msg-other: #ffffff;
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html { -webkit-text-size-adjust: 100%; }
  body {
    margin: 0 auto; max-width: 520px; min-height: 100dvh;
    padding: 0 0 92px 0;
    font-family: -apple-system, system-ui, "Segoe UI", sans-serif;
    background: var(--bg); color: var(--text); font-size: 15px;
    transition: background .3s ease, color .3s ease;
  }
  a { color: var(--accent); text-decoration: none; }
  .top {
    position: sticky; top: 0; z-index: 20;
    display: flex; align-items: center; gap: 8px;
    height: 60px; padding: 0 14px; margin: 8px 10px 4px;
    background: var(--header); border-radius: var(--r-pill);
    box-shadow: 0 4px 16px rgba(0,0,0,.18);
  }
  .top .title { font-size: 18px; font-weight: 800; flex-shrink: 0; }
  .top .search {
    flex: 1; display: flex; align-items: center;
    background: var(--card2); border-radius: var(--r-pill);
    padding: 0 14px; height: 40px;
  }
  .top .search input {
    background: transparent; border: none; padding: 0; height: 38px;
    box-shadow: none; font-size: 14px;
  }
  .icon-btn {
    width: 40px; height: 40px; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center;
    background: var(--card2); color: var(--text);
    border: none; cursor: pointer; flex-shrink: 0;
    transition: transform .15s ease, background .2s ease;
  }
  .icon-btn:hover { transform: translateY(-1px); background: #2f4050; }
  .icon-btn svg { width: 22px; height: 22px; fill: currentColor; }
  .card {
    background: var(--card); border-radius: var(--r-xl);
    padding: 16px 18px; margin: 12px 10px;
    box-shadow: 0 6px 18px rgba(0,0,0,.12);
  }
  .card2 { background: var(--card2); border-radius: var(--r-lg); padding: 14px 16px; margin: 12px 10px; }
  .muted { color: var(--muted); font-size: 13px; }
  .row { display: flex; gap: 10px; align-items: center; }
  .row.wrap { flex-wrap: wrap; }
  .avatar {
    width: 50px; height: 50px; border-radius: 50%;
    background: linear-gradient(135deg,#e8597a,#f39b6c);
    display: flex; align-items: center; justify-content: center;
    font-weight: 800; color: #fff; font-size: 17px; flex-shrink: 0;
    border: 2px solid rgba(255,255,255,.18);
    overflow: hidden;
  }
  .avatar img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; }
  .avatar.lg { width: 96px; height: 96px; font-size: 34px; border-width: 3px; }
  .avatar.sm { width: 38px; height: 38px; font-size: 14px; border-width: 1px; }
  .tabs {
    display: flex; gap: 6px; background: var(--card);
    border-radius: var(--r-pill); padding: 5px; margin: 12px 10px;
    box-shadow: 0 6px 18px rgba(0,0,0,.10);
  }
  .tabs a {
    flex: 1; text-align: center; padding: 10px 8px;
    border-radius: var(--r-pill); color: var(--muted);
    font-weight: 700; font-size: 14px;
  }
  .tabs a.active { background: var(--card2); color: var(--blue); }
  .btn {
    display: inline-flex; align-items: center; justify-content: center;
    gap: 6px; padding: 11px 22px; border-radius: var(--r-pill);
    background: var(--blue); color: #fff; border: none;
    font: inherit; font-weight: 700; cursor: pointer;
    transition: transform .15s ease, filter .2s ease;
  }
  .btn:hover { filter: brightness(1.08); transform: translateY(-1px); }
  .btn:active { transform: scale(.97); }
  .btn.ghost { background: var(--card2); color: var(--text); }
  .btn.danger { background: var(--red); }
  .btn.small { padding: 7px 14px; font-size: 13px; }
  .btn.block { width: 100%; }
  .btn:disabled { opacity: .45; cursor: not-allowed; }
  input, textarea, select {
    width: 100%; font: inherit; padding: 14px 18px;
    border-radius: var(--r-pill); border: 1.5px solid var(--border);
    background: var(--card2); color: var(--text);
  }
  textarea { border-radius: var(--r-lg); resize: vertical; }
  input:focus, textarea:focus, select:focus {
    outline: none; border-color: var(--blue);
    box-shadow: 0 0 0 3px rgba(46,166,255,.18);
  }
  .card form p { margin: 10px 0; }
  .bottom {
    position: fixed; left: 10px; right: 10px; bottom: 10px;
    max-width: 500px; margin: 0 auto;
    display: flex; height: 70px; padding: 6px;
    padding-bottom: calc(6px + env(safe-area-inset-bottom));
    background: var(--header); border-radius: var(--r-pill);
    box-shadow: 0 -4px 24px rgba(0,0,0,.28); z-index: 30;
  }
  .bottom a {
    flex: 1; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 3px;
    color: var(--muted); font-size: 10px; font-weight: 700;
    border-radius: var(--r-pill);
  }
  .bottom a svg { width: 22px; height: 22px; fill: currentColor; }
  .bottom a.active { background: var(--card2); color: var(--blue); }
  .bubble {
    padding: 11px 15px; border-radius: var(--r-lg); margin: 7px 0;
    max-width: 82%; word-wrap: break-word; background: var(--msg-other);
    box-shadow: 0 2px 8px rgba(0,0,0,.12);
  }
  .bubble.me { margin-left: auto; background: var(--msg-me); border-bottom-right-radius: 8px; }
  .bubble.other { border-bottom-left-radius: 8px; }
  .rarity-common { color: var(--muted); }
  .rarity-rare { color: #4aa3ff; }
  .rarity-epic { color: #b36bff; }
  .rarity-legendary { color: #ffb545; }

  .tg-profile {
    margin: 10px 10px 0; padding: 16px 16px 22px;
    border-radius: var(--r-xl); color: #fff; text-align: center;
    box-shadow: 0 10px 28px rgba(0,0,0,.28); overflow: hidden; position: relative;
  }
  .tg-profile::after {
    content: ""; position: absolute; inset: 0;
    background: radial-gradient(circle at 50% 0%, rgba(255,255,255,.22), transparent 60%);
    pointer-events: none;
  }
  .tg-profile-top { display:flex; justify-content:space-between; font-size:22px; opacity:.9; position: relative; z-index: 1; }
  .tg-back { color:#fff; text-decoration:none; }
  .tg-avatar-wrap { position: relative; width: 130px; height: 130px; margin: 8px auto 10px; z-index: 1; }
  .tg-avatar {
    width: 104px; height: 104px; border-radius: 50%;
    position: absolute; left: 13px; top: 13px;
    background: rgba(255,255,255,.18); display:flex; align-items:center; justify-content:center;
    font-size: 40px; font-weight: 800; border: 3px solid rgba(255,255,255,.45);
    backdrop-filter: blur(6px);
    overflow: hidden;
  }
  .tg-avatar img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; }
  .floating-gifts { position: absolute; inset: 0; pointer-events: none; }
  .floating-gift {
    position: absolute;
    width: 30px; height: 30px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    background: rgba(255,255,255,.18);
    border: 1px solid rgba(255,255,255,.35);
    box-shadow: 0 4px 10px rgba(0,0,0,.35);
    animation: orbit 4.5s ease-in-out infinite;
    overflow: hidden;
  }
  .floating-gift svg { width: 20px; height: 20px; }
  .floating-gift.g1 { left: 0; top: 10px; animation-delay: 0s; }
  .floating-gift.g2 { right: 0; top: 20px; animation-delay: .6s; }
  .floating-gift.g3 { left: 2px; bottom: 8px; animation-delay: 1.2s; }
  .floating-gift.g4 { right: 4px; bottom: 12px; animation-delay: 1.8s; }
  .floating-gift.g5 { left: 48px; top: -6px; animation-delay: 2.2s; }
  .floating-gift.g6 { right: 48px; top: -4px; animation-delay: 2.8s; }
  .floating-gift.g7 { left: 48px; bottom: -6px; animation-delay: 3.2s; }
  .floating-gift.g8 { right: 48px; bottom: -4px; animation-delay: 3.8s; }
  @keyframes orbit {
    0%,100% { transform: translateY(0) rotate(-6deg) scale(1); }
    50% { transform: translateY(-8px) rotate(6deg) scale(1.12); }
  }
  .tg-badge {
    display:inline-block; background: rgba(0,0,0,.28); padding: 4px 14px;
    border-radius: var(--r-pill); font-size: 12px; margin-bottom: 6px;
    position: relative; z-index: 1;
  }
  .tg-name { margin: 4px 0 2px; font-size: 23px; position: relative; z-index: 1; }
  .tg-status { font-size: 13px; opacity: .9; position: relative; z-index: 1; }
  .tg-actions { display:flex; gap:8px; margin: 16px 0 8px; position: relative; z-index: 1; }
  .tg-action {
    flex:1; display:flex; flex-direction:column; align-items:center; gap:4px;
    background: rgba(255,255,255,.18); color:#fff; padding:12px 4px;
    border-radius: var(--r-md); text-decoration:none; font-size: 12px;
    border: none; cursor: pointer; font-family: inherit;
  }
  .tg-action:hover { background: rgba(255,255,255,.28); transform: translateY(-2px); }
  .tg-action span { font-size: 21px; }
  .tg-card {
    background: rgba(0,0,0,.3); border-radius: var(--r-lg); padding: 16px;
    text-align:left; margin-top: 12px; position: relative; z-index: 1;
  }
  .tg-label { color: rgba(255,255,255,.7); font-size: 12px; margin-top: 12px; }
  .tg-btn {
    display:block; width:100%; margin-top: 14px;
    background: rgba(255,255,255,.22); color:#fff; text-align:center;
    padding: 12px; border-radius: var(--r-pill); text-decoration:none; border:none;
    font-weight: 700; cursor: pointer; font-family: inherit;
  }
  .tg-btn.small { padding: 8px 14px; width:auto; display:inline-block; margin-top: 0; }

  .gift-grid {
    display:grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr));
    gap:12px; perspective: 900px;
  }
  .gift-card {
    position: relative;
    border-radius: var(--r-md);
    padding: 14px 8px 12px;
    text-align:center;
    color:#fff;
    cursor:pointer;
    overflow: hidden;
    transform-style: preserve-3d;
    box-shadow: 0 12px 26px rgba(0,0,0,.4), inset 0 1px 0 rgba(255,255,255,.35);
    transition: transform .35s ease, box-shadow .35s ease;
    border: 1px solid rgba(255,255,255,.18);
  }
  .gift-card::before {
    content:""; position:absolute; inset:0;
    background: radial-gradient(circle at 30% 20%, rgba(255,255,255,.4), transparent 55%);
    pointer-events:none; z-index: 2;
  }
  .gift-card:hover {
    transform: rotateX(10deg) rotateY(-12deg) translateZ(12px) scale(1.04);
    box-shadow: 0 20px 36px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.5);
  }
  .gift-svg {
    width: 64px; height: 64px; margin: 0 auto;
    display:block;
    filter: drop-shadow(0 8px 12px rgba(0,0,0,.5));
    animation: float3d 3.2s ease-in-out infinite;
    transform: translateZ(22px);
    position: relative; z-index: 3;
  }
  @keyframes float3d {
    0%,100% { transform: translateZ(22px) rotateY(-10deg); }
    50% { transform: translateZ(28px) rotateY(10deg); }
  }
  .gift-name { font-size: 12px; margin-top: 8px; font-weight: 800; text-shadow: 0 2px 6px rgba(0,0,0,.6); position: relative; z-index: 3; }
  .gift-sub { font-size: 11px; opacity: .85; position: relative; z-index: 3; }

  .modal {
    display:none; position:fixed; inset:0; background:rgba(0,0,0,.65);
    z-index:100; align-items:center; justify-content:center; padding:16px;
  }
  .modal-card {
    background: var(--card); border-radius: var(--r-xl); padding: 18px;
    max-width: 420px; width: 100%;
    animation: modalIn .25s ease;
  }
  @keyframes modalIn { from { opacity: 0; transform: scale(.9); } to { opacity: 1; transform: scale(1); } }
  .gift-preview {
    border-radius: var(--r-lg); padding: 26px; text-align:center;
    background: var(--card2);
    position: relative; overflow: hidden;
  }
  .gift-big { width: 110px; height: 110px; margin: 0 auto; animation: bounce 1.6s infinite; filter: drop-shadow(0 12px 18px rgba(0,0,0,.5)); }
  @keyframes bounce { 0%,100%{transform:translateY(0)} 50%{transform:translateY(-8px)} }
  .gift-meta { display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin:14px 0; }
  .gift-meta div { background: var(--card2); border-radius: var(--r-sm); padding:10px 12px; }
  .gift-meta span { display:block; color: var(--muted); font-size: 11px; }
  .gift-meta strong { font-size: 13px; }

  .gift-bubble { max-width: 74%; }
  .gift-anim {
    position:relative; border-radius: var(--r-lg); padding: 18px; text-align:center;
    overflow:hidden; margin-bottom:8px;
    box-shadow: 0 8px 20px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.25);
  }
  .gift-anim .gift-svg { width: 64px; height: 64px; }
  .gift-sparkle {
    position:absolute; font-size:16px; right:12px; top:10px;
    animation: sparkle 1.5s infinite alternate;
  }
  @keyframes sparkle { from { opacity:.3; transform:scale(.9);} to {opacity:1; transform:scale(1.25);} }

  .contact-item {
    display:flex; align-items:center; gap:12px;
    padding: 12px 6px;
    border-bottom: 1px solid var(--border);
  }
  .contact-item:last-child { border-bottom: none; }
  .contact-name { font-weight: 700; }
  .contact-sub { color: var(--muted); font-size: 13px; }

  .snow-bg {
    position: absolute; inset: 0; pointer-events: none; overflow: hidden;
    border-radius: inherit; z-index: 1;
  }
  .snow-bg span {
    position: absolute; top: -10px;
    width: 4px; height: 4px; border-radius: 50%;
    background: #fff; opacity: .85;
    animation: snowfall linear infinite;
  }
  @keyframes snowfall {
    0%   { transform: translateY(-10px) translateX(0); opacity: 0; }
    20%  { opacity: 1; }
    100% { transform: translateY(140px) translateX(var(--drift, 10px)); opacity: .1; }
  }
  .snow-bg span:nth-child(1) { left: 8%;  animation-duration: 4.5s; animation-delay: 0s;   --drift: 12px; }
  .snow-bg span:nth-child(2) { left: 22%; animation-duration: 5.8s; animation-delay: 1.2s; --drift: -8px; }
  .snow-bg span:nth-child(3) { left: 38%; animation-duration: 4.2s; animation-delay: .5s;  --drift: 14px; }
  .snow-bg span:nth-child(4) { left: 54%; animation-duration: 6.0s; animation-delay: 2.0s; --drift: -10px; }
  .snow-bg span:nth-child(5) { left: 70%; animation-duration: 5.0s; animation-delay: .8s;  --drift: 10px; }
  .snow-bg span:nth-child(6) { left: 86%; animation-duration: 4.8s; animation-delay: 1.6s; --drift: -12px; }
  .snow-bg span:nth-child(7) { left: 15%; animation-duration: 6.5s; animation-delay: 2.6s; --drift: 8px; }
  .snow-bg span:nth-child(8) { left: 62%; animation-duration: 5.4s; animation-delay: 3.2s; --drift: -6px; }

  .gift-modal-anim { animation: giftPop .45s cubic-bezier(.2,.9,.3,1.4); }
  @keyframes giftPop {
    0%   { transform: scale(.4) rotate(-25deg); opacity: 0; }
    60%  { transform: scale(1.15) rotate(10deg); opacity: 1; }
    100% { transform: scale(1) rotate(0deg); opacity: 1; }
  }
  .gift-glow {
    box-shadow: 0 0 40px 10px rgba(255,255,255,.25), 0 0 80px 25px rgba(120,180,255,.2);
    border-radius: 24px;
  }
  @media (max-width: 640px) {
    .top { gap: 6px; font-size: 14px; }
    input, textarea, button { font-size: 16px; }
  }
</style>
</head>
<body>
<nav class="top">
  <strong class="title">⭐ STARS</strong>
  {% if me %}
  <form class="search" method="get" action="{{ url_for('search') }}">
    <input type="search" name="q" placeholder="Поиск людей…" value="{{ request.args.get('q','') }}">
  </form>
  <a class="icon-btn" href="{{ url_for('channels') }}" title="Каналы">
    <svg viewBox="0 0 24 24"><path d="M3 10v4h4l5 4V6L7 10H3zm14.5 2c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02z"/></svg>
  </a>
  <a class="icon-btn" href="{{ url_for('shop') }}" title="Магазин">
    <svg viewBox="0 0 24 24"><path d="M20 6h-2.18c.11-.31.18-.65.18-1a2.996 2.996 0 0 0-5.5-1.65l-.5.67-.5-.68C10.96 2.54 10.05 2 9 2 7.34 2 6 3.34 6 5c0 .35.07.69.18 1H4c-1.11 0-1.99.89-1.99 2L2 19c0 1.11.89 2 2 2h16c1.11 0 2-.89 2-2V8c0-1.11-.89-2-2-2z"/></svg>
  </a>
  {% if me.is_admin %}
  <a class="icon-btn" href="{{ url_for('admin_panel') }}" title="Админ">
    <svg viewBox="0 0 24 24"><path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4z"/></svg>
  </a>
  {% endif %}
  <button class="icon-btn" onclick="toggleTheme()" title="Тема">
    <svg viewBox="0 0 24 24"><path d="M12 3a9 9 0 1 0 9 9c0-.46-.04-.92-.1-1.36a5.389 5.389 0 0 1-4.4 2.26 5.403 5.403 0 0 1-3.14-9.8c-.44-.06-.9-.1-1.36-.1z"/></svg>
  </button>
  {% else %}
  <a href="{{ url_for('login') }}">Вход</a>
  <a href="{{ url_for('register') }}">Регистрация</a>
  <button class="icon-btn" onclick="toggleTheme()">🌓</button>
  {% endif %}
</nav>
{% with msgs = get_flashed_messages() %}
  {% if msgs %}<div class="card">{% for m in msgs %}<div>{{ m }}</div>{% endfor %}</div>{% endif %}
{% endwith %}
{% block content %}{% endblock %}
<div class="bottom">
  <a href="{{ url_for('feed') }}" class="{{ 'active' if request.endpoint == 'feed' else '' }}">
    <svg viewBox="0 0 24 24"><path d="M3 13h2v-2H3v2zm0 4h2v-2H3v2zm0-8h2V7H3v2zm4 4h14v-2H7v2zm0 4h14v-2H7v2zM7 7v2h14V7H7z"/></svg>
    Лента
  </a>
  <a href="{{ url_for('channels') }}" class="{{ 'active' if request.endpoint in ['channels','channel_view','create_channel'] else '' }}">
    <svg viewBox="0 0 24 24"><path d="M3 10v4h4l5 4V6L7 10H3zm14.5 2c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02z"/></svg>
    Каналы
  </a>
  <a href="{{ url_for('chat_list') }}" class="{{ 'active' if request.endpoint in ['chat_list','chat_with'] else '' }}">
    <svg viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z"/></svg>
    Чаты
  </a>
  <a href="{{ url_for('shop') }}" class="{{ 'active' if request.endpoint == 'shop' else '' }}">
    <svg viewBox="0 0 24 24"><path d="M20 6h-2.18c.11-.31.18-.65.18-1a2.996 2.996 0 0 0-5.5-1.65l-.5.67-.5-.68C10.96 2.54 10.05 2 9 2 7.34 2 6 3.34 6 5c0 .35.07.69.18 1H4c-1.11 0-1.99.89-1.99 2L2 19c0 1.11.89 2 2 2h16c1.11 0 2-.89 2-2V8c0-1.11-.89-2-2-2z"/></svg>
    Магазин
  </a>
  <a href="{{ url_for('profile', username=me.username) if me else url_for('login') }}"
     class="{{ 'active' if request.endpoint == 'profile' else '' }}">
    <svg viewBox="0 0 24 24"><path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg>
    Профиль
  </a>
</div>
<script>
  function toggleTheme() {
    const html = document.documentElement;
    const cur = html.getAttribute('data-theme') || 'dark';
    const next = cur === 'dark' ? 'light' : 'dark';
    html.setAttribute('data-theme', next);
    localStorage.setItem('stars_theme', next);
  }
  (function () {
    const saved = localStorage.getItem('stars_theme');
    if (saved) document.documentElement.setAttribute('data-theme', saved);
  })();
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    });
  }
</script>
</body>
</html>"""

FEED_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card">
  <form method="post" action="{{ url_for('create_post') }}">
    <textarea name="content" rows="3" maxlength="1000" placeholder="Что нового, {{ me.username }}?" style="width:100%"></textarea>
    <button class="btn" type="submit" style="margin-top:8px;">Опубликовать</button>
  </form>
</div>
{% for p in posts %}
  <div class="card">
    <div class="row">
      <div class="avatar sm">
        {% if p.avatar_data %}<img src="{{ p.avatar_data }}" alt="">{% else %}{{ p.avatar_emoji or (p.username[0]|upper) }}{% endif %}
      </div>
      <a href="{{ url_for('profile', username=p.username) }}"><strong>@{{ p.username }}</strong></a>
      {% if p.display_name %}<span class="muted">· {{ p.display_name }}</span>{% endif %}
      <span class="muted">{{ p.created_at|fmt_time }}</span>
    </div>
    <p>{{ p.content }}</p>
    <div class="row">
      <form method="post" action="{{ url_for('toggle_like', post_id=p.id) }}">
        <button class="btn ghost small">{{ '❤️' if p.liked else '🤍' }} {{ p.likes_count }}</button>
      </form>
      <a class="btn ghost small" href="{{ url_for('post_detail', post_id=p.id) }}">💬 {{ p.comments_count }}</a>
    </div>
  </div>
{% else %}
  <div class="card"><p class="muted">Пока пусто. Напиши первый пост!</p></div>
{% endfor %}
{% endblock %}"""

LOGIN_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card" style="max-width:420px;margin:40px auto;">
  <h2>Вход</h2>
  <form method="post">
    <p><input name="username" placeholder="username" required></p>
    <p><input name="password" type="password" placeholder="пароль" required></p>
    <button class="btn block">Войти</button>
  </form>
  <p class="muted" style="text-align:center;margin-top:12px;">Нет аккаунта? <a href="{{ url_for('register') }}">Регистрация</a></p>
</div>
{% endblock %}"""

REGISTER_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card" style="max-width:420px;margin:40px auto;">
  <h2>Регистрация</h2>
  <form method="post">
    <p><input name="username" placeholder="username" required></p>
    <p><input name="password" type="password" placeholder="пароль (минимум 6)" required></p>
    <p><input name="phone" placeholder="номер телефона (например +7 999 123-45-67)" required></p>
    <p class="muted">Номер сохранится навсегда и не изменится.</p>
    <button class="btn block">Создать аккаунт</button>
  </form>
  <p class="muted" style="text-align:center;margin-top:12px;">Уже есть аккаунт? <a href="{{ url_for('login') }}">Войти</a></p>
</div>
{% endblock %}"""

PROFILE_HTML = """{% extends "base.html" %}
{% block content %}
{% set bg = BG_STYLES.get(user.bg_theme, BG_STYLES['green']) %}
{% set pattern = BG_PATTERNS.get(user.bg_theme, '') %}
<div class="tg-profile" style="background: {{ pattern }}, {{ bg }};">
  <div class="tg-profile-top">
    <a href="{{ url_for('contacts') }}" class="tg-back">←</a>
    <span>⋮</span>
  </div>
  <div class="tg-avatar-wrap">
    <div class="tg-avatar">
      {% if user.avatar_data %}<img src="{{ user.avatar_data }}" alt="avatar">{% else %}{{ user.avatar_emoji or (user.username[0]|upper) }}{% endif %}
    </div>
    {% if floating %}
    <div class="floating-gifts">
      {% for g in floating %}
        <span class="floating-gift g{{ loop.index }}" title="{{ g.name }}">{{ GIFT_SVGS.get(g.code, '')|safe }}</span>
      {% endfor %}
    </div>
    {% endif %}
  </div>
  {% if user.is_admin %}<div class="tg-badge">Creator #{{ user.id }}</div>{% endif %}
  <h1 class="tg-name">{{ user.display_name or user.username }}</h1>
  <div class="tg-status">🛡️ {{ user.last_seen|last_seen }}</div>
  <div class="tg-actions">
    <a class="tg-action" href="{{ url_for('chat_with', username=user.username) }}"><span>💬</span>Чат</a>
    <button class="tg-action" onclick="showToast('Уведомления включены')"><span>🔕</span>Звук</button>
    <button class="tg-action" onclick="showToast('Звонок недоступен')"><span>📞</span>Звонок</button>
    <a class="tg-action" href="{{ url_for('shop') }}"><span>🎁</span>Подарок</a>
  </div>
  <div class="tg-card">
    <div><strong>{{ user.display_name or user.username }}</strong></div>
    <div class="tg-label">Телефон</div>
    <div>{{ user.phone or "не указан" }}</div>
    <div class="tg-label">О себе</div>
    <div>{{ user.bio or "—" }}</div>
    <div class="tg-label">Имя пользователя</div>
    <div>@{{ user.username }}</div>
    <div class="tg-label">День рождения</div>
    <div>{{ user.birth_date or "—" }}</div>
    <div class="tg-label">Часы работы</div>
    <div>{{ user.work_hours or "—" }}</div>
  </div>
  {% if me and me.id == user.id %}
    <a class="tg-btn" href="{{ url_for('settings') }}">✏️ Изменить</a>
  {% elif me %}
    <div class="row" style="justify-content:center;gap:8px;padding:8px 12px;">
      <form method="post" action="{{ url_for('toggle_follow', username=user.username) }}">
        <button class="tg-btn small">{{ 'Отписаться' if is_following else 'Подписаться' }}</button>
      </form>
      <a class="tg-btn small" href="{{ url_for('chat_with', username=user.username) }}">Написать</a>
    </div>
  {% endif %}
</div>
<div class="tabs">
  <a class="active" href="#posts">Публикации</a>
  <a href="#gifts">Подарки</a>
  <a href="#channels">Каналы</a>
</div>
{% if channels %}
<div id="channels" class="card">
  <h3>📢 Каналы</h3>
  {% for ch in channels %}
    <a class="contact-item" href="{{ url_for('channel_view', name=ch.name) }}" style="text-decoration:none;color:inherit;">
      <div class="avatar sm">📢</div>
      <div style="flex:1">
        <div class="contact-name">{{ ch.title }}</div>
        <div class="contact-sub">@{{ ch.name }} · {{ ch.members }} подписчиков</div>
      </div>
      <span class="muted">→</span>
    </a>
  {% endfor %}
</div>
{% endif %}
{% if me and me.id != user.id %}
<div class="card" id="giftCatalog">
  <h3>🎁 Подарить</h3>
  <p class="muted">Баланс: {{ me.stars_balance }} ⭐</p>
  <div class="gift-grid">
    {% for g in gift_catalog %}
      {% set left = g.max_supply - g.sold if g.max_supply else 1 %}
      {% if left > 0 %}
      <form method="post" action="{{ url_for('send_gift', username=user.username, gift_id=g.id) }}" style="margin:0;">
        <button type="submit" class="gift-card"
                style="width:100%;border:none;background: {{ BG_PATTERNS.get(g.bg_style, '') }}, {{ BG_STYLES.get(g.bg_style, BG_STYLES['black']) }};"
                {% if me.stars_balance < g.price %}disabled{% endif %}
                title="{{ g.name }} — {{ g.price }} ⭐">
          {% if g.code in LIMITED_CODES %}
            <div class="snow-bg"><span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div>
          {% endif %}
          <span class="gift-svg">{{ GIFT_SVGS.get(g.code, '')|safe }}</span>
          <div class="gift-name">{{ g.name }}</div>
          <div class="gift-sub">{{ g.price }} ⭐</div>
          {% if g.max_supply %}<div class="gift-sub">{{ g.sold }}/{{ g.max_supply }}</div>{% endif %}
        </button>
      </form>
      {% endif %}
    {% endfor %}
  </div>
</div>
{% endif %}
<div id="gifts" class="card">
  <h3>🎁 Подарки</h3>
  {% if gifts %}
    <div class="gift-grid">
      {% for g in gifts %}
        <div class="gift-card"
             style="background: {{ BG_PATTERNS.get(g.bg_style, '') }}, {{ BG_STYLES.get(g.bg_style, BG_STYLES['black']) }};"
             onclick="openGift('{{ GIFT_SVGS.get(g.code, '')|e }}','{{ g.name }}','{{ g.model }}','{{ g.pattern }}','{{ g.bg_style }}','{{ g.max_supply }}','{{ g.serial_no }}','{{ g.description|e }}','{{ g.code }}')">
          {% if g.code in LIMITED_CODES %}
            <div class="snow-bg"><span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div>
          {% endif %}
          <span class="gift-svg">{{ GIFT_SVGS.get(g.code, '')|safe }}</span>
          <div class="gift-name">{{ g.name }}</div>
          {% if g.serial_no and g.max_supply %}<div class="gift-sub">#{{ g.serial_no }}/{{ g.max_supply }}</div>{% endif %}
        </div>
      {% endfor %}
    </div>
  {% else %}
    <p class="muted">Подарков нет.</p>
  {% endif %}
</div>
<div id="posts" class="card">
  <h3>Публикации</h3>
  {% for p in posts %}
    <div style="border-bottom:1px solid var(--border);padding:10px 0;">
      <span class="muted">{{ p.created_at|fmt_time }}</span>
      <p>{{ p.content }}</p>
      <div class="row">
        <form method="post" action="{{ url_for('toggle_like', post_id=p.id) }}">
          <button class="btn ghost small">{{ '❤️' if p.liked else '🤍' }} {{ p.likes_count }}</button>
        </form>
        <a class="btn ghost small" href="{{ url_for('post_detail', post_id=p.id) }}">💬 {{ p.comments_count }}</a>
      </div>
    </div>
  {% else %}
    <p class="muted">Постов пока нет.</p>
  {% endfor %}
</div>
<div id="giftModal" class="modal" onclick="if(event.target===this)closeGift()">
  <div class="modal-card">
    <div id="giftPreview" class="gift-preview">
      <div id="giftBig" class="gift-big"></div>
      <div id="giftSnow" class="snow-bg" style="display:none;">
        <span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span>
      </div>
    </div>
    <h2 id="giftTitle"></h2>
    <p id="giftDesc" class="muted"></p>
    <div class="gift-meta">
      <div><span>Модель</span><strong id="giftModel"></strong></div>
      <div><span>Узор</span><strong id="giftPattern"></strong></div>
      <div><span>Фон</span><strong id="giftBg"></strong></div>
      <div><span>Тираж</span><strong id="giftSupply"></strong></div>
    </div>
    <button class="btn block" onclick="closeGift()">ОК</button>
  </div>
</div>
<div id="toast" style="position:fixed;bottom:100px;left:50%;transform:translateX(-50%) translateY(20px);background:#2ea6ff;color:#fff;padding:10px 18px;border-radius:999px;font-weight:600;opacity:0;transition:all .3s ease;z-index:999;"></div>
<script>
const LIMITED = {{ LIMITED_CODES|list|tojson }};
function openGift(svg, name, model, pattern, bg, supply, serial, desc, code) {
  const big = document.getElementById('giftBig');
  const snow = document.getElementById('giftSnow');
  const preview = document.getElementById('giftPreview');
  big.innerHTML = svg;
  big.classList.add('gift-modal-anim');
  preview.classList.toggle('gift-glow', LIMITED.includes(code));
  snow.style.display = LIMITED.includes(code) ? 'block' : 'none';
  document.getElementById('giftTitle').textContent = name + (serial && supply ? ' #' + serial + '/' + supply : '');
  document.getElementById('giftDesc').textContent = desc || '—';
  document.getElementById('giftModel').textContent = model || '—';
  document.getElementById('giftPattern').textContent = pattern || '—';
  const map = {black:'Чёрный',red:'Красный',green:'Лес',pink:'Розовый',purple:'Фиолетовый',blue:'Синий',gold:'Золото',silver:'Серебро',brown:'Дерево',yellow:'Жёлтый',orange:'Оранжевый',cyan:'Циан'};
  document.getElementById('giftBg').textContent = map[bg] || bg || '—';
  document.getElementById('giftSupply').textContent = supply ? serial + '/' + supply : '∞';
  document.getElementById('giftModal').style.display = 'flex';
  setTimeout(() => big.classList.remove('gift-modal-anim'), 600);
}
function closeGift() {
  document.getElementById('giftModal').style.display = 'none';
  document.getElementById('giftBig').classList.remove('gift-modal-anim');
}
function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.opacity = '1';
  t.style.transform = 'translateX(-50%) translateY(0)';
  setTimeout(() => { t.style.opacity = '0'; t.style.transform = 'translateX(-50%) translateY(20px)'; }, 2000);
}
</script>
{% endblock %}"""

SETTINGS_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card">
  <h2>⚙️ Настройки профиля</h2>
  <form method="post" enctype="multipart/form-data">
    <p><label>Новый @username (необязательно)</label>
       <input name="new_username" placeholder="оставь пустым, чтобы не менять" value=""></p>
    <p><label>Отображаемое имя</label>
       <input name="display_name" value="{{ me.display_name or '' }}"></p>
    <p><label>О себе</label>
       <textarea name="bio" rows="3">{{ me.bio or '' }}</textarea></p>
    <p><label>Телефон</label>
       {% if me.is_admin %}
         <input name="phone" value="{{ me.phone or '' }}" placeholder="+7 (___) ___-__-__">
       {% else %}
         <input value="{{ me.phone or '' }}" readonly style="opacity:.6;cursor:not-allowed;">
       {% endif %}
    </p>
    <p class="muted">
      {% if me.is_admin %}Админ может менять номер.{% else %}Номер телефона задаётся один раз.{% endif %}
    </p>
    <p><label>День рождения</label>
       <input name="birth_date" value="{{ me.birth_date or '' }}" placeholder="18 дек."></p>
    <p><label>Часы работы</label>
       <input name="work_hours" value="{{ me.work_hours or '' }}" placeholder="08:00 – 04:00"></p>
    <p><label>Фон профиля</label>
      <select name="bg_theme">
        {% for code in BG_STYLES.keys() %}
          <option value="{{ code }}" {% if me.bg_theme == code %}selected{% endif %}>{{ code }}</option>
        {% endfor %}
      </select>
    </p>
    <p><label>Аватарка: загрузить фото</label>
       <input type="file" name="avatar_file" accept="image/*"></p>
    <p><label>Или эмодзи-аватар (если фото нет)</label>
       <input name="avatar_emoji" maxlength="8" value="{{ me.avatar_emoji or '' }}" placeholder="🇷🇺"></p>
    <button class="btn block">Сохранить</button>
  </form>
</div>
<div class="card">
  <a class="btn ghost block" href="{{ url_for('transactions') }}">История операций</a>
  <a class="btn ghost block" href="{{ url_for('logout') }}" style="margin-top:8px;">Выйти</a>
</div>
{% endblock %}"""

SHOP_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card">
  <h2>🛍 Магазин подарков</h2>
  <p class="muted">Баланс: <strong>{{ me.stars_balance }} ⭐</strong></p>
</div>
{% for g in gifts %}
  <div class="card row">
    <div class="gift-card"
         style="width:110px;flex-shrink:0;background: {{ BG_PATTERNS.get(g.bg_style, '') }}, {{ BG_STYLES.get(g.bg_style, BG_STYLES['black']) }};"
         onclick="openGift('{{ GIFT_SVGS.get(g.code, '')|e }}','{{ g.name }}','{{ g.model }}','{{ g.pattern }}','{{ g.bg_style }}','{{ g.max_supply }}','{{ g.sold }}','{{ g.description|e }}','{{ g.code }}')">
      {% if g.code in LIMITED_CODES %}
        <div class="snow-bg"><span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div>
      {% endif %}
      <span class="gift-svg">{{ GIFT_SVGS.get(g.code, '')|safe }}</span>
      <div class="gift-name">{{ g.name }}</div>
    </div>
    <div style="flex:1">
      <strong>{{ g.name }}</strong>
      <span class="muted rarity-{{ g.rarity }}">· {{ g.rarity }}</span>
      {% if g.max_supply %}<span class="muted">· {{ g.sold }}/{{ g.max_supply }}</span>{% endif %}
      <br>
      <span class="muted">{{ g.description }}</span><br>
      <span class="muted">{{ g.price }} ⭐</span>
    </div>
    {% if g.max_supply and g.sold >= g.max_supply %}
      <span class="muted">распродано</span>
    {% else %}
      <form method="post" action="{{ url_for('buy_gift', gift_id=g.id) }}">
        <button class="btn" {% if me.stars_balance < g.price %}disabled{% endif %}>Купить</button>
      </form>
    {% endif %}
    {% if owned_map.get(g.id) %}<span class="muted">×{{ owned_map[g.id] }}</span>{% endif %}
  </div>
{% endfor %}
<div id="giftModal" class="modal" onclick="if(event.target===this)closeGift()">
  <div class="modal-card">
    <div id="giftPreview" class="gift-preview">
      <div id="giftBig" class="gift-big"></div>
      <div id="giftSnow" class="snow-bg" style="display:none;">
        <span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span>
      </div>
    </div>
    <h2 id="giftTitle"></h2>
    <p id="giftDesc" class="muted"></p>
    <div class="gift-meta">
      <div><span>Модель</span><strong id="giftModel"></strong></div>
      <div><span>Узор</span><strong id="giftPattern"></strong></div>
      <div><span>Фон</span><strong id="giftBg"></strong></div>
      <div><span>Тираж</span><strong id="giftSupply"></strong></div>
    </div>
    <button class="btn block" onclick="closeGift()">ОК</button>
  </div>
</div>
<script>
const LIMITED = {{ LIMITED_CODES|list|tojson }};
function openGift(svg, name, model, pattern, bg, supply, sold, desc, code) {
  const big = document.getElementById('giftBig');
  const snow = document.getElementById('giftSnow');
  const preview = document.getElementById('giftPreview');
  big.innerHTML = svg;
  big.classList.add('gift-modal-anim');
  preview.classList.toggle('gift-glow', LIMITED.includes(code));
  snow.style.display = LIMITED.includes(code) ? 'block' : 'none';
  document.getElementById('giftTitle').textContent = name + (supply ? ' (' + sold + '/' + supply + ')' : '');
  document.getElementById('giftDesc').textContent = desc || '—';
  document.getElementById('giftModel').textContent = model || '—';
  document.getElementById('giftPattern').textContent = pattern || '—';
  const map = {black:'Чёрный',red:'Красный',green:'Лес',pink:'Розовый',purple:'Фиолетовый',blue:'Синий',gold:'Золото',silver:'Серебро',brown:'Дерево',yellow:'Жёлтый',orange:'Оранжевый',cyan:'Циан'};
  document.getElementById('giftBg').textContent = map[bg] || bg || '—';
  document.getElementById('giftSupply').textContent = supply ? sold + '/' + supply : '∞';
  document.getElementById('giftModal').style.display = 'flex';
  setTimeout(() => big.classList.remove('gift-modal-anim'), 600);
}
function closeGift() {
  document.getElementById('giftModal').style.display = 'none';
  document.getElementById('giftBig').classList.remove('gift-modal-anim');
}
</script>
{% endblock %}"""

CHAT_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card row">
  <a href="{{ url_for('chat_list') }}">←</a>
  <div class="avatar sm">
    {% if other.avatar_data %}<img src="{{ other.avatar_data }}" alt="">{% else %}{{ other.avatar_emoji or (other.username[0]|upper) }}{% endif %}
  </div>
  <div style="flex:1">
    <strong>@{{ other.username }}</strong>
    <div class="muted">{{ other.last_seen|last_seen }}</div>
  </div>
  <a href="{{ url_for('profile', username=other.username) }}" class="btn ghost small">Профиль</a>
</div>
<div class="card">
  {% for m in messages %}
    {% if m.gift_id %}
      <div class="bubble gift-bubble {{ 'me' if m.sender_id == me.id else 'other' }}">
        <div class="gift-anim" style="background: {{ BG_PATTERNS.get(m.gift_bg, '') }}, {{ BG_STYLES.get(m.gift_bg, BG_STYLES['black']) }};">
          {% if m.gift_code in LIMITED_CODES %}
            <div class="snow-bg"><span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div>
          {% endif %}
          <span class="gift-svg">{{ GIFT_SVGS.get(m.gift_code, m.gift_emoji)|safe }}</span>
          <div class="gift-sparkle">✨</div>
        </div>
        <div><strong>{{ m.gift_name }}</strong></div>
        <div class="muted">{{ m.created_at|fmt_time }}</div>
      </div>
    {% else %}
      <div class="bubble {{ 'me' if m.sender_id == me.id else 'other' }}">
        {% if m.username == 'swill' %}{{ m.content|safe }}{% else %}{{ m.content }}{% endif %}
        <div class="muted" style="font-size:.75rem">{{ m.created_at|fmt_time }}</div>
      </div>
    {% endif %}
  {% else %}
    <p class="muted">Сообщений нет. Напиши первым.</p>
  {% endfor %}
</div>
<div class="card">
  <form method="post" action="{{ url_for('send_message', chat_id=chat.id) }}" class="row">
    <input name="content" placeholder="Сообщение..." style="flex:1" required>
    <button class="btn" type="submit">➤</button>
  </form>
</div>
{% endblock %}"""

CHAT_LIST_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card"><h2>💬 Чаты</h2></div>
<div class="card">
  <a href="{{ url_for('chat_with', username='swill') }}" class="contact-item" style="text-decoration:none;color:inherit;">
    <div class="avatar sm">🤖</div>
    <div style="flex:1">
      <div class="contact-name">SWILL</div>
      <div class="contact-sub">ИИ-помощник · музыка и очистка чатов</div>
    </div>
    <span class="muted">→</span>
  </a>
</div>
<div class="card">
  {% for it in items %}
    <a href="{{ url_for('chat_with', username=it.other.username) }}" class="contact-item" style="text-decoration:none;color:inherit;">
      <div class="avatar sm">
        {% if it.other.avatar_data %}<img src="{{ it.other.avatar_data }}" alt="">{% else %}{{ it.other.avatar_emoji or (it.other.username[0]|upper) }}{% endif %}
      </div>
      <div style="flex:1">
        <div class="contact-name">@{{ it.other.username }}</div>
        <div class="contact-sub">{% if it.last %}{{ it.last.content[:50] }}{% if it.last.content|length > 50 %}…{% endif %}{% else %}нет сообщений{% endif %}</div>
      </div>
      {% if it.last %}<span class="muted">{{ it.last.created_at|fmt_time }}</span>{% endif %}
    </a>
  {% else %}
    <p class="muted">Чатов пока нет. Найди человека в «Контактах» и напиши.</p>
  {% endfor %}
</div>
{% endblock %}"""

CHANNELS_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card row">
  <h2 style="flex:1">📢 Каналы</h2>
  <a class="btn" href="{{ url_for('create_channel') }}">+ Создать</a>
</div>
{% if my_channels %}
<div class="card">
  <h3>Мои каналы</h3>
  {% for ch in my_channels %}
    <a class="contact-item" href="{{ url_for('channel_view', name=ch.name) }}" style="text-decoration:none;color:inherit;">
      <div class="avatar sm">📢</div>
      <div style="flex:1">
        <div class="contact-name">{{ ch.title }}</div>
        <div class="contact-sub">@{{ ch.name }} · {{ ch.members }} подписчиков</div>
      </div>
      <span class="muted">→</span>
    </a>
  {% endfor %}
</div>
{% endif %}
<div class="card">
  <h3>Все каналы</h3>
  {% for ch in all_channels %}
    <a class="contact-item" href="{{ url_for('channel_view', name=ch.name) }}" style="text-decoration:none;color:inherit;">
      <div class="avatar sm">📢</div>
      <div style="flex:1">
        <div class="contact-name">{{ ch.title }}</div>
        <div class="contact-sub">@{{ ch.name }} · {{ ch.members }} · @{{ ch.owner_username }}</div>
      </div>
      {% if ch.joined %}<span class="muted">✓</span>{% endif %}
    </a>
  {% else %}
    <p class="muted">Каналов пока нет. Создай первый!</p>
  {% endfor %}
</div>
{% endblock %}"""

CHANNEL_CREATE_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card">
  <h2>📢 Новый канал</h2>
  <form method="post">
    <p><label>Имя канала (@username)</label>
       <input name="name" placeholder="mychannel" required></p>
    <p><label>Название</label>
       <input name="title" placeholder="Мой канал" required></p>
    <p><label>Описание</label>
       <textarea name="description" rows="2"></textarea></p>
    <button class="btn block">Создать</button>
  </form>
</div>
{% endblock %}"""

CHANNEL_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card row">
  <a href="{{ url_for('channels') }}">←</a>
  <div class="avatar sm">📢</div>
  <div style="flex:1">
    <strong>{{ ch.title }}</strong>
    <div class="muted">@{{ ch.name }} · {{ members }} подписчиков</div>
  </div>
</div>
{% if ch.description %}
<div class="card"><p class="muted">{{ ch.description }}</p></div>
{% endif %}
<div class="card row">
  <form method="post" action="{{ url_for('channel_join', name=ch.name) }}">
    <button class="btn">{{ 'Отписаться' if joined else 'Подписаться' }}</button>
  </form>
  {% if me and (me.id == ch.owner_id or me.is_admin) %}
    <form method="post" action="{{ url_for('channel_delete', name=ch.name) }}">
      <button class="btn danger small">Удалить канал</button>
    </form>
  {% endif %}
</div>
{% if me and (me.id == ch.owner_id or me.is_admin) %}
<div class="card">
  <form method="post" action="{{ url_for('channel_post', name=ch.name) }}">
    <textarea name="content" rows="3" placeholder="Пост в канал..." required style="width:100%"></textarea>
    <button class="btn" style="margin-top:8px;">Опубликовать</button>
  </form>
</div>
{% endif %}
{% for p in posts %}
  <div class="card">
    <div class="row">
      <a href="{{ url_for('profile', username=p.username) }}"><strong>@{{ p.username }}</strong></a>
      <span class="muted">{{ p.created_at|fmt_time }}</span>
    </div>
    <p>{{ p.content }}</p>
  </div>
{% else %}
  <div class="card"><p class="muted">Постов в канале пока нет.</p></div>
{% endfor %}
{% endblock %}"""

ADMIN_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card">
  <h2>🛡 Панель создателя</h2>
  <div class="row" style="margin-bottom:10px;">
    <a class="btn ghost small" href="{{ url_for('admin_channels') }}">📢 Управление каналами</a>
  </div>
  <form method="post" action="{{ url_for('admin_give') }}" class="row wrap">
    <input name="username" placeholder="username" required style="flex:1">
    <input name="amount" type="number" placeholder="⭐ (+/−)" required style="width:120px">
    <button class="btn">Выдать</button>
  </form>
</div>
<div class="card">
  {% for u in users %}
    <div class="contact-item">
      <div class="avatar sm">
        {% if u.avatar_data %}<img src="{{ u.avatar_data }}">{% else %}{{ u.avatar_emoji or (u.username[0]|upper) }}{% endif %}
      </div>
      <div style="flex:1">
        <strong>@{{ u.username }}</strong>
        {% if u.is_admin %}<span class="muted">· админ</span>{% endif %}
        <div class="contact-sub">{{ u.phone or "—" }} · {{ u.created_at|fmt_time }}</div>
      </div>
      <span class="muted">{{ u.stars_balance }} ⭐</span>
    </div>
  {% endfor %}
</div>
{% endblock %}"""

ADMIN_CHANNELS_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card">
  <h2>🛡 Каналы — админ</h2>
  <a class="btn ghost" href="{{ url_for('admin_panel') }}">← В админку</a>
</div>
{% for ch in channels %}
  <div class="card row">
    <div class="avatar sm">📢</div>
    <div style="flex:1">
      <strong>{{ ch.title }}</strong>
      <div class="muted">@{{ ch.name }} · владелец @{{ ch.owner_username }} · {{ ch.members }} подп. · {{ ch.posts }} постов</div>
    </div>
    <a class="btn ghost small" href="{{ url_for('channel_view', name=ch.name) }}">Открыть</a>
    <form method="post" action="{{ url_for('admin_channel_delete', cid=ch.id) }}">
      <button class="btn danger small">Удалить</button>
    </form>
  </div>
{% else %}
  <div class="card"><p class="muted">Каналов нет.</p></div>
{% endfor %}
{% endblock %}"""

POST_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card">
  <div class="row">
    <a href="{{ url_for('profile', username=post.username) }}"><strong>@{{ post.username }}</strong></a>
    {% if post.display_name %}<span class="muted">· {{ post.display_name }}</span>{% endif %}
    <span class="muted">{{ post.created_at|fmt_time }}</span>
  </div>
  <p>{{ post.content }}</p>
  <form method="post" action="{{ url_for('toggle_like', post_id=post.id) }}">
    <button class="btn ghost small">{{ '❤️' if post.liked else '🤍' }} {{ post.likes_count }}</button>
  </form>
</div>
<div class="card">
  <h3>Комментарии</h3>
  {% for c in comments %}
    <p><a href="{{ url_for('profile', username=c.username) }}"><strong>@{{ c.username }}</strong></a>
       <span class="muted">{{ c.created_at|fmt_time }}</span><br>{{ c.content }}</p>
  {% else %}
    <p class="muted">Комментариев нет.</p>
  {% endfor %}
  <form method="post">
    <textarea name="content" rows="2" maxlength="500" placeholder="Написать комментарий..." style="width:100%"></textarea>
    <button class="btn" style="margin-top:8px;">Отправить</button>
  </form>
</div>
{% endblock %}"""

SEARCH_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card"><h2>🔍 Поиск: {{ q or "введите запрос" }}</h2></div>
{% if users %}
<div class="card">
  <h3>Люди</h3>
  {% for u in users %}
    <div class="contact-item">
      <div class="avatar sm">{% if u.avatar_data %}<img src="{{ u.avatar_data }}">{% else %}{{ u.avatar_emoji or (u.username[0]|upper) }}{% endif %}</div>
      <div style="flex:1">
        <div class="contact-name">@{{ u.username }}</div>
        {% if u.display_name %}<div class="contact-sub">{{ u.display_name }}</div>{% endif %}
      </div>
      <a class="btn small" href="{{ url_for('profile', username=u.username) }}">Профиль</a>
    </div>
  {% endfor %}
</div>
{% endif %}
{% if posts %}
<div class="card">
  <h3>Посты</h3>
  {% for p in posts %}
    <div class="contact-item">
      <div style="flex:1">
        <div class="contact-name">@{{ p.username }}</div>
        <div class="contact-sub">{{ p.content[:100] }}{% if p.content|length > 100 %}…{% endif %}</div>
      </div>
      <a class="btn small" href="{{ url_for('post_detail', post_id=p.id) }}">Открыть</a>
    </div>
  {% endfor %}
</div>
{% endif %}
{% if q and not users and not posts %}
  <div class="card"><p class="muted">Ничего не найдено.</p></div>
{% endif %}
{% endblock %}"""

CONTACTS_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card">
  <h2>👥 Контакты</h2>
  <form method="get" action="{{ url_for('search') }}" class="row" style="margin-top:10px;">
    <input type="search" name="q" placeholder="Найти @username…" style="flex:1">
    <button class="btn">Найти</button>
  </form>
</div>
<div class="card">
  <h3>Подписки ({{ following|length }})</h3>
  {% for u in following %}
    <div class="contact-item">
      <div class="avatar sm">{% if u.avatar_data %}<img src="{{ u.avatar_data }}">{% else %}{{ u.avatar_emoji or (u.username[0]|upper) }}{% endif %}</div>
      <div style="flex:1">
        <div class="contact-name">@{{ u.username }}</div>
        <div class="contact-sub">{{ u.display_name or u.last_seen|last_seen }}</div>
      </div>
      <a class="btn small" href="{{ url_for('chat_with', username=u.username) }}">Чат</a>
      <a class="btn ghost small" href="{{ url_for('profile', username=u.username) }}">👤</a>
    </div>
  {% else %}
    <p class="muted">Пока ни на кого не подписан.</p>
  {% endfor %}
</div>
<div class="card">
  <h3>Подписчики ({{ followers|length }})</h3>
  {% for u in followers %}
    <div class="contact-item">
      <div class="avatar sm">{% if u.avatar_data %}<img src="{{ u.avatar_data }}">{% else %}{{ u.avatar_emoji or (u.username[0]|upper) }}{% endif %}</div>
      <div style="flex:1">
        <div class="contact-name">@{{ u.username }}</div>
        <div class="contact-sub">{{ u.display_name or u.last_seen|last_seen }}</div>
      </div>
      <a class="btn small" href="{{ url_for('chat_with', username=u.username) }}">Чат</a>
      <a class="btn ghost small" href="{{ url_for('profile', username=u.username) }}">👤</a>
    </div>
  {% else %}
    <p class="muted">Подписчиков пока нет.</p>
  {% endfor %}
</div>
{% endblock %}"""

TRANSACTIONS_HTML = """{% extends "base.html" %}
{% block content %}
<div class="card">
  <h2>История операций</h2>
  <p class="muted">Баланс: <strong>{{ me.stars_balance }} ⭐</strong></p>
</div>
<div class="card">
  {% for t in rows %}
    <div class="contact-item">
      <span class="muted">{{ t.created_at|fmt_time }}</span>
      <strong>{{ '+' if t.amount > 0 else '' }}{{ t.amount }} ⭐</strong>
      <span>{{ t.reason }}</span>
    </div>
  {% else %}
    <p class="muted">Операций нет.</p>
  {% endfor %}
</div>
{% endblock %}"""

TEMPLATES = {
    "base.html": BASE_HTML,
    "feed.html": FEED_HTML,
    "login.html": LOGIN_HTML,
    "register.html": REGISTER_HTML,
    "profile.html": PROFILE_HTML,
    "settings.html": SETTINGS_HTML,
    "shop.html": SHOP_HTML,
    "chat.html": CHAT_HTML,
    "chat_list.html": CHAT_LIST_HTML,
    "channels.html": CHANNELS_HTML,
    "channel_create.html": CHANNEL_CREATE_HTML,
    "channel.html": CHANNEL_HTML,
    "admin.html": ADMIN_HTML,
    "admin_channels.html": ADMIN_CHANNELS_HTML,
    "post.html": POST_HTML,
    "search.html": SEARCH_HTML,
    "contacts.html": CONTACTS_HTML,
    "transactions.html": TRANSACTIONS_HTML,
}

app.jinja_loader = DictLoader(TEMPLATES)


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
