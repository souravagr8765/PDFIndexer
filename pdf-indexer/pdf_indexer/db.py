import sys

try:
    # Attempt to load the standalone binary extension first (Alternative to system libsqlite3)
    import pysqlite3 as sqlite3
except ImportError:
    # Fallback to the standard built-in sqlite3 which relies on the system library
    try:
        import sqlite3
    except ImportError as e:
        if "libsqlite3.so" in str(e):
            print("\n[ERROR] SQLite3 shared library not found.", file=sys.stderr)
            print("To fix this without using pacman, run this command in your terminal:", file=sys.stderr)
            print("  pip install pysqlite3-binary", file=sys.stderr)
            print("\nAlternatively, install the system sqlite package:", file=sys.stderr)
            print("  Termux Glibc: pacman -Sy glibc-sqlite", file=sys.stderr)
            sys.exit(1)
        raise
from pathlib import Path
from typing import List, Dict, Any
import datetime

DB_PATH = Path(__file__).resolve().parent.parent / "knowledge.db"

def get_connection():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Create main table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pdfs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            folder_path TEXT NOT NULL,
            full_path TEXT UNIQUE NOT NULL,
            mtime REAL NOT NULL,
            page_count INTEGER,
            text_length INTEGER,
            used_ocr BOOLEAN,
            extracted_text TEXT,
            processed_at TIMESTAMP
        )
    """)
    
    # Create FTS5 virtual table for full-text search
    cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS pdfs_fts USING fts5(
            filename,
            extracted_text,
            content='pdfs',
            content_rowid='id'
        )
    """)

    # Triggers for FTS
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS pdfs_ai AFTER INSERT ON pdfs BEGIN
            INSERT INTO pdfs_fts(rowid, filename, extracted_text) 
            VALUES (new.id, new.filename, new.extracted_text);
        END;
    """)
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS pdfs_ad AFTER DELETE ON pdfs BEGIN
            INSERT INTO pdfs_fts(pdfs_fts, rowid, filename, extracted_text) 
            VALUES('delete', old.id, old.filename, old.extracted_text);
        END;
    """)
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS pdfs_au AFTER UPDATE ON pdfs BEGIN
            INSERT INTO pdfs_fts(pdfs_fts, rowid, filename, extracted_text) 
            VALUES('delete', old.id, old.filename, old.extracted_text);
            INSERT INTO pdfs_fts(rowid, filename, extracted_text) 
            VALUES (new.id, new.filename, new.extracted_text);
        END;
    """)
    
    conn.commit()
    conn.close()

def upsert_pdf(
    filename: str,
    folder_path: str,
    full_path: str,
    mtime: float,
    page_count: int,
    text_length: int,
    used_ocr: bool,
    extracted_text: str
):
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id, mtime FROM pdfs WHERE full_path = ?", (full_path,))
    row = cursor.fetchone()
    
    now = datetime.datetime.now().isoformat()
    
    if row:
        record_id, db_mtime = row
        if mtime > db_mtime:
            # Update only if mtime is newer
            cursor.execute("""
                UPDATE pdfs SET
                    filename = ?, folder_path = ?, mtime = ?,
                    page_count = ?, text_length = ?, used_ocr = ?,
                    extracted_text = ?, processed_at = ?
                WHERE full_path = ?
            """, (filename, folder_path, mtime, page_count, text_length, used_ocr, extracted_text, now, full_path))
    else:
        # Insert
        cursor.execute("""
            INSERT INTO pdfs (
                filename, folder_path, full_path, mtime, 
                page_count, text_length, used_ocr, extracted_text, processed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (filename, folder_path, full_path, mtime, page_count, text_length, used_ocr, extracted_text, now))
        
    conn.commit()
    conn.close()

def get_pdfs_in_folder(folder_path: str) -> List[Dict[str, Any]]:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM pdfs WHERE folder_path = ?", (folder_path,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def search_pdfs(query: str) -> List[Dict[str, Any]]:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.full_path, p.filename, snippet(pdfs_fts, -1, '<b>', '</b>', '...', 64) as snippet
        FROM pdfs_fts f
        JOIN pdfs p ON p.id = f.rowid
        WHERE pdfs_fts MATCH ?
        ORDER BY rank
    """, (query,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
