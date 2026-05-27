# /data

Holds the SQLite file (`sentinel.db`) and seed script (Bahar — E2-T2).

Run `pnpm seed` from repo root (or `python data/seed_db.py` directly) to rebuild the DB from scratch.

The `.db` file in this directory IS committed (per BACKLOG.md tech stack note: "Single DB file checked into repo"). Stray `.db` files elsewhere are gitignored.
