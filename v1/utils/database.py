import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

# Database path - save in database folder in root directory
DATA_FOLDER = "database"
if not os.path.exists(DATA_FOLDER):
    os.makedirs(DATA_FOLDER)

DB_PATH = os.path.join(DATA_FOLDER, "database.db")

def init_db():
    """Initialize the database with tables for students and admins"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create students table
    # Create students table for student login accounts
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            face_encoding BLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create face_students table for face recognition
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS face_students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT NOT NULL,
            roll_number TEXT NOT NULL,
            face_encoding BLOB NOT NULL,
            photo_path TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create attendance_records table for face recognition attendance
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS attendance_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            student_id INTEGER NOT NULL,
            student_name TEXT NOT NULL,
            roll_number TEXT NOT NULL,
            confidence REAL NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES face_students(id) ON DELETE CASCADE,
            UNIQUE(session_id, student_id)
        )
    ''')
    
    # Create admins table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create sessions table for monitoring sessions
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT UNIQUE NOT NULL,
            classroom_name TEXT,
            instructor_name TEXT,
            start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_time TIMESTAMP,
            status TEXT DEFAULT 'active'
        )
    ''')
    
    # Create frame data table for detailed frame information
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS frame_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            student_id INTEGER,
            behavior TEXT,
            confidence REAL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    ''')
    
    # Create analytics snapshots table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS analytics_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            total_students INTEGER,
            attentive_count INTEGER,
            distracted_count INTEGER,
            using_phone_count INTEGER,
            attention_percentage REAL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        )
    ''')
    
    # Create live_sessions table for live detection sessions
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS live_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT UNIQUE NOT NULL,
            session_name TEXT,
            mode TEXT,
            start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_time TIMESTAMP,
            frame_count INTEGER,
            status TEXT DEFAULT 'active'
        )
    ''')
    
    # Create live_detections table for live detection behavior records
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS live_detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            behavior TEXT,
            count INTEGER,
            avg_confidence REAL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES live_sessions(session_id) ON DELETE CASCADE
        )
    ''')
    
    # Create classrooms table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS classrooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            classroom_name TEXT UNIQUE NOT NULL,
            description TEXT,
            share_code TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create classroom_students table (links students to classrooms)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS classroom_students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            classroom_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (classroom_id) REFERENCES classrooms(id) ON DELETE CASCADE,
            FOREIGN KEY (student_id) REFERENCES face_students(id) ON DELETE CASCADE,
            UNIQUE(classroom_id, student_id)
        )
    ''')
    
    # Create session_attendance table for tracking attendance per session
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS session_attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            classroom_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            student_name TEXT NOT NULL,
            roll_number TEXT NOT NULL,
            is_present BOOLEAN DEFAULT 0,
            confidence REAL,
            marked_at TIMESTAMP,
            FOREIGN KEY (classroom_id) REFERENCES classrooms(id) ON DELETE CASCADE,
            FOREIGN KEY (student_id) REFERENCES face_students(id) ON DELETE CASCADE,
            UNIQUE(session_id, student_id)
        )
    ''')
    
    # Add classroom_id to sessions table if not exists
    cursor.execute("PRAGMA table_info(sessions)")
    columns = [column[1] for column in cursor.fetchall()]
    if 'classroom_id' not in columns:
        cursor.execute('ALTER TABLE sessions ADD COLUMN classroom_id INTEGER')
    if 'session_name' not in columns:
        cursor.execute('ALTER TABLE sessions ADD COLUMN session_name TEXT')
    if 'date' not in columns:
        cursor.execute('ALTER TABLE sessions ADD COLUMN date DATE')
    if 'average_fps' not in columns:
        cursor.execute('ALTER TABLE sessions ADD COLUMN average_fps REAL')
    if 'total_frames' not in columns:
        cursor.execute('ALTER TABLE sessions ADD COLUMN total_frames INTEGER')
    
    # Add video_source to sessions table if not exists
    if 'video_source' not in columns:
        cursor.execute('ALTER TABLE sessions ADD COLUMN video_source TEXT')
    
    # Create behavior_analytics table for storing behavior data per session
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS behavior_analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            behavior TEXT NOT NULL,
            count INTEGER DEFAULT 0,
            percentage REAL DEFAULT 0.0,
            avg_confidence REAL DEFAULT 0.0,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        )
    ''')
    
    conn.commit()
    conn.close()
    print("Database initialized successfully")

def migrate_face_students_table():
    """Migrate face_students table to remove UNIQUE constraint from roll_number"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if the table needs migration by checking if roll_number has UNIQUE constraint
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='face_students'")
        result = cursor.fetchone()
        
        if result and 'roll_number TEXT UNIQUE' in result[0]:
            print("Migrating face_students table to remove UNIQUE constraint from roll_number...")
            
            # Create new table without UNIQUE constraint
            cursor.execute('''
                CREATE TABLE face_students_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_name TEXT NOT NULL,
                    roll_number TEXT NOT NULL,
                    face_encoding BLOB NOT NULL,
                    photo_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Copy data from old table to new table
            cursor.execute('''
                INSERT INTO face_students_new (id, student_name, roll_number, face_encoding, photo_path, created_at, updated_at)
                SELECT id, student_name, roll_number, face_encoding, photo_path, created_at, updated_at
                FROM face_students
            ''')
            
            # Drop old table
            cursor.execute('DROP TABLE face_students')
            
            # Rename new table to original name
            cursor.execute('ALTER TABLE face_students_new RENAME TO face_students')
            
            conn.commit()
            print("Migration completed successfully")
        else:
            print("face_students table already migrated or doesn't need migration")
        
        conn.close()
        return True
    except Exception as e:
        print(f"Error migrating face_students table: {e}")
        return False

def migrate_students_table():
    """Migrate students table to new schema with full_name, email, username, password"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check current schema
        cursor.execute("PRAGMA table_info(students)")
        columns = [col[1] for col in cursor.fetchall()]
        
        # Check if migration is needed
        if 'full_name' not in columns:
            print("Migrating students table to new schema...")
            
            # Create new table with correct schema
            cursor.execute('''
                CREATE TABLE students_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL,
                    face_encoding BLOB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Note: Old data cannot be migrated as schema is completely different
            # Drop old table
            cursor.execute('DROP TABLE students')
            
            # Rename new table
            cursor.execute('ALTER TABLE students_new RENAME TO students')
            
            conn.commit()
            print("Students table migration completed successfully")
        else:
            print("students table already has correct schema")
        
        conn.close()
        return True
    except Exception as e:
        print(f"Error migrating students table: {e}")
        return False

def migrate_classrooms_table():
    """Add share_code column to classrooms table if it doesn't exist"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if share_code column exists
        cursor.execute("PRAGMA table_info(classrooms)")
        columns = [col[1] for col in cursor.fetchall()]
        
        if 'share_code' not in columns:
            print("Adding share_code column to classrooms table...")
            # Add column without UNIQUE constraint
            cursor.execute('ALTER TABLE classrooms ADD COLUMN share_code TEXT')
            conn.commit()
            print("Classrooms table migration completed successfully")
        else:
            print("classrooms table already has share_code column")
        
        # Create unique index on share_code (allows NULL values)
        try:
            cursor.execute('''
                CREATE UNIQUE INDEX IF NOT EXISTS idx_classroom_share_code 
                ON classrooms(share_code) 
                WHERE share_code IS NOT NULL
            ''')
            conn.commit()
        except Exception as e:
            print(f"Note: Could not create unique index on share_code: {e}")
        
        conn.close()
        return True
    except Exception as e:
        print(f"Error migrating classrooms table: {e}")
        return False
        return False

def register_user(full_name, email, username, password, role):
    """Register a new user (student or admin)"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        hashed_password = generate_password_hash(password)
        table = "students" if role == "student" else "admins"
        
        cursor.execute(f'''
            INSERT INTO {table} (full_name, email, username, password)
            VALUES (?, ?, ?, ?)
        ''', (full_name, email, username, hashed_password))
        
        conn.commit()
        conn.close()
        return True, "Registration successful"
    except sqlite3.IntegrityError as e:
        if "email" in str(e):
            return False, "Email already exists"
        elif "username" in str(e):
            return False, "Username already exists"
        return False, "Registration failed"
    except Exception as e:
        return False, str(e)

def login_user(username, password, role):
    """Authenticate a user and return user data if successful"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        table = "students" if role == "student" else "admins"
        cursor.execute(f'SELECT id, full_name, email, username, password FROM {table} WHERE username = ?', (username,))
        user = cursor.fetchone()
        conn.close()
        
        if user and check_password_hash(user[4], password):
            return True, {
                "id": user[0],
                "full_name": user[1],
                "email": user[2],
                "username": user[3],
                "role": role
            }
        return False, "Invalid username or password"
    except Exception as e:
        return False, str(e)

def get_user_by_id(user_id, role):
    """Get user information by ID"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        table = "students" if role == "student" else "admins"
        cursor.execute(f'SELECT id, full_name, email, username FROM {table} WHERE id = ?', (user_id,))
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return {
                "id": user[0],
                "full_name": user[1],
                "email": user[2],
                "username": user[3]
            }
        return None
    except Exception as e:
        return None

def get_dashboard_statistics():
    """Get statistics for admin dashboard"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Total classrooms
        cursor.execute('SELECT COUNT(*) FROM classrooms')
        total_classrooms = cursor.fetchone()[0]
        
        # Total students across all classrooms (count from classroom_students)
        cursor.execute('SELECT COUNT(DISTINCT student_id) FROM classroom_students')
        total_students = cursor.fetchone()[0] or 0
        
        # Total sessions
        cursor.execute('SELECT COUNT(*) FROM sessions')
        total_sessions = cursor.fetchone()[0]
        
        # Active sessions
        cursor.execute("SELECT COUNT(*) FROM sessions WHERE status = 'active'")
        active_sessions = cursor.fetchone()[0]
        
        # Completed sessions
        cursor.execute("SELECT COUNT(*) FROM sessions WHERE status = 'completed'")
        completed_sessions = cursor.fetchone()[0]
        
        # Most recent session
        cursor.execute('''
            SELECT s.session_name, c.classroom_name, s.start_time 
            FROM sessions s
            LEFT JOIN classrooms c ON s.classroom_id = c.id
            ORDER BY s.start_time DESC
            LIMIT 1
        ''')
        recent_session = cursor.fetchone()
        last_activity = recent_session[2] if recent_session else None
        
        conn.close()
        
        return {
            'total_classrooms': total_classrooms,
            'total_students': total_students,
            'total_sessions': total_sessions,
            'active_sessions': active_sessions,
            'completed_sessions': completed_sessions,
            'last_activity': last_activity
        }
    except Exception as e:
        print(f"[ERROR] Failed to get dashboard statistics: {e}")
        import traceback
        traceback.print_exc()
        return {
            'total_classrooms': 0,
            'total_students': 0,
            'total_sessions': 0,
            'active_sessions': 0,
            'completed_sessions': 0,
            'last_activity': None
        }

def get_all_admins():
    """Get all admins"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, full_name, email, username, created_at FROM admins ORDER BY created_at DESC')
        admins = cursor.fetchall()
        conn.close()
        
        return [
            {
                "id": a[0],
                "full_name": a[1],
                "email": a[2],
                "username": a[3],
                "created_at": a[4]
            }
            for a in admins
        ]
    except Exception as e:
        return []

def save_analytics(student_id, behavior, confidence=0.0):
    """Save behavior analytics for a student"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO analytics (student_id, behavior, confidence)
            VALUES (?, ?, ?)
        ''', (student_id, behavior, confidence))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

def get_student_analytics(student_id, limit=100):
    """Get analytics for a specific student"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT behavior, timestamp, confidence FROM analytics 
            WHERE student_id = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (student_id, limit))
        
        analytics = cursor.fetchall()
        conn.close()
        
        return [
            {
                "behavior": a[0],
                "timestamp": a[1],
                "confidence": a[2]
            }
            for a in analytics
        ]
    except Exception as e:
        return []

def get_behavior_summary(student_id):
    """Get behavior summary statistics for a student"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT behavior, COUNT(*) as count, AVG(confidence) as avg_confidence
            FROM analytics 
            WHERE student_id = ? 
            GROUP BY behavior 
            ORDER BY count DESC
        ''', (student_id,))
        
        summary = cursor.fetchall()
        conn.close()
        
        return [
            {
                "behavior": s[0],
                "count": s[1],
                "avg_confidence": round(s[2], 2) if s[2] else 0.0
            }
            for s in summary
        ]
    except Exception as e:
        return []

def create_session(session_id, classroom_name, instructor_name, classroom_id=None, video_source=None, session_name=None):
    """Create a new monitoring session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        from datetime import date
        current_date = date.today()
        
        cursor.execute('''
            INSERT INTO sessions (session_id, classroom_name, instructor_name, classroom_id, video_source, session_name, date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (session_id, classroom_name, instructor_name, classroom_id, video_source, session_name, current_date))
        
        conn.commit()
        session_pk = cursor.lastrowid
        conn.close()
        return session_pk
    except Exception as e:
        return None

def end_session(session_id):
    """End a monitoring session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE sessions 
            SET end_time = CURRENT_TIMESTAMP, status = 'completed'
            WHERE session_id = ?
        ''', (session_id,))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

def add_frame_data(session_id, student_id, behavior, confidence):
    """Add frame data for a session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO frame_data (session_id, student_id, behavior, confidence)
            VALUES (?, ?, ?, ?)
        ''', (session_id, student_id, behavior, confidence))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

def add_analytics_snapshot(session_id, total_students, attentive_count, distracted_count, using_phone_count, attention_percentage):
    """Add analytics snapshot for a session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO analytics_snapshots 
            (session_id, total_students, attentive_count, distracted_count, using_phone_count, attention_percentage)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (session_id, total_students, attentive_count, distracted_count, using_phone_count, attention_percentage))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

def get_session_analytics(session_id):
    """Get analytics for a specific session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if session_id is a database ID (integer) or UUID (string)
        # analytics_snapshots uses database ID, so convert if needed
        try:
            session_db_id = int(session_id)
            # It's already a database ID
            print(f"[DEBUG] Using database ID directly for analytics: {session_db_id}")
        except (ValueError, TypeError):
            # It's a UUID, convert to database ID
            cursor.execute('SELECT id FROM sessions WHERE session_id = ?', (session_id,))
            result = cursor.fetchone()
            
            if not result:
                print(f"[WARNING] Session {session_id} not found")
                conn.close()
                return None
            
            session_db_id = result[0]
            print(f"[DEBUG] Converted UUID to database ID {session_db_id} for analytics")
        
        cursor.execute('''
            SELECT total_students, attentive_count, distracted_count, using_phone_count, attention_percentage, timestamp
            FROM analytics_snapshots
            WHERE session_id = ?
            ORDER BY timestamp DESC
            LIMIT 1
        ''', (session_db_id,))
        
        result = cursor.fetchone()
        conn.close()
        
        if result:
            return {
                "total_students": result[0],
                "attentive_count": result[1],
                "distracted_count": result[2],
                "using_phone_count": result[3],
                "attention_percentage": result[4],
                "timestamp": result[5]
            }
        return None
    except Exception as e:
        return None

def get_recent_sessions(limit=10):
    """Get recent monitoring sessions"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, session_id, classroom_name, instructor_name, start_time, end_time, status
            FROM sessions
            ORDER BY start_time DESC
            LIMIT ?
        ''', (limit,))
        
        sessions = cursor.fetchall()
        conn.close()
        
        return [
            {
                "id": s[0],
                "session_id": s[1],
                "classroom_name": s[2],
                "instructor_name": s[3],
                "start_time": s[4],
                "end_time": s[5],
                "status": s[6]
            }
            for s in sessions
        ]
    except Exception as e:
        return []

def get_total_sessions():
    """Get total number of sessions"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM sessions')
        count = cursor.fetchone()[0]
        conn.close()
        
        return count
    except Exception as e:
        return 0

def reset_database():
    """Reset the database (for development only)"""
    try:
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
        init_db()
        return True
    except Exception as e:
        return False

def save_live_session(session_id, session_name, mode, frame_count, analytics):
    """Save live detection session to database"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO live_sessions (session_id, session_name, mode, frame_count)
            VALUES (?, ?, ?, ?)
        ''', (session_id, session_name, mode, frame_count))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

def save_live_detection(session_id, behavior, count, avg_confidence):
    """Save individual behavior detection from live session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO live_detections (session_id, behavior, count, avg_confidence)
            VALUES (?, ?, ?, ?)
        ''', (session_id, behavior, count, avg_confidence))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

def get_live_sessions(limit=10):
    """Get recent live detection sessions"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT session_id, session_name, mode, frame_count, timestamp
            FROM live_sessions
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (limit,))
        
        sessions = cursor.fetchall()
        conn.close()
        
        return [
            {
                'session_id': s[0],
                'session_name': s[1],
                'mode': s[2],
                'frame_count': s[3],
                'timestamp': s[4]
            }
            for s in sessions
        ]
    except Exception as e:
        return []

def get_live_session_analytics(session_id):
    """Get analytics for a live session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if session_id is a database ID (integer) or UUID (string)
        # live_detections uses UUID, so convert if needed
        try:
            session_db_id = int(session_id)
            # It's a database ID, get the UUID
            cursor.execute('SELECT session_id FROM sessions WHERE id = ?', (session_db_id,))
            result = cursor.fetchone()
            
            if not result:
                print(f"[WARNING] Session with database ID {session_db_id} not found")
                conn.close()
                return []
            
            session_uuid = result[0]
            print(f"[DEBUG] Converted database ID {session_db_id} to UUID {session_uuid} for live analytics")
        except (ValueError, TypeError):
            # It's already a UUID
            session_uuid = session_id
            print(f"[DEBUG] Using UUID directly for live analytics: {session_uuid}")
        
        cursor.execute('''
            SELECT behavior, count, avg_confidence
            FROM live_detections
            WHERE session_id = ?
            ORDER BY count DESC
        ''', (session_uuid,))
        
        detections = cursor.fetchall()
        conn.close()
        
        return [
            {
                'behavior': d[0],
                'count': d[1],
                'avg_confidence': d[2]
            }
            for d in detections
        ]
    except Exception as e:
        return []

def delete_live_session(session_id):
    """Delete a live detection session and its analytics"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Delete detections first (foreign key constraint)
        cursor.execute('DELETE FROM live_detections WHERE session_id = ?', (session_id,))
        
        # Delete session
        cursor.execute('DELETE FROM live_sessions WHERE session_id = ?', (session_id,))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

# Initialize database on import
if not os.path.exists(DB_PATH):
    init_db()


def get_attendance_by_session(session_id):
    """Get attendance records for a specific session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if session_id is a database ID (integer) or UUID (string)
        # If it's a database ID, convert it to UUID first
        try:
            session_db_id = int(session_id)
            # It's a database ID, get the UUID
            cursor.execute('SELECT session_id FROM sessions WHERE id = ?', (session_db_id,))
            result = cursor.fetchone()
            
            if not result:
                print(f"[WARNING] Session with database ID {session_db_id} not found")
                conn.close()
                return []
            
            session_uuid = result[0]
            print(f"[DEBUG] Converted database ID {session_db_id} to UUID {session_uuid}")
        except (ValueError, TypeError):
            # It's already a UUID
            session_uuid = session_id
            print(f"[DEBUG] Using UUID directly: {session_uuid}")
        
        cursor.execute('''
            SELECT student_id, student_name, confidence, timestamp
            FROM attendance_records
            WHERE session_id = ?
            ORDER BY timestamp ASC
        ''', (session_uuid,))
        
        records = cursor.fetchall()
        conn.close()
        
        return [
            {
                'student_id': r[0],
                'student_name': r[1],
                'confidence': r[2],
                'timestamp': r[3]
            }
            for r in records
        ]
    except Exception as e:
        print(f"Error getting attendance: {e}")
        return []

def get_student_attendance_history(student_id, limit=50):
    """Get attendance history for a specific student"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT session_id, confidence, timestamp
            FROM attendance_records
            WHERE student_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (student_id, limit))
        
        records = cursor.fetchall()
        conn.close()
        
        return [
            {
                'session_id': r[0],
                'confidence': r[1],
                'timestamp': r[2]
            }
            for r in records
        ]
    except Exception as e:
        print(f"Error getting student attendance history: {e}")
        return []

def update_student_face_encoding(student_id, face_encoding_blob):
    """Update face encoding for a student"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE students
            SET face_encoding = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (face_encoding_blob, student_id))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error updating face encoding: {e}")
        return False


# Face Students Management
def add_face_student(student_name, roll_number, face_encoding_blob, photo_path=None):
    """Add a new face student (no longer checks for unique roll number globally)"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO face_students (student_name, roll_number, face_encoding, photo_path)
            VALUES (?, ?, ?, ?)
        ''', (student_name, roll_number, face_encoding_blob, photo_path))
        
        conn.commit()
        student_id = cursor.lastrowid
        conn.close()
        return True, student_id
    except Exception as e:
        return False, str(e)

def get_all_face_students():
    """Get all face students"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, student_name, roll_number, photo_path, created_at
            FROM face_students
            ORDER BY created_at DESC
        ''')
        
        students = cursor.fetchall()
        conn.close()
        
        return [
            {
                'id': s[0],
                'student_name': s[1],
                'roll_number': s[2],
                'photo_path': s[3],
                'created_at': s[4]
            }
            for s in students
        ]
    except Exception as e:
        print(f"Error getting face students: {e}")
        return []

def get_face_student_by_id(student_id):
    """Get face student by ID"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, student_name, roll_number, photo_path, created_at
            FROM face_students
            WHERE id = ?
        ''', (student_id,))
        
        student = cursor.fetchone()
        conn.close()
        
        if student:
            return {
                'id': student[0],
                'student_name': student[1],
                'roll_number': student[2],
                'photo_path': student[3],
                'created_at': student[4]
            }
        return None
    except Exception as e:
        print(f"Error getting face student: {e}")
        return None

def update_face_student(student_id, student_name, roll_number, face_encoding_blob=None, photo_path=None):
    """Update face student information"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        if face_encoding_blob:
            cursor.execute('''
                UPDATE face_students
                SET student_name = ?, roll_number = ?, face_encoding = ?, photo_path = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (student_name, roll_number, face_encoding_blob, photo_path, student_id))
        else:
            cursor.execute('''
                UPDATE face_students
                SET student_name = ?, roll_number = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (student_name, roll_number, student_id))
        
        conn.commit()
        conn.close()
        return True, "Student updated successfully"
    except sqlite3.IntegrityError:
        return False, "Roll number already exists"
    except Exception as e:
        return False, str(e)

def delete_face_student(student_id):
    """Delete a face student and their photo"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get photo path before deleting
        cursor.execute('SELECT photo_path FROM face_students WHERE id = ?', (student_id,))
        result = cursor.fetchone()
        photo_path = result[0] if result else None
        
        # Delete from database
        cursor.execute('DELETE FROM face_students WHERE id = ?', (student_id,))
        
        conn.commit()
        conn.close()
        
        # Delete photo file if exists
        if photo_path:
            # Remove leading slash and convert to proper path
            file_path = photo_path.lstrip('/')
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    print(f"Deleted photo file: {file_path}")
                except Exception as e:
                    print(f"Error deleting photo file: {e}")
        
        return True
    except Exception as e:
        print(f"Error deleting face student: {e}")
        return False

def get_all_face_encodings():
    """Get all face encodings for recognition"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, student_name, roll_number, face_encoding
            FROM face_students
        ''')
        
        students = cursor.fetchall()
        conn.close()
        
        return [
            {
                'id': s[0],
                'student_name': s[1],
                'roll_number': s[2],
                'face_encoding': s[3]
            }
            for s in students
        ]
    except Exception as e:
        print(f"Error getting face encodings: {e}")
        return []


# ==================== CLASSROOM MANAGEMENT ====================

def create_classroom(classroom_name, description=None):
    """Create a new classroom"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO classrooms (classroom_name, description)
            VALUES (?, ?)
        ''', (classroom_name, description))
        
        conn.commit()
        classroom_id = cursor.lastrowid
        conn.close()
        return True, classroom_id, "Classroom created successfully"
    except sqlite3.IntegrityError:
        return False, None, "Classroom name already exists"
    except Exception as e:
        return False, None, str(e)

def get_all_classrooms():
    """Get all classrooms"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT c.id, c.classroom_name, c.description, c.share_code, c.created_at,
                   COUNT(cs.student_id) as student_count
            FROM classrooms c
            LEFT JOIN classroom_students cs ON c.id = cs.classroom_id
            GROUP BY c.id
            ORDER BY c.created_at DESC
        ''')
        
        classrooms = cursor.fetchall()
        conn.close()
        
        return [
            {
                'id': c[0],
                'classroom_name': c[1],
                'description': c[2],
                'share_code': c[3],
                'created_at': c[4],
                'student_count': c[5]
            }
            for c in classrooms
        ]
    except Exception as e:
        print(f"Error getting classrooms: {e}")
        return []

def get_classroom_by_id(classroom_id):
    """Get classroom by ID"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, classroom_name, description, created_at
            FROM classrooms
            WHERE id = ?
        ''', (classroom_id,))
        
        classroom = cursor.fetchone()
        conn.close()
        
        if classroom:
            return {
                'id': classroom[0],
                'classroom_name': classroom[1],
                'description': classroom[2],
                'created_at': classroom[3]
            }
        return None
    except Exception as e:
        print(f"Error getting classroom: {e}")
        return None

def update_classroom(classroom_id, classroom_name, description=None):
    """Update classroom information"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE classrooms
            SET classroom_name = ?, description = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (classroom_name, description, classroom_id))
        
        conn.commit()
        conn.close()
        return True, "Classroom updated successfully"
    except sqlite3.IntegrityError:
        return False, "Classroom name already exists"
    except Exception as e:
        return False, str(e)

def delete_classroom(classroom_id):
    """Delete a classroom and all associated data including students, sessions, and their facial features"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get all student IDs in this classroom
        cursor.execute('SELECT student_id FROM classroom_students WHERE classroom_id = ?', (classroom_id,))
        student_ids = [row[0] for row in cursor.fetchall()]
        
        # Get all session IDs for this classroom
        cursor.execute('SELECT session_id FROM sessions WHERE classroom_id = ?', (classroom_id,))
        session_ids = [row[0] for row in cursor.fetchall()]
        
        print(f"[INFO] Deleting classroom {classroom_id}: {len(student_ids)} students, {len(session_ids)} sessions")
        
        # Delete all sessions for this classroom (this will cascade to behavior_analytics, etc.)
        for session_id in session_ids:
            from utils.database import delete_session
            success, message = delete_session(session_id)
            if not success:
                print(f"[WARNING] Failed to delete session {session_id}: {message}")
        
        # Delete classroom (cascade will handle classroom_students and session_attendance)
        cursor.execute('DELETE FROM classrooms WHERE id = ?', (classroom_id,))
        
        conn.commit()
        conn.close()
        
        # Delete each student's facial features and photos
        for student_id in student_ids:
            delete_face_student(student_id)
        
        print(f"[INFO] Classroom {classroom_id} and all associated data deleted successfully")
        return True, "Classroom and all associated data deleted successfully"
    except Exception as e:
        print(f"[ERROR] Error deleting classroom: {e}")
        import traceback
        traceback.print_exc()
        return False, str(e)

def generate_classroom_share_code(classroom_id):
    """Generate a unique share code for a classroom"""
    import random
    import string
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Generate a random 8-character code
        while True:
            code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
            
            # Check if code already exists
            cursor.execute('SELECT id FROM classrooms WHERE share_code = ?', (code,))
            if not cursor.fetchone():
                break
        
        # Update classroom with share code
        cursor.execute('''
            UPDATE classrooms
            SET share_code = ?
            WHERE id = ?
        ''', (code, classroom_id))
        
        conn.commit()
        conn.close()
        return True, code
    except Exception as e:
        print(f"Error generating share code: {e}")
        return False, None

def get_classroom_by_share_code(share_code):
    """Get classroom by share code"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT c.id, c.classroom_name, c.description, c.share_code, c.created_at,
                   COUNT(cs.student_id) as student_count
            FROM classrooms c
            LEFT JOIN classroom_students cs ON c.id = cs.classroom_id
            WHERE c.share_code = ?
            GROUP BY c.id
        ''', (share_code,))
        
        classroom = cursor.fetchone()
        conn.close()
        
        if classroom:
            return {
                'id': classroom[0],
                'classroom_name': classroom[1],
                'description': classroom[2],
                'share_code': classroom[3],
                'created_at': classroom[4],
                'student_count': classroom[5]
            }
        return None
    except Exception as e:
        print(f"Error getting classroom by share code: {e}")
        return None

def get_classroom_share_code(classroom_id):
    """Get existing share code for a classroom"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('SELECT share_code FROM classrooms WHERE id = ?', (classroom_id,))
        result = cursor.fetchone()
        conn.close()
        
        if result and result[0]:
            return result[0]
        return None
    except Exception as e:
        print(f"Error getting share code: {e}")
        return None

def add_student_to_classroom(classroom_id, student_id):
    """Add a student to a classroom"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO classroom_students (classroom_id, student_id)
            VALUES (?, ?)
        ''', (classroom_id, student_id))
        
        conn.commit()
        conn.close()
        return True, "Student added to classroom"
    except sqlite3.IntegrityError:
        return False, "Student already in classroom"
    except Exception as e:
        return False, str(e)

def remove_student_from_classroom(classroom_id, student_id):
    """Remove a student from a classroom"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            DELETE FROM classroom_students
            WHERE classroom_id = ? AND student_id = ?
        ''', (classroom_id, student_id))
        
        conn.commit()
        conn.close()
        return True, "Student removed from classroom"
    except Exception as e:
        return False, str(e)

def check_roll_number_in_classroom(classroom_id, roll_number):
    """Check if a roll number already exists in a specific classroom"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT COUNT(*) FROM face_students fs
            JOIN classroom_students cs ON fs.id = cs.student_id
            WHERE cs.classroom_id = ? AND fs.roll_number = ?
        ''', (classroom_id, roll_number))
        
        count = cursor.fetchone()[0]
        conn.close()
        
        return count > 0
    except Exception as e:
        print(f"Error checking roll number in classroom: {e}")
        return False

def get_classroom_students(classroom_id):
    """Get all students in a classroom"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT fs.id, fs.student_name, fs.roll_number, fs.photo_path, cs.added_at
            FROM face_students fs
            JOIN classroom_students cs ON fs.id = cs.student_id
            WHERE cs.classroom_id = ?
            ORDER BY fs.student_name
        ''', (classroom_id,))
        
        students = cursor.fetchall()
        conn.close()
        
        return [
            {
                'id': s[0],
                'student_name': s[1],
                'roll_number': s[2],
                'photo_path': s[3],
                'added_at': s[4]
            }
            for s in students
        ]
    except Exception as e:
        print(f"Error getting classroom students: {e}")
        return []

def get_students_not_in_classroom(classroom_id):
    """Get all students not in a specific classroom"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT fs.id, fs.student_name, fs.roll_number, fs.photo_path
            FROM face_students fs
            WHERE fs.id NOT IN (
                SELECT student_id FROM classroom_students WHERE classroom_id = ?
            )
            ORDER BY fs.student_name
        ''', (classroom_id,))
        
        students = cursor.fetchall()
        conn.close()
        
        return [
            {
                'id': s[0],
                'student_name': s[1],
                'roll_number': s[2],
                'photo_path': s[3]
            }
            for s in students
        ]
    except Exception as e:
        print(f"Error getting students not in classroom: {e}")
        return []

# ==================== SESSION ATTENDANCE ====================

def initialize_session_attendance(session_id, classroom_id):
    """Initialize attendance records for all students in a classroom"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get all students in classroom
        cursor.execute('''
            SELECT fs.id, fs.student_name, fs.roll_number
            FROM face_students fs
            JOIN classroom_students cs ON fs.id = cs.student_id
            WHERE cs.classroom_id = ?
        ''', (classroom_id,))
        
        students = cursor.fetchall()
        
        # Insert attendance records for each student (initially absent)
        for student in students:
            cursor.execute('''
                INSERT OR IGNORE INTO session_attendance 
                (session_id, classroom_id, student_id, student_name, roll_number, is_present)
                VALUES (?, ?, ?, ?, ?, 0)
            ''', (session_id, classroom_id, student[0], student[1], student[2]))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error initializing session attendance: {e}")
        return False

def mark_student_present(session_id, student_id, confidence):
    """Mark a student as present in a session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE session_attendance
            SET is_present = 1, confidence = ?, marked_at = CURRENT_TIMESTAMP
            WHERE session_id = ? AND student_id = ?
        ''', (confidence, session_id, student_id))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error marking student present: {e}")
        return False

def get_session_attendance_list(session_id):
    """Get attendance list for a session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if session_id is a database ID (integer) or UUID (string)
        # If it's a database ID, convert it to UUID first
        try:
            session_db_id = int(session_id)
            # It's a database ID, get the UUID
            cursor.execute('SELECT session_id FROM sessions WHERE id = ?', (session_db_id,))
            result = cursor.fetchone()
            
            if not result:
                print(f"[WARNING] Session with database ID {session_db_id} not found")
                conn.close()
                return None
            
            session_uuid = result[0]
            print(f"[DEBUG] Converted database ID {session_db_id} to UUID {session_uuid}")
        except (ValueError, TypeError):
            # It's already a UUID
            session_uuid = session_id
            print(f"[DEBUG] Using UUID directly: {session_uuid}")
        
        # Check if attendance was actually marked (any student has marked_at timestamp)
        cursor.execute('''
            SELECT COUNT(*) FROM session_attendance
            WHERE session_id = ? AND marked_at IS NOT NULL
        ''', (session_uuid,))
        
        marked_count = cursor.fetchone()[0]
        
        # If no attendance was marked, return empty list with a flag
        if marked_count == 0:
            conn.close()
            return None  # Return None to indicate attendance was not taken
        
        cursor.execute('''
            SELECT student_id, student_name, roll_number, is_present, confidence, marked_at
            FROM session_attendance
            WHERE session_id = ?
            ORDER BY student_name
        ''', (session_uuid,))
        
        records = cursor.fetchall()
        conn.close()
        
        return [
            {
                'student_id': r[0],
                'student_name': r[1],
                'roll_number': r[2],
                'is_present': bool(r[3]),
                'confidence': r[4],
                'marked_at': r[5]
            }
            for r in records
        ]
    except Exception as e:
        print(f"Error getting session attendance: {e}")
        return []

def get_classroom_sessions(classroom_id, limit=50):
    """Get all sessions for a classroom"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, session_id, classroom_name, instructor_name, 
                   start_time, end_time, status, video_source, session_name
            FROM sessions
            WHERE classroom_id = ?
            ORDER BY start_time DESC
            LIMIT ?
        ''', (classroom_id, limit))
        
        sessions = cursor.fetchall()
        conn.close()
        
        return [
            {
                'id': s[0],
                'session_id': s[1],
                'classroom_name': s[2],
                'instructor_name': s[3],
                'start_time': s[4],
                'end_time': s[5],
                'status': s[6],
                'video_source': s[7],
                'session_name': s[8] or 'Unnamed Session'
            }
            for s in sessions
        ]
    except Exception as e:
        print(f"Error getting classroom sessions: {e}")
        return []

def save_session_to_db(session_id, session_name, classroom_id, start_time, end_time, video_source, status='completed', average_fps=0, total_frames=0):
    """Save or update session to database for analytics"""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10.0)
        cursor = conn.cursor()
        
        # Get classroom name
        cursor.execute('SELECT classroom_name FROM classrooms WHERE id = ?', (classroom_id,))
        result = cursor.fetchone()
        classroom_name = result[0] if result else 'Unknown'
        
        # Check if session already exists
        cursor.execute('SELECT id FROM sessions WHERE session_id = ?', (session_id,))
        existing = cursor.fetchone()
        
        if existing:
            # Update existing session
            cursor.execute('''
                UPDATE sessions SET
                    session_name = ?,
                    end_time = ?,
                    status = ?,
                    average_fps = ?,
                    total_frames = ?
                WHERE session_id = ?
            ''', (
                session_name, end_time, status, average_fps, total_frames, session_id
            ))
            print(f"[INFO] Session {session_id} updated in database")
        else:
            # Insert new session
            cursor.execute('''
                INSERT INTO sessions (
                    session_id, session_name, classroom_id, classroom_name,
                    start_time, end_time, status, video_source, 
                    average_fps, total_frames, date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                session_id, session_name, classroom_id, classroom_name,
                start_time, end_time, status, video_source,
                average_fps, total_frames, start_time.date() if start_time else None
            ))
            print(f"[INFO] Session {session_id} saved to database")
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[ERROR] Failed to save session: {e}")
        import traceback
        traceback.print_exc()
        return False

def save_behavior_analytics(session_id, behavior, count, avg_confidence):
    """Save behavior analytics for a session"""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10.0)
        cursor = conn.cursor()
        
        # Get session database ID
        cursor.execute('SELECT id FROM sessions WHERE session_id = ?', (session_id,))
        result = cursor.fetchone()
        
        if not result:
            print(f"[WARNING] Session {session_id} not found in database")
            conn.close()
            return False
        
        session_db_id = result[0]
        
        # Calculate percentage (this will be calculated dynamically in analytics view)
        percentage = 0.0
        
        # Check if analytics already exists for this session and behavior
        cursor.execute('''
            SELECT id FROM behavior_analytics 
            WHERE session_id = ? AND behavior = ?
        ''', (session_db_id, behavior))
        existing = cursor.fetchone()
        
        if existing:
            # Update existing analytics
            cursor.execute('''
                UPDATE behavior_analytics 
                SET count = ?, avg_confidence = ?
                WHERE session_id = ? AND behavior = ?
            ''', (count, avg_confidence, session_db_id, behavior))
        else:
            # Insert new analytics
            cursor.execute('''
                INSERT INTO behavior_analytics (
                    session_id, behavior, count, percentage, avg_confidence
                ) VALUES (?, ?, ?, ?, ?)
            ''', (session_db_id, behavior, count, percentage, avg_confidence))
        
        conn.commit()
        conn.close()
        print(f"[INFO] Behavior analytics saved: {behavior} - {count} detections")
        return True
    except Exception as e:
        print(f"[ERROR] Failed to save behavior analytics: {e}")
        import traceback
        traceback.print_exc()
        return False

def get_session_behavior_analytics(session_id):
    """Get behavior analytics for a session from behavior_analytics table"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if session_id is a database ID (integer) or UUID (string)
        try:
            session_db_id = int(session_id)
            # It's a database ID, verify it exists
            cursor.execute('SELECT id FROM sessions WHERE id = ?', (session_db_id,))
            result = cursor.fetchone()
            
            if not result:
                print(f"[WARNING] Session with database ID {session_db_id} not found")
                conn.close()
                return {}
            
            print(f"[DEBUG] Using database ID directly: {session_db_id}")
        except (ValueError, TypeError):
            # It's a UUID, look it up
            cursor.execute('SELECT id FROM sessions WHERE session_id = ?', (session_id,))
            result = cursor.fetchone()
            
            if not result:
                print(f"[WARNING] Session {session_id} not found in database")
                # Debug: List sample sessions
                cursor.execute('SELECT session_id FROM sessions LIMIT 5')
                sample_sessions = cursor.fetchall()
                print(f"[DEBUG] Sample sessions in database: {[s[0] for s in sample_sessions]}")
                conn.close()
                return {}
            
            session_db_id = result[0]
            print(f"[DEBUG] Found session with database ID: {session_db_id}")
        
        # Get behavior analytics
        cursor.execute('''
            SELECT behavior, count, avg_confidence
            FROM behavior_analytics
            WHERE session_id = ?
        ''', (session_db_id,))
        
        rows = cursor.fetchall()
        print(f"[DEBUG] Found {len(rows)} behavior analytics rows for session_db_id {session_db_id}")
        if len(rows) == 0:
            # Debug: Check if any analytics exist for this specific session
            cursor.execute('SELECT COUNT(*) FROM behavior_analytics WHERE session_id = ?', (session_db_id,))
            specific_count = cursor.fetchone()[0]
            print(f"[DEBUG] Behavior analytics count for session_db_id {session_db_id}: {specific_count}")
            
            # Debug: Check all analytics to see what's in the table
            cursor.execute('SELECT session_id, behavior, count FROM behavior_analytics ORDER BY session_id DESC LIMIT 10')
            all_analytics = cursor.fetchall()
            print(f"[DEBUG] Recent behavior_analytics entries: {all_analytics}")
        conn.close()
        
        # Format as expected by frontend
        analytics = {}
        for row in rows:
            behavior = row[0]
            count = row[1]
            avg_confidence = row[2]
            
            analytics[behavior] = {
                'count': count,
                'avg_confidence': avg_confidence
            }
        
        # Add behaviors with 0 count if not present
        all_behaviors = ['arguing', 'eating', 'hand_raising', 'using_phone', 'reading', 'sitting', 'writing']
        for behavior in all_behaviors:
            if behavior not in analytics:
                analytics[behavior] = {
                    'count': 0,
                    'avg_confidence': 0.0
                }
        
        print(f"[INFO] Retrieved analytics for session {session_id}: {analytics}")
        return analytics
        
    except Exception as e:
        print(f"[ERROR] Failed to get session behavior analytics: {e}")
        import traceback
        traceback.print_exc()
        return {}

def delete_session(session_id):
    """Delete a session and all associated data (behavior analytics, attendance, live data)"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get session database ID
        cursor.execute('SELECT id FROM sessions WHERE session_id = ?', (session_id,))
        result = cursor.fetchone()
        
        if not result:
            print(f"[WARNING] Session {session_id} not found in sessions table")
            # Still try to delete from live_sessions and attendance tables
            cursor.execute('DELETE FROM live_detections WHERE session_id = ?', (session_id,))
            cursor.execute('DELETE FROM live_sessions WHERE session_id = ?', (session_id,))
            cursor.execute('DELETE FROM session_attendance WHERE session_id = ?', (session_id,))
            cursor.execute('DELETE FROM attendance_records WHERE session_id = ?', (session_id,))
            conn.commit()
            conn.close()
            return True, "Session data cleaned up"
        
        session_db_id = result[0]
        
        # Delete behavior analytics
        cursor.execute('DELETE FROM behavior_analytics WHERE session_id = ?', (session_db_id,))
        deleted_analytics = cursor.rowcount
        
        # Delete session attendance (uses UUID session_id)
        cursor.execute('DELETE FROM session_attendance WHERE session_id = ?', (session_id,))
        deleted_session_attendance = cursor.rowcount
        
        # Delete attendance records (uses UUID session_id)
        cursor.execute('DELETE FROM attendance_records WHERE session_id = ?', (session_id,))
        deleted_attendance_records = cursor.rowcount
        
        # Delete analytics snapshots (if any)
        cursor.execute('DELETE FROM analytics_snapshots WHERE session_id = ?', (session_db_id,))
        deleted_snapshots = cursor.rowcount
        
        # Delete frame data (if any)
        cursor.execute('DELETE FROM frame_data WHERE session_id = ?', (session_db_id,))
        deleted_frames = cursor.rowcount
        
        # Delete live detections
        cursor.execute('DELETE FROM live_detections WHERE session_id = ?', (session_id,))
        deleted_live_detections = cursor.rowcount
        
        # Delete live session
        cursor.execute('DELETE FROM live_sessions WHERE session_id = ?', (session_id,))
        deleted_live_session = cursor.rowcount
        
        # Delete the session itself
        cursor.execute('DELETE FROM sessions WHERE session_id = ?', (session_id,))
        
        conn.commit()
        conn.close()
        
        print(f"[INFO] Session {session_id} deleted: {deleted_analytics} behavior_analytics, {deleted_session_attendance} session_attendance, {deleted_attendance_records} attendance_records, {deleted_snapshots} snapshots, {deleted_frames} frames, {deleted_live_detections} live detections, {deleted_live_session} live session")
        return True, "Session and all associated data deleted successfully"
        
    except Exception as e:
        print(f"[ERROR] Failed to delete session: {e}")
        import traceback
        traceback.print_exc()
        return False, str(e)
