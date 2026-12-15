"""SQLite storage layer for quizroom-forge."""

import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
DEFAULT_DB = os.path.join(INSTANCE_DIR, "quizroom.sqlite3")

SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms (
    code TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    host_name TEXT NOT NULL DEFAULT "",
    host_token TEXT NOT NULL,
    pack TEXT NOT NULL DEFAULT "",
    status TEXT NOT NULL DEFAULT "lobby",
    round_no INTEGER NOT NULL DEFAULT 1,
    current_qid INTEGER,
    started_ms INTEGER,
    deadline_ms INTEGER,
    duration_ms INTEGER NOT NULL DEFAULT 20000,
    base_points INTEGER NOT NULL DEFAULT 1000,
    speed_bonus INTEGER NOT NULL DEFAULT 1,
    shuffle INTEGER NOT NULL DEFAULT 1,
    allow_late_join INTEGER NOT NULL DEFAULT 0,
    created_ms INTEGER NOT NULL,
    updated_ms INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_code TEXT NOT NULL,
    qno INTEGER NOT NULL,
    prompt TEXT NOT NULL,
    choices TEXT NOT NULL,
    correct_index INTEGER NOT NULL,
    explanation TEXT NOT NULL DEFAULT "",
    points INTEGER NOT NULL DEFAULT 1000,
    FOREIGN KEY (room_code) REFERENCES rooms (code)
);

CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_code TEXT NOT NULL,
    name TEXT NOT NULL,
    token TEXT NOT NULL,
    score INTEGER NOT NULL DEFAULT 0,
    streak INTEGER NOT NULL DEFAULT 0,
    best_streak INTEGER NOT NULL DEFAULT 0,
    correct INTEGER NOT NULL DEFAULT 0,
    wrong INTEGER NOT NULL DEFAULT 0,
    joined_ms INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_code TEXT NOT NULL,
    qid INTEGER NOT NULL,
    player_id INTEGER NOT NULL,
    choice_index INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    ms_taken INTEGER NOT NULL DEFAULT 0,
    points INTEGER NOT NULL DEFAULT 0,
    bonus INTEGER NOT NULL DEFAULT 0,
    answered_ms INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_questions_room ON questions (room_code);
CREATE INDEX IF NOT EXISTS idx_players_room ON players (room_code);
CREATE INDEX IF NOT EXISTS idx_answers_room ON answers (room_code);
"""


def db_path():
    """Return the path of the SQLite file the app should use."""
    return os.environ.get("QUIZROOM_DB") or DEFAULT_DB


def connect(path=None):
    """Open a SQLite connection with row access by column name."""
    path = path or db_path()
    folder = os.path.dirname(os.path.abspath(path))
    if folder and not os.path.isdir(folder):
        os.makedirs(folder, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path=None):
    """Create the schema when it is missing."""
    conn = connect(path)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
