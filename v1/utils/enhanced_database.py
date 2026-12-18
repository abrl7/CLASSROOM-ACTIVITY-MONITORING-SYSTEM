"""
Enhanced Database Module for Classroom Monitoring System
Implements the database schema from classroom-monitoring-enhancements spec
Requirements: 14.4 - Analytics Data Integrity
"""

import sqlite3
import os
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
import uuid

# Database path
DATA_FOLDER = "database"
DB_PATH = os.path.join(DATA_FOLDER, "database.db")
SCHEMA_PATH = os.path.join("utils", "enhanced_schema.sql")


def init_enhanced_schema():
    """
    Initialize the enhanced database schema with all required tables.
    This function creates all tables, indexes, and foreign key constraints
    as specified in the design document.
    
    Returns:
        bool: True if initialization successful, False otherwise
    """
    try:
        # Ensure data folder exists
        if not os.path.exists(DATA_FOLDER):
            os.makedirs(DATA_FOLDER)
        
        # Read schema file
        if not os.path.exists(SCHEMA_PATH):
            raise FileNotFoundError(f"Schema file not found: {SCHEMA_PATH}")
        
        with open(SCHEMA_PATH, 'r') as f:
            schema_sql = f.read()
        
        # Connect and execute schema
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Enable foreign key constraints
        cursor.execute("PRAGMA foreign_keys = ON")
        
        # Execute schema (split by semicolon to handle multiple statements)
        cursor.executescript(schema_sql)
        
        conn.commit()
        conn.close()
        
        print("Enhanced database schema initialized successfully")
        return True
        
    except Exception as e:
        print(f"Error initializing enhanced schema: {e}")
        return False


def verify_schema():
    """
    Verify that all required tables and indexes exist in the database.
    
    Returns:
        Tuple[bool, List[str]]: (success, list of missing tables/indexes)
    """
    required_tables = [
        'students',
        'feature_vectors',
        'behavior_sessions',
        'behavior_detections',
        'attendance_records',
        'unknown_detections',
        'system_config'
    ]
    
    required_indexes = [
        'idx_feature_student',
        'idx_feature_quality',
        'idx_behavior_timestamp',
        'idx_behavior_duration',
        'idx_detection_session',
        'idx_detection_behavior',
        'idx_detection_timestamp',
        'idx_detection_confidence',
        'idx_detection_person',
        'idx_attendance_student',
        'idx_attendance_timestamp',
        'idx_attendance_confidence',
        'idx_attendance_session',
        'idx_unknown_timestamp',
        'idx_unknown_temp_id'
    ]
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        missing = []
        
        # Check tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        existing_tables = {row[0] for row in cursor.fetchall()}
        
        for table in required_tables:
            if table not in existing_tables:
                missing.append(f"table: {table}")
        
        # Check indexes
        cursor.execute("SELECT name FROM sqlite_master WHERE type='index'")
        existing_indexes = {row[0] for row in cursor.fetchall()}
        
        for index in required_indexes:
            if index not in existing_indexes:
                missing.append(f"index: {index}")
        
        conn.close()
        
        if missing:
            return False, missing
        return True, []
        
    except Exception as e:
        return False, [f"error: {str(e)}"]


# ============================================================================
# STUDENT MANAGEMENT
# ============================================================================

def add_student(student_id: str, student_name: str, 
                registration_date: Optional[datetime] = None) -> bool:
    """
    Add a new student to the registry.
    
    Args:
        student_id: Unique identifier for the student
        student_name: Full name of the student
        registration_date: Date of registration (defaults to current time)
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        
        if registration_date is None:
            registration_date = datetime.utcnow()
        
        cursor.execute('''
            INSERT INTO students (student_id, student_name, registration_date, status)
            VALUES (?, ?, ?, 'active')
        ''', (student_id, student_name, registration_date))
        
        conn.commit()
        conn.close()
        return True
        
    except sqlite3.IntegrityError:
        return False
    except Exception as e:
        print(f"Error adding student: {e}")
        return False


def archive_student(student_id: str) -> bool:
    """
    Archive a student (change status to 'archived').
    Historical analytics data is preserved.
    
    Args:
        student_id: ID of the student to archive
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE students 
            SET status = 'archived'
            WHERE student_id = ?
        ''', (student_id,))
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        print(f"Error archiving student: {e}")
        return False


def get_student(student_id: str) -> Optional[Dict[str, Any]]:
    """
    Get student information by ID.
    
    Args:
        student_id: ID of the student
    
    Returns:
        Dict with student information or None if not found
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT student_id, student_name, registration_date, status, created_at
            FROM students
            WHERE student_id = ?
        ''', (student_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'student_id': row[0],
                'student_name': row[1],
                'registration_date': row[2],
                'status': row[3],
                'created_at': row[4]
            }
        return None
        
    except Exception as e:
        print(f"Error getting student: {e}")
        return None


# ============================================================================
# FEATURE VECTOR MANAGEMENT
# ============================================================================

def store_feature_vector(student_id: str, feature_data: bytes, 
                        quality_score: float, 
                        capture_angle: Optional[str] = None) -> Optional[str]:
    """
    Store a feature vector for a student.
    
    Args:
        student_id: ID of the student
        feature_data: Binary representation of 128-dimensional feature vector
        quality_score: Quality score (0-1)
        capture_angle: Angle of capture ('frontal', 'left', 'right', etc.)
    
    Returns:
        str: vector_id if successful, None otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        
        vector_id = str(uuid.uuid4())
        
        cursor.execute('''
            INSERT INTO feature_vectors 
            (vector_id, student_id, feature_data, quality_score, capture_angle)
            VALUES (?, ?, ?, ?, ?)
        ''', (vector_id, student_id, feature_data, quality_score, capture_angle))
        
        conn.commit()
        conn.close()
        return vector_id
        
    except Exception as e:
        print(f"Error storing feature vector: {e}")
        return None


def get_student_feature_vectors(student_id: str) -> List[Dict[str, Any]]:
    """
    Get all feature vectors for a student.
    
    Args:
        student_id: ID of the student
    
    Returns:
        List of feature vector dictionaries
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT vector_id, feature_data, quality_score, capture_angle, created_at
            FROM feature_vectors
            WHERE student_id = ?
            ORDER BY quality_score DESC
        ''', (student_id,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [
            {
                'vector_id': row[0],
                'feature_data': row[1],
                'quality_score': row[2],
                'capture_angle': row[3],
                'created_at': row[4]
            }
            for row in rows
        ]
        
    except Exception as e:
        print(f"Error getting feature vectors: {e}")
        return []


def get_all_feature_vectors() -> List[Dict[str, Any]]:
    """
    Get all feature vectors from all students for matching operations.
    
    Returns:
        List of feature vector dictionaries with student information
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT fv.vector_id, fv.student_id, fv.feature_data, 
                   fv.quality_score, s.student_name, s.status
            FROM feature_vectors fv
            JOIN students s ON fv.student_id = s.student_id
            WHERE s.status = 'active'
            ORDER BY fv.quality_score DESC
        ''')
        
        rows = cursor.fetchall()
        conn.close()
        
        return [
            {
                'vector_id': row[0],
                'student_id': row[1],
                'feature_data': row[2],
                'quality_score': row[3],
                'student_name': row[4],
                'status': row[5]
            }
            for row in rows
        ]
        
    except Exception as e:
        print(f"Error getting all feature vectors: {e}")
        return []


# ============================================================================
# BEHAVIOR SESSION MANAGEMENT
# ============================================================================

def create_behavior_session(person_count: int = 0) -> Optional[str]:
    """
    Create a new behavior detection session.
    
    Args:
        person_count: Initial person count
    
    Returns:
        str: session_id if successful, None otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        session_id = str(uuid.uuid4())
        start_timestamp = datetime.utcnow()
        
        cursor.execute('''
            INSERT INTO behavior_sessions 
            (session_id, start_timestamp, person_count)
            VALUES (?, ?, ?)
        ''', (session_id, start_timestamp, person_count))
        
        conn.commit()
        conn.close()
        return session_id
        
    except Exception as e:
        print(f"Error creating behavior session: {e}")
        return None


def end_behavior_session(session_id: str) -> bool:
    """
    End a behavior detection session and calculate duration.
    
    Args:
        session_id: ID of the session to end
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        end_timestamp = datetime.utcnow()
        
        # Get start timestamp
        cursor.execute('''
            SELECT start_timestamp FROM behavior_sessions
            WHERE session_id = ?
        ''', (session_id,))
        
        row = cursor.fetchone()
        if not row:
            conn.close()
            return False
        
        start_timestamp = datetime.fromisoformat(row[0])
        duration_seconds = int((end_timestamp - start_timestamp).total_seconds())
        
        cursor.execute('''
            UPDATE behavior_sessions
            SET end_timestamp = ?, duration_seconds = ?
            WHERE session_id = ?
        ''', (end_timestamp, duration_seconds, session_id))
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        print(f"Error ending behavior session: {e}")
        return False


# ============================================================================
# BEHAVIOR DETECTION MANAGEMENT
# ============================================================================

def store_behavior_detection(session_id: str, person_id: str, 
                            behavior_type: str, confidence_score: float,
                            bounding_box: Optional[Tuple[int, int, int, int]] = None,
                            frame_capture: Optional[bytes] = None) -> Optional[str]:
    """
    Store a behavior detection result.
    
    Args:
        session_id: ID of the behavior session
        person_id: ID of the detected person
        behavior_type: Type of behavior detected
        confidence_score: Confidence score (0-1)
        bounding_box: Tuple of (x, y, width, height)
        frame_capture: Binary frame image data
    
    Returns:
        str: detection_id if successful, None otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        
        detection_id = str(uuid.uuid4())
        timestamp = datetime.utcnow()
        
        bbox_x, bbox_y, bbox_w, bbox_h = bounding_box if bounding_box else (None, None, None, None)
        
        cursor.execute('''
            INSERT INTO behavior_detections
            (detection_id, session_id, person_id, behavior_type, confidence_score,
             timestamp, bounding_box_x, bounding_box_y, bounding_box_width, 
             bounding_box_height, frame_capture)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (detection_id, session_id, person_id, behavior_type, confidence_score,
              timestamp, bbox_x, bbox_y, bbox_w, bbox_h, frame_capture))
        
        conn.commit()
        conn.close()
        return detection_id
        
    except Exception as e:
        print(f"Error storing behavior detection: {e}")
        return None


def get_session_detections(session_id: str) -> List[Dict[str, Any]]:
    """
    Get all behavior detections for a session.
    
    Args:
        session_id: ID of the session
    
    Returns:
        List of detection dictionaries
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT detection_id, person_id, behavior_type, confidence_score,
                   timestamp, bounding_box_x, bounding_box_y, 
                   bounding_box_width, bounding_box_height
            FROM behavior_detections
            WHERE session_id = ?
            ORDER BY timestamp ASC
        ''', (session_id,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [
            {
                'detection_id': row[0],
                'person_id': row[1],
                'behavior_type': row[2],
                'confidence_score': row[3],
                'timestamp': row[4],
                'bounding_box': {
                    'x': row[5],
                    'y': row[6],
                    'width': row[7],
                    'height': row[8]
                } if row[5] is not None else None
            }
            for row in rows
        ]
        
    except Exception as e:
        print(f"Error getting session detections: {e}")
        return []


# ============================================================================
# ATTENDANCE RECORD MANAGEMENT
# ============================================================================

def store_attendance_record(student_id: str, confidence_score: float,
                           session_id: Optional[str] = None,
                           frame_capture: Optional[bytes] = None) -> Optional[str]:
    """
    Store an attendance record.
    
    Args:
        student_id: ID of the recognized student
        confidence_score: Recognition confidence (0-1)
        session_id: Optional session ID
        frame_capture: Binary frame image data
    
    Returns:
        str: record_id if successful, None otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        
        record_id = str(uuid.uuid4())
        timestamp = datetime.utcnow()
        
        cursor.execute('''
            INSERT INTO attendance_records
            (record_id, student_id, timestamp, confidence_score, 
             frame_capture, session_id)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (record_id, student_id, timestamp, confidence_score, 
              frame_capture, session_id))
        
        conn.commit()
        conn.close()
        return record_id
        
    except Exception as e:
        print(f"Error storing attendance record: {e}")
        return None


def get_student_attendance(student_id: str, 
                          start_date: Optional[datetime] = None,
                          end_date: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """
    Get attendance records for a student with optional date filtering.
    
    Args:
        student_id: ID of the student
        start_date: Optional start date filter
        end_date: Optional end date filter
    
    Returns:
        List of attendance record dictionaries
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        query = '''
            SELECT record_id, timestamp, confidence_score, session_id
            FROM attendance_records
            WHERE student_id = ?
        '''
        params = [student_id]
        
        if start_date:
            query += ' AND timestamp >= ?'
            params.append(start_date)
        
        if end_date:
            query += ' AND timestamp <= ?'
            params.append(end_date)
        
        query += ' ORDER BY timestamp DESC'
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        return [
            {
                'record_id': row[0],
                'timestamp': row[1],
                'confidence_score': row[2],
                'session_id': row[3]
            }
            for row in rows
        ]
        
    except Exception as e:
        print(f"Error getting student attendance: {e}")
        return []


def delete_attendance_record(record_id: str) -> bool:
    """
    Delete an attendance record.
    
    Args:
        record_id: ID of the record to delete
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM attendance_records WHERE record_id = ?', (record_id,))
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        print(f"Error deleting attendance record: {e}")
        return False


# ============================================================================
# UNKNOWN PERSON DETECTION MANAGEMENT
# ============================================================================

def store_unknown_detection(temporary_id: str, consecutive_frames: int = 1,
                           frame_capture: Optional[bytes] = None) -> Optional[str]:
    """
    Store an unknown person detection.
    
    Args:
        temporary_id: Temporary tracking ID for the unknown person
        consecutive_frames: Number of consecutive frames detected
        frame_capture: Binary frame image data
    
    Returns:
        str: detection_id if successful, None otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        detection_id = str(uuid.uuid4())
        timestamp = datetime.utcnow()
        
        cursor.execute('''
            INSERT INTO unknown_detections
            (detection_id, temporary_id, timestamp, consecutive_frames, frame_capture)
            VALUES (?, ?, ?, ?, ?)
        ''', (detection_id, temporary_id, timestamp, consecutive_frames, frame_capture))
        
        conn.commit()
        conn.close()
        return detection_id
        
    except Exception as e:
        print(f"Error storing unknown detection: {e}")
        return None


def get_unknown_detections(start_date: Optional[datetime] = None,
                          end_date: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """
    Get unknown person detections with optional date filtering.
    
    Args:
        start_date: Optional start date filter
        end_date: Optional end date filter
    
    Returns:
        List of unknown detection dictionaries
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        query = '''
            SELECT detection_id, temporary_id, timestamp, consecutive_frames
            FROM unknown_detections
            WHERE 1=1
        '''
        params = []
        
        if start_date:
            query += ' AND timestamp >= ?'
            params.append(start_date)
        
        if end_date:
            query += ' AND timestamp <= ?'
            params.append(end_date)
        
        query += ' ORDER BY timestamp DESC'
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        return [
            {
                'detection_id': row[0],
                'temporary_id': row[1],
                'timestamp': row[2],
                'consecutive_frames': row[3]
            }
            for row in rows
        ]
        
    except Exception as e:
        print(f"Error getting unknown detections: {e}")
        return []


# ============================================================================
# SYSTEM CONFIGURATION MANAGEMENT
# ============================================================================

def get_config(config_key: str) -> Optional[str]:
    """
    Get a configuration value.
    
    Args:
        config_key: Configuration key
    
    Returns:
        str: Configuration value or None if not found
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT config_value FROM system_config
            WHERE config_key = ?
        ''', (config_key,))
        
        row = cursor.fetchone()
        conn.close()
        
        return row[0] if row else None
        
    except Exception as e:
        print(f"Error getting config: {e}")
        return None


def set_config(config_key: str, config_value: str, 
              updated_by: str = 'system') -> bool:
    """
    Set a configuration value.
    
    Args:
        config_key: Configuration key
        config_value: Configuration value
        updated_by: User who updated the config
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        updated_at = datetime.utcnow()
        
        cursor.execute('''
            INSERT OR REPLACE INTO system_config 
            (config_key, config_value, updated_at, updated_by)
            VALUES (?, ?, ?, ?)
        ''', (config_key, config_value, updated_at, updated_by))
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        print(f"Error setting config: {e}")
        return False


# Initialize schema if database doesn't exist
if not os.path.exists(DB_PATH):
    init_enhanced_schema()
