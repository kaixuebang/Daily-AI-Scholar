# init_db.py
import sqlite3
from pathlib import Path

DB_PATH = Path("data/database.db")

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;

CREATE TABLE IF NOT EXISTS papers (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  title             TEXT,
  paper_id          TEXT,
  doi               TEXT,
  venue             TEXT,
  year              INTEGER,
  citation_count    INTEGER,
  source            TEXT NOT NULL,
  status            TEXT NOT NULL DEFAULT 'unread',
  filename          TEXT NOT NULL,
  file_path         TEXT NOT NULL,
  sha256            TEXT,
  pdf_url           TEXT,
  added_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
  read_at           DATETIME
);

CREATE INDEX IF NOT EXISTS idx_papers_status_added ON papers(status, added_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS uq_papers_sha256 ON papers(sha256);

CREATE TABLE IF NOT EXISTS reading_queue (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  target_date DATE NOT NULL,
  paper_id    INTEGER NOT NULL,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(target_date),
  FOREIGN KEY(paper_id) REFERENCES papers(id)
);

CREATE TABLE IF NOT EXISTS config (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS summaries (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  paper_id     INTEGER NOT NULL,
  run_date     DATE NOT NULL,
  md_path      TEXT NOT NULL,
  html_path    TEXT,
  model_name   TEXT,
  created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(paper_id) REFERENCES papers(id),
  UNIQUE(run_date)
);

CREATE TABLE IF NOT EXISTS daily_runs (
  run_date     DATE PRIMARY KEY,
  selected_by  TEXT,
  paper_id     INTEGER,
  status       TEXT NOT NULL,
  message      TEXT,
  updated_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(paper_id) REFERENCES papers(id)
);
"""

DEFAULT_CONFIG = {
    "keywords": "LLM, Multi-modal",
    "min_citations": "50",
    "year_range": "2023-",
    "only_open_access_pdf": "true",
    "gemini_model": "gemini-2.5-flash",
    "email_to": "harrycn2005@163.com",
}

def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(SCHEMA)
        for k, v in DEFAULT_CONFIG.items():
            conn.execute(
                "INSERT OR IGNORE INTO config(key,value) VALUES(?,?)",
                (k, v),
            )
        conn.commit()
    print(f"Initialized DB at: {DB_PATH}")

if __name__ == "__main__":
    main()

