"""Общее для всех шагов: где лежит база и какие в ней таблицы."""

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB = DATA / "demo.db"            # собранные опен-коллы; пересоздаётся при каждом прогоне
USER_DB = DATA / "user.db"       # отметки пользователя; прогон их не трогает

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (      -- шаг 1: записи источников как есть
    channel   TEXT NOT NULL,
    post_id   INTEGER NOT NULL,
    published TEXT NOT NULL,            -- ГГГГ-ММ-ДД
    text      TEXT NOT NULL,
    links     TEXT NOT NULL,            -- адреса из записи, по одному в строке
    PRIMARY KEY (channel, post_id)
);
CREATE TABLE IF NOT EXISTS calls (      -- шаг 2: записи, похожие на опен-колл, и то, что нашли правила
    channel    TEXT NOT NULL,
    post_id    INTEGER NOT NULL,
    deadline   TEXT NOT NULL,           -- ГГГГ-ММ-ДД или пусто
    open_ended INTEGER NOT NULL,        -- 1 — заявки принимают постоянно
    fee        TEXT NOT NULL,
    PRIMARY KEY (channel, post_id)
);
CREATE TABLE IF NOT EXISTS llm (        -- шаг 3: ответы модели
    channel TEXT NOT NULL,
    post_id INTEGER NOT NULL,
    answer  TEXT NOT NULL,              -- JSON с полями
    PRIMARY KEY (channel, post_id)
);
CREATE TABLE IF NOT EXISTS items (      -- шаг 4: карточки, которые видит пользователь
    key       TEXT PRIMARY KEY,
    title     TEXT, organizer TEXT, category TEXT,
    deadline  TEXT, term TEXT,          -- term: 'без срока' для постоянного набора
    fee       TEXT, media TEXT, audience TEXT,
    place     TEXT, scope TEXT,         -- scope: 'ru' или 'intl'
    gives     TEXT, form TEXT,
    posts     TEXT,                     -- все записи об этом опен-колле, по одной в строке
    text      TEXT, published TEXT
);
"""


def connect():
    DATA.mkdir(exist_ok=True)
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db
