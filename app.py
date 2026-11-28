import os
import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from flask import Flask, g, jsonify, render_template, request

app = Flask(__name__)

DB = os.environ.get("DB_PATH", "data/games.db")
TZ = ZoneInfo(os.environ.get("TZ_NAME", "America/New_York"))

# starter list, only used when the db is empty. delete whatever in the ui
SEED = [
    ("Zip", "https://www.linkedin.com/games/zip", "〰️"),
    ("Pinpoint", "https://www.linkedin.com/games/pinpoint", "📍"),
    ("The Mini", "https://www.nytimes.com/crosswords/game/mini", "✏️"),
    ("Clues by Sam", "https://cluesbysam.com", "🕵️"),
    ("Murdle", "https://murdle.com", "🔪"),
    ("Krillion", "https://krillion.io", "🦐"),
    ("Noillirk", "https://playdaily.org/noillirk", "🎈"),
    ("Plain", "https://playplain.app", "✈️"),
    ("Songdle", "https://statt-land-song.ch/songdle", "🎵"),
]


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(e):
    c = g.pop("db", None)
    if c is not None:
        c.close()


def init():
    d = os.path.dirname(DB)
    if d:
        os.makedirs(d, exist_ok=True)
    c = sqlite3.connect(DB)
    c.executescript("""
        create table if not exists games (
            id integer primary key autoincrement,
            name text not null,
            url text not null,
            emoji text not null default '',
            pos integer not null default 0
        );
        -- one row per game per day you played it. streaks + part 2 hang off this
        create table if not exists plays (
            game_id integer not null references games(id) on delete cascade,
            day text not null,
            primary key (game_id, day)
        );
    """)
    n = c.execute("select count(*) from games").fetchone()[0]
    if n == 0:
        for i, s in enumerate(SEED):
            c.execute("insert into games (name, url, emoji, pos) values (?, ?, ?, ?)", (s[0], s[1], s[2], i))
    c.commit()
    c.close()


def today():
    return datetime.now(TZ).date()


def streak(days, t):
    # if you havent played yet today the streak still counts from yesterday
    d = t if t.isoformat() in days else t - timedelta(days=1)
    n = 0
    while d.isoformat() in days:
        n += 1
        d = d - timedelta(days=1)
    return n


def fix_url(u):
    u = (u or "").strip()
    if u and not (u.startswith("http://") or u.startswith("https://")):
        u = "https://" + u
    return u


def bad(msg, code=400):
    return jsonify({"error": msg}), code


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/games")
def list_games():
    t = today()
    rows = db().execute("select * from games order by pos, id").fetchall()
    cutoff = (t - timedelta(days=400)).isoformat()  # plenty for streaks
    ps = db().execute("select game_id, day from plays where day >= ?", (cutoff,)).fetchall()
    by = {}
    for p in ps:
        by.setdefault(p["game_id"], set()).add(p["day"])
    out = []
    for r in rows:
        days = by.get(r["id"], set())
        out.append({
            "id": r["id"],
            "name": r["name"],
            "url": r["url"],
            "emoji": r["emoji"],
            "played": t.isoformat() in days,
            "streak": streak(days, t),
        })
    return jsonify({"today": t.isoformat(), "games": out})


@app.post("/api/games")
def add_game():
    j = request.get_json(silent=True) or {}
    name = (j.get("name") or "").strip()
    url = fix_url(j.get("url"))
    if not name or not url:
        return bad("name and url are required")
    c = db()
    mx = c.execute("select coalesce(max(pos), -1) from games").fetchone()[0]
    cur = c.execute(
        "insert into games (name, url, emoji, pos) values (?, ?, ?, ?)",
        (name, url, (j.get("emoji") or "").strip(), mx + 1),
    )
    c.commit()
    return jsonify({"id": cur.lastrowid}), 201


@app.patch("/api/games/<int:gid>")
def edit_game(gid):
    j = request.get_json(silent=True) or {}
    c = db()
    r = c.execute("select * from games where id = ?", (gid,)).fetchone()
    if not r:
        return bad("no such game", 404)
    name = (j.get("name", r["name"]) or "").strip()
    url = fix_url(j.get("url", r["url"]))
    emoji = (j.get("emoji", r["emoji"]) or "").strip()
    if not name or not url:
        return bad("name and url cant be empty")
    c.execute("update games set name = ?, url = ?, emoji = ? where id = ?", (name, url, emoji, gid))
    c.commit()
    return jsonify({"ok": True})


@app.delete("/api/games/<int:gid>")
def del_game(gid):
    c = db()
    c.execute("delete from games where id = ?", (gid,))
    c.commit()
    return jsonify({"ok": True})


@app.post("/api/games/<int:gid>/play")
def play(gid):
    # body {"played": true/false}, leave it out to just toggle
    j = request.get_json(silent=True) or {}
    c = db()
    if not c.execute("select 1 from games where id = ?", (gid,)).fetchone():
        return bad("no such game", 404)
    t = today().isoformat()
    has = c.execute("select 1 from plays where game_id = ? and day = ?", (gid, t)).fetchone() is not None
    want = j.get("played", not has)
    if want and not has:
        c.execute("insert into plays (game_id, day) values (?, ?)", (gid, t))
    elif not want and has:
        c.execute("delete from plays where game_id = ? and day = ?", (gid, t))
    c.commit()
    # print("play " + str(gid) + " -> " + str(want))
    return jsonify({"played": bool(want)})


@app.post("/api/order")
def reorder():
    j = request.get_json(silent=True) or {}
    ids = j.get("ids") or []
    c = db()
    for i, gid in enumerate(ids):
        c.execute("update games set pos = ? where id = ?", (i, int(gid)))
    c.commit()
    return jsonify({"ok": True})


init()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5050")), debug=True)
