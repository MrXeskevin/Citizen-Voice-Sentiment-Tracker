import sqlite3
import pandas as pd
from datetime import datetime
import json
import os
import hashlib

DB_PATH = "feedback.db"

def get_connection():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            audio_hash TEXT,
            original_text TEXT NOT NULL,
            english_translation TEXT NOT NULL,
            sentiment_score REAL NOT NULL,
            category TEXT NOT NULL,
            urgency TEXT NOT NULL,
            key_entities TEXT,
            acknowledged BOOLEAN DEFAULT 0
        )
    ''')
    # Use PRAGMA table_info to safely update older schema if it exists
    cursor.execute("PRAGMA table_info(reports)")
    columns = [row[1] for row in cursor.fetchall()]
    if 'audio_hash' not in columns:
        cursor.execute("ALTER TABLE reports ADD COLUMN audio_hash TEXT")
    if 'key_entities' not in columns:
        cursor.execute("ALTER TABLE reports ADD COLUMN key_entities TEXT")
    if 'acknowledged' not in columns:
        cursor.execute("ALTER TABLE reports ADD COLUMN acknowledged BOOLEAN DEFAULT 0")
        
    conn.commit()
    conn.close()

def insert_report(original_text, translation, sentiment_score, category, urgency, audio_hash=None, key_entities=None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO reports (audio_hash, original_text, english_translation, sentiment_score, category, urgency, key_entities, acknowledged)
        VALUES (?, ?, ?, ?, ?, ?, ?, 0)
    ''', (audio_hash, original_text, translation, sentiment_score, category, urgency, key_entities))
    conn.commit()
    conn.close()

def fetch_reports():
    conn = get_connection()
    query = "SELECT * FROM reports ORDER BY timestamp DESC"
    df = pd.read_sql_query(query, conn)
    # Ensure timestamp is datetime type for moving average calculations
    if not df.empty:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
    conn.close()
    return df

def fetch_high_urgency_reports(limit=10, unacknowledged_only=False):
    conn = get_connection()
    condition = "WHERE urgency = 'High'"
    if unacknowledged_only:
        condition += " AND acknowledged = 0"
    query = f"SELECT id, timestamp, english_translation, category, sentiment_score FROM reports {condition} ORDER BY timestamp DESC LIMIT {limit}"
    df = pd.read_sql_query(query, conn)
    if not df.empty:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
    conn.close()
    return df

def acknowledge_report(report_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE reports SET acknowledged = 1 WHERE id = ?", (report_id,))
    conn.commit()
    conn.close()
