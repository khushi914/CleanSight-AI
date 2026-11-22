import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "cleansight.db"


def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with connect() as c:

        # Create reports table if it does not exist
        c.execute('''
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                category TEXT DEFAULT 'Unclassified',
                latitude REAL,
                longitude REAL,
                image_name TEXT NOT NULL,
                severity INTEGER NOT NULL,
                status TEXT DEFAULT 'Reported',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                ai_results TEXT DEFAULT NULL
            )
        ''')

        # Safely add AI column to existing databases
        columns = [
            row["name"]
            for row in c.execute("PRAGMA table_info(reports)").fetchall()
        ]

        if "ai_results" not in columns:
            c.execute(
                "ALTER TABLE reports ADD COLUMN ai_results TEXT DEFAULT NULL"
            )

    print("Database initialized successfully!")