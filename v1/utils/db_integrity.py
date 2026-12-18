"""Database integrity checker and fixer"""
import sqlite3
import os

DB_PATH = os.path.join("database", "database.db")

def check_and_fix_integrity():
    """Check and fix database integrity issues"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        print("[DB INTEGRITY] Checking database integrity...")
        
        # 1. Remove classroom_students entries with invalid classroom_id
        cursor.execute('''
            DELETE FROM classroom_students 
            WHERE classroom_id NOT IN (SELECT id FROM classrooms)
        ''')
        deleted1 = cursor.rowcount
        if deleted1 > 0:
            print(f"[DB INTEGRITY] Removed {deleted1} classroom_students entries with invalid classroom_id")
        
        # 2. Remove classroom_students entries with invalid student_id
        cursor.execute('''
            DELETE FROM classroom_students 
            WHERE student_id NOT IN (SELECT id FROM face_students)
        ''')
        deleted2 = cursor.rowcount
        if deleted2 > 0:
            print(f"[DB INTEGRITY] Removed {deleted2} classroom_students entries with invalid student_id")
        
        # 3. Remove sessions with invalid classroom_id
        cursor.execute('''
            DELETE FROM sessions 
            WHERE classroom_id IS NOT NULL 
            AND classroom_id NOT IN (SELECT id FROM classrooms)
        ''')
        deleted3 = cursor.rowcount
        if deleted3 > 0:
            print(f"[DB INTEGRITY] Removed {deleted3} sessions with invalid classroom_id")
        
        # 4. Remove session_attendance with invalid session_id
        cursor.execute('''
            DELETE FROM session_attendance 
            WHERE session_id NOT IN (SELECT session_id FROM sessions)
        ''')
        deleted4 = cursor.rowcount
        if deleted4 > 0:
            print(f"[DB INTEGRITY] Removed {deleted4} attendance records with invalid session_id")
        
        # 5. Remove behavior_analytics with invalid session_id (session_id is the database ID, not UUID)
        cursor.execute('''
            DELETE FROM behavior_analytics 
            WHERE session_id NOT IN (SELECT id FROM sessions)
        ''')
        deleted5 = cursor.rowcount
        if deleted5 > 0:
            print(f"[DB INTEGRITY] Removed {deleted5} behavior analytics with invalid session_id")
        
        conn.commit()
        
        if deleted1 + deleted2 + deleted3 + deleted4 + deleted5 == 0:
            print("[DB INTEGRITY] Database integrity check passed - no issues found")
        else:
            print(f"[DB INTEGRITY] Fixed {deleted1 + deleted2 + deleted3 + deleted4 + deleted5} integrity issues")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"[DB INTEGRITY] Error checking integrity: {e}")
        return False

if __name__ == "__main__":
    check_and_fix_integrity()
