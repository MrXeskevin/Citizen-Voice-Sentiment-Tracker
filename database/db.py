import os
import json
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy import create_engine, Column, Integer, String, Text, Float, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker

# -----------------------------------------------------------------------------
# Configuration and Setup
# -----------------------------------------------------------------------------

# load_dotenv reads variables from a .env file into the system environment.
# This prevents hardcoding sensitive secrets (like API keys) directly in code.
load_dotenv()

# We need to decide where to store our SQLite database file.
# __file__ gives us the path to this specific file (db.py).
# os.path.dirname(__file__) gets the directory of db.py (i.e., the 'database' folder).
# os.path.join paths them together so DB_PATH is something like: "/path/to/.../database/cvst.db"
DB_PATH = os.path.join(os.path.dirname(__file__), 'cvst.db')

# create_engine connects to the database. The connection string tells SQLAlchemy
# what kind of database we're connecting to. "sqlite:///" specifies a local SQLite file.
engine = create_engine(f"sqlite:///{DB_PATH}")

# SessionLocal is a factory for creating individual connections to the database.
# Think of each Session as an individual conversation between Python and the database.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base is a template class from SQLAlchemy. 
# Our custom models (like FeedbackEntry) will inherit from this so SQLAlchemy knows
# they represent tables in the database.
Base = declarative_base()

# -----------------------------------------------------------------------------
# Database Models
# -----------------------------------------------------------------------------

class FeedbackEntry(Base):
    """
    SQLAlchemy model representing a piece of citizen feedback.
    This class maps directly to the 'feedback_entries' table in our SQLite database.
    """
    # The actual table name in SQL
    __tablename__ = 'feedback_entries'

    # The columns in our table.
    # Primary Key means this is a unique identifier (1, 2, 3...) for each row.
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # default=datetime.utcnow automatically fills this field with the current time if we don't provide it
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Optional fields (nullable=True means they are allowed to be empty/NULL)
    location = Column(String, nullable=True)
    language_code = Column(String, nullable=True)  # e.g., 'lug', 'nyn', 'en'
    
    # We never store the actual audio file path here for privacy reasons;
    # instead, we calculate a secure "hash" of the audio to use as a generic fingerprint.
    audio_file_hash = Column(String)
    
    # Store long text strings for transcriptions.
    transcript_local = Column(Text)
    transcript_en = Column(Text)
    
    # Sentiment score ranging from -1.0 (very negative) to 1.0 (very positive).
    sentiment_score = Column(Float)
    
    # Structured categorizations returned by our LLM
    category = Column(String)  # 'Health', 'Water', 'Education', etc.
    urgency = Column(String)   # 'Low', 'Medium', 'High'
    summary_en = Column(Text)  # A single concise English sentence describing the problem.
    
    # SQLAlchemy's basic fields don't have "List" or "Dictionary", so we store 
    # lists (like named places/people) as JSON strings (Text field).
    key_entities = Column(Text)
    
    # A bit flag acting as a boolean. 0 = unreviewed/open, 1 = reviewed by an official.
    is_reviewed = Column(Integer, default=0)


# -----------------------------------------------------------------------------
# Database Functions
# -----------------------------------------------------------------------------

def init_db():
    """
    Creates the database tables if they do not exist.
    Call this once when the application starts. 
    It checks engine, finds missing tables, and runs the literal CREATE TABLE SQL commands.
    """
    Base.metadata.create_all(bind=engine)

def save_feedback(data: dict):
    """
    Accepts a dictionary, creates a FeedbackEntry object, and commits it to the database.
    This is what we use in our pipeline after we finish analyzing the user's voice note.
    """
    # Open a conversation with the database.
    db = SessionLocal()
    try:
        # Create an instance of our FeedbackEntry model using data from the dictionary
        entry = FeedbackEntry(
            # .get() is safe; it returns None if the key is missing from the dictionary
            location=data.get('location'),
            language_code=data.get('language_code'),
            audio_file_hash=data.get('audio_file_hash'),
            transcript_local=data.get('transcript_local'),
            transcript_en=data.get('transcript_en'),
            sentiment_score=data.get('sentiment_score'),
            category=data.get('category'),
            urgency=data.get('urgency'),
            summary_en=data.get('summary_en'),
            # Convert a Python list of entities into a JSON string to store in the database Text column.
            key_entities=json.dumps(data.get('key_entities', [])) if isinstance(data.get('key_entities'), list) else data.get('key_entities'),
        )
        # Stage the entry to be saved
        db.add(entry)
        # Finalize the transaction and actually write the row down.
        db.commit()
    except Exception as e:
        # If anything goes wrong, undo (rollback) any partial changes so the database isn't corrupted.
        db.rollback()
        # Raise the error again so the rest of the application knows the save failed.
        raise e
    finally:
        # ALWAYS close the connection after we're done, whether it succeeded or failed.
        db.close()

def get_all_feedback():
    """
    Returns all records as a list of dictionaries.
    This is used by the front-end dashboard to display the metrics and charts.
    """
    db = SessionLocal()
    try:
        # Send a "SELECT * FROM feedback_entries" query
        records = db.query(FeedbackEntry).all()
        
        # We transform the SQLAlchemy 'FeedbackEntry' objects back into standard
        # Python dictionaries, because Streamlit and APIs generally expect dicts/JSON.
        return [
            {
                'id': r.id,
                'timestamp': r.timestamp,
                'location': r.location,
                'language_code': r.language_code,
                'audio_file_hash': r.audio_file_hash,
                'transcript_local': r.transcript_local,
                'transcript_en': r.transcript_en,
                'sentiment_score': r.sentiment_score,
                'category': r.category,
                'urgency': r.urgency,
                'summary_en': r.summary_en,
                # Convert the JSON string back into a Python list
                'key_entities': json.loads(r.key_entities) if r.key_entities else [],
                'is_reviewed': r.is_reviewed
            }
            # List comprehension: do this for every 'r' (record) in the database result list
            for r in records
        ]
    finally:
        db.close()

def get_high_urgency_unreviewed():
    """
    Returns only records where urgency is 'High' and is_reviewed is 0.
    Used for the dashboard's "Alerts" section so officials see critical issues first.
    """
    db = SessionLocal()
    try:
        # We apply filters directly inside the db query. 
        # This resolves to "SELECT * FROM feedback_entries WHERE urgency='High' AND is_reviewed=0"
        records = db.query(FeedbackEntry).filter(
            FeedbackEntry.urgency == 'High',
            FeedbackEntry.is_reviewed == 0
        ).all()
        
        # Similar logic to get_all_feedback(), convert each object in the results into a dict.
        return [
            {
                'id': r.id,
                'timestamp': r.timestamp,
                'location': r.location,
                'language_code': r.language_code,
                'audio_file_hash': r.audio_file_hash,
                'transcript_local': r.transcript_local,
                'transcript_en': r.transcript_en,
                'sentiment_score': r.sentiment_score,
                'category': r.category,
                'urgency': r.urgency,
                'summary_en': r.summary_en,
                'key_entities': json.loads(r.key_entities) if r.key_entities else [],
                'is_reviewed': r.is_reviewed
            }
            for r in records
        ]
    finally:
        db.close()

def mark_as_reviewed(record_id: int):
    """
    Sets is_reviewed to 1 for the designated record_id.
    This triggers when an official clicks "Acknowledge" on an alert.
    """
    db = SessionLocal()
    try:
        # Find the single record matching the given ID. .first() stops searching after it finds one.
        record = db.query(FeedbackEntry).filter(FeedbackEntry.id == record_id).first()
        if record:
            # Modify the attribute on the Python object.
            record.is_reviewed = 1
            # Commit the transaction so SQLAlchemy updates the record inside SQLite.
            db.commit()
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()
