# Dailies

A tiny self-hosted page with all my daily games, links to them, and a checklist that resets every day.

- Click a game to open it in a new tab (that also marks it played; uncheck if you bail)
- Progress bar and per-game streaks
- **Edit** mode to add, edit, remove, and drag-reorder games
- Flask + SQLite, one container, data lives in `./data/games.db`

## Run locally

```bash
pip install -r requirements.txt
python app.py
# http://localhost:5050
```

## Run with Docker

```bash
docker-compose up -d --build
```

The day rolls over at local midnight based on `TZ_NAME` (default `America/New_York`).

## Behind Caddy

```
dailies.example.com {
    reverse_proxy http://<container-ip>:5050
}
```

There is no auth, so keep it on the LAN / tailnet or put it behind something.

## API

| Method | Path | Body |
| --- | --- | --- |
| GET | `/api/games` | |
| POST | `/api/games` | `{name, url, emoji}` |
| PATCH | `/api/games/<id>` | any of `{name, url, emoji}` |
| DELETE | `/api/games/<id>` | |
| POST | `/api/games/<id>/play` | `{played: true/false}` or empty to toggle |
| POST | `/api/order` | `{ids: [...]}` |

## Roadmap

- [ ] Part 2: paste share results, parse per game, stats
