"""
Analytics Engine for Classroom Monitoring System

This module provides storage, retrieval, filtering, and deletion functionality
for behavior analytics, attendance records, and unknown person detections.

Requirements: 4.1, 4.2, 4.6, 14.1, 14.2, 14.4, 14.5
"""

import sqlite3
import os
import time
import uuid
from datetime import datetime, timedelta
from typing import List, Optional, Tuple
from models.data_models import (
    BehaviorSession, BehaviorResult, AttendanceRecord,
    UnknownPersonDetection, AnalyticsFilter, PersonBoundingBox
)

# Database path
DATA_FOLDER = "database"
DB_PATH = os.path.join(DATA_FOLDER, "database.db")


class AnalyticsEngine:
    """
    Analytics engine for storing and retrieving classroom monitoring data.
    
    Implements retry logic, verification, and referential integrity enforcement
    as specified in Requirements 14.1, 14.2, 14.4.
    """
    
    def __init__(self, db_path: str = DB_PATH, max_retries: int = 3):
        """
        Initialize analytics engine.
        
        Args:
            db_path: Path to SQLite database
            max_retries: Maximum number of retry attempts for failed operations
        """
        self.db_path = db_path
        self.max_retries = max_retries
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection."""
        return sqlite3.connect(self.db_path)
    
    def _retry_operation(self, operation, *args, **kwargs):
        """
        Execute operation with retry logic.
        
        Requirement 14.2: Retry up to 3 times before reporting error.
        
        Args:
            operation: Function to execute
            *args: Positional arguments for operation
            **kwargs: Keyword arguments for operation
            
        Returns:
            Result of operation
            
        Raises:
            Exception: If all retry attempts fail
        """
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                result = operation(*args, **kwargs)
                return result
            except Exception as e:
                last_exception = e
                if attempt < self.max_retries - 1:
                    # Wait before retry with exponential backoff
                    time.sleep(0.1 * (2 ** attempt))
                    continue
                else:
                    break
        
        # All retries failed
        raise Exception(f"Operation failed after {self.max_retries} attempts: {last_exception}")
    
    def store_behavior_session(self, session: BehaviorSession) -> str:
        """
        Store behavior detection session with retry logic.
        
        Requirements:
        - 4.1: Store session metadata and detected behaviors
        - 4.2: Persist data in storage
        - 4.6: Record behavior type, confidence, timestamp, person ID
        - 14.1: Verify successful write before confirming
        - 14.2: Retry up to 3 times for failed writes
        
        Args:
            session: BehaviorSession object to store
            
        Returns:
            session_id: ID of stored session
            
        Raises:
            Exception: If storage fails after all retries
        """
        def _store():
            conn = self._get_connection()
            cursor = conn.cursor()
            
            try:
                # Ensure timestamps are in UTC
                start_timestamp = session.timestamp
                if start_timestamp.tzinfo is not None:
                    start_timestamp = start_timestamp.replace(tzinfo=None)
                
                end_timestamp = start_timestamp + session.duration
                duration_seconds = int(session.duration.total_seconds())
                
                # Store session metadata
                cursor.execute('''
                    INSERT INTO behavior_sessions 
                    (session_id, start_timestamp, end_timestamp, duration_seconds, person_count)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    session.session_id,
                    start_timestamp,
                    end_timestamp,
                    duration_seconds,
                    session.person_count
                ))
                
                # Store individual behavior detections
                for behavior in session.detected_behaviors:
                    detection_id = str(uuid.uuid4())
                    
                    # Ensure timestamp is in UTC
                    behavior_timestamp = behavior.timestamp
                    if behavior_timestamp.tzinfo is not None:
                        behavior_timestamp = behavior_timestamp.replace(tzinfo=None)
                    
                    cursor.execute('''
                        INSERT INTO behavior_detections
                        (detection_id, session_id, person_id, behavior_type, 
                         confidence_score, timestamp, bounding_box_x, bounding_box_y,
                         bounding_box_width, bounding_box_height, frame_capture)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        detection_id,
                        session.session_id,
                        behavior.person_id,
                        behavior.behavior_type,
                        behavior.confidence_score,
                        behavior_timestamp,
                        behavior.bounding_box.x,
                        behavior.bounding_box.y,
                        behavior.bounding_box.width,
                        behavior.bounding_box.height,
                        session.frame_captures[0] if session.frame_captures else None
                    ))
                
                conn.commit()
                
                # Requirement 14.1: Verify successful write
                cursor.execute(
                    'SELECT session_id FROM behavior_sessions WHERE session_id = ?',
                    (session.session_id,)
                )
                if cursor.fetchone() is None:
                    raise Exception("Verification failed: Session not found after insert")
                
                return session.session_id
                
            finally:
                conn.close()
        
        # Execute with retry logic
        return self._retry_operation(_store)

    
    def store_attendance_record(self, record: AttendanceRecord) -> str:
        """
        Store attendance record with retry logic and referential integrity.
        
        Requirements:
        - 6.3: Store student ID, timestamp, confidence score
        - 14.1: Verify successful write before confirming
        - 14.2: Retry up to 3 times for failed writes
        - 14.4: Enforce referential integrity with student registry
        
        Args:
            record: AttendanceRecord object to store
            
        Returns:
            record_id: ID of stored record
            
        Raises:
            Exception: If storage fails or student doesn't exist
        """
        def _store():
            conn = self._get_connection()
            cursor = conn.cursor()
            
            try:
                # Requirement 14.4: Verify student exists (referential integrity)
                cursor.execute(
                    'SELECT student_id FROM students WHERE student_id = ?',
                    (record.student_id,)
                )
                if cursor.fetchone() is None:
                    raise Exception(f"Student {record.student_id} not found in registry")
                
                # Ensure timestamp is in UTC
                timestamp = record.timestamp
                if timestamp.tzinfo is not None:
                    timestamp = timestamp.replace(tzinfo=None)
                
                # Store attendance record in enhanced table
                cursor.execute('''
                    INSERT INTO attendance_records_enhanced
                    (record_id, student_id, timestamp, confidence_score, 
                     frame_capture, session_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    record.record_id,
                    record.student_id,
                    timestamp,
                    record.confidence_score,
                    record.frame_capture,
                    record.session_id
                ))
                
                conn.commit()
                
                # Requirement 14.1: Verify successful write
                cursor.execute(
                    'SELECT record_id FROM attendance_records_enhanced WHERE record_id = ?',
                    (record.record_id,)
                )
                if cursor.fetchone() is None:
                    raise Exception("Verification failed: Record not found after insert")
                
                return record.record_id
                
            finally:
                conn.close()
        
        # Execute with retry logic
        return self._retry_operation(_store)
    
    def store_unknown_detection(self, detection: UnknownPersonDetection) -> str:
        """
        Store unknown person detection.
        
        Requirement 7.3: Store temporary ID, timestamp, consecutive frames, frame capture
        
        Args:
            detection: UnknownPersonDetection object to store
            
        Returns:
            detection_id: ID of stored detection
            
        Raises:
            Exception: If storage fails after all retries
        """
        def _store():
            conn = self._get_connection()
            cursor = conn.cursor()
            
            try:
                # Ensure timestamp is in UTC
                timestamp = detection.timestamp
                if timestamp.tzinfo is not None:
                    timestamp = timestamp.replace(tzinfo=None)
                
                cursor.execute('''
                    INSERT INTO unknown_detections
                    (detection_id, temporary_id, timestamp, consecutive_frames, frame_capture)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    detection.detection_id,
                    detection.temporary_id,
                    timestamp,
                    detection.consecutive_frames,
                    detection.frame_capture
                ))
                
                conn.commit()
                
                # Verify successful write
                cursor.execute(
                    'SELECT detection_id FROM unknown_detections WHERE detection_id = ?',
                    (detection.detection_id,)
                )
                if cursor.fetchone() is None:
                    raise Exception("Verification failed: Detection not found after insert")
                
                return detection.detection_id
                
            finally:
                conn.close()
        
        # Execute with retry logic
        return self._retry_operation(_store)

    
    def get_behavior_analytics(self, filters: AnalyticsFilter) -> List[BehaviorSession]:
        """
        Retrieve behavior analytics with filtering.
        
        Requirements:
        - 4.3: Provide user interface for viewing stored analytics
        - 4.4: Allow filtering by date range, behavior type, session duration
        - 11.1: Provide interface to view all behavior records
        - 11.2: Allow filtering by various criteria
        
        Args:
            filters: AnalyticsFilter object with filter criteria
            
        Returns:
            List of BehaviorSession objects matching the filter criteria
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            # Optimize query based on filters
            # If behavior_types or min_confidence filters are present, use JOIN to filter sessions
            if filters.behavior_types or filters.min_confidence is not None:
                # Use JOIN to get only sessions with matching behaviors
                query = '''
                    SELECT DISTINCT bs.session_id, bs.start_timestamp, bs.end_timestamp, 
                           bs.duration_seconds, bs.person_count
                    FROM behavior_sessions bs
                    INNER JOIN behavior_detections bd ON bs.session_id = bd.session_id
                    WHERE 1=1
                '''
                params = []
                
                # Apply date range filter
                if filters.start_date:
                    query += ' AND bs.start_timestamp >= ?'
                    params.append(filters.start_date)
                
                if filters.end_date:
                    query += ' AND bs.start_timestamp <= ?'
                    params.append(filters.end_date)
                
                # Apply session duration filter
                if filters.session_duration_min:
                    query += ' AND bs.duration_seconds >= ?'
                    params.append(int(filters.session_duration_min.total_seconds()))
                
                # Apply behavior type filter
                if filters.behavior_types:
                    placeholders = ','.join('?' * len(filters.behavior_types))
                    query += f' AND bd.behavior_type IN ({placeholders})'
                    params.extend(filters.behavior_types)
                
                # Apply confidence filter
                if filters.min_confidence is not None:
                    query += ' AND bd.confidence_score >= ?'
                    params.append(filters.min_confidence)
                
                query += ' ORDER BY bs.start_timestamp DESC'
                
            else:
                # No behavior filters, simple query on sessions table
                query = '''
                    SELECT session_id, start_timestamp, end_timestamp, duration_seconds, person_count
                    FROM behavior_sessions
                    WHERE 1=1
                '''
                params = []
                
                # Apply date range filter
                if filters.start_date:
                    query += ' AND start_timestamp >= ?'
                    params.append(filters.start_date)
                
                if filters.end_date:
                    query += ' AND start_timestamp <= ?'
                    params.append(filters.end_date)
                
                # Apply session duration filter
                if filters.session_duration_min:
                    query += ' AND duration_seconds >= ?'
                    params.append(int(filters.session_duration_min.total_seconds()))
                
                query += ' ORDER BY start_timestamp DESC'
            
            cursor.execute(query, params)
            sessions = cursor.fetchall()
            
            result = []
            for session_row in sessions:
                session_id, start_ts, end_ts, duration_secs, person_count = session_row
                
                # Get detected behaviors for this session
                behavior_query = '''
                    SELECT detection_id, person_id, behavior_type, confidence_score, 
                           timestamp, bounding_box_x, bounding_box_y, bounding_box_width, 
                           bounding_box_height, frame_capture
                    FROM behavior_detections
                    WHERE session_id = ?
                '''
                behavior_params = [session_id]
                
                # Apply behavior type filter
                if filters.behavior_types:
                    placeholders = ','.join('?' * len(filters.behavior_types))
                    behavior_query += f' AND behavior_type IN ({placeholders})'
                    behavior_params.extend(filters.behavior_types)
                
                # Apply confidence filter
                if filters.min_confidence is not None:
                    behavior_query += ' AND confidence_score >= ?'
                    behavior_params.append(filters.min_confidence)
                
                cursor.execute(behavior_query, behavior_params)
                detections = cursor.fetchall()
                
                # Build BehaviorResult objects
                detected_behaviors = []
                frame_captures = []
                
                for det in detections:
                    (det_id, person_id, behavior_type, confidence, timestamp,
                     bbox_x, bbox_y, bbox_w, bbox_h, frame_capture) = det
                    
                    bbox = PersonBoundingBox(
                        person_id=person_id,
                        x=bbox_x,
                        y=bbox_y,
                        width=bbox_w,
                        height=bbox_h,
                        confidence=confidence
                    )
                    
                    behavior = BehaviorResult(
                        person_id=person_id,
                        behavior_type=behavior_type,
                        confidence_score=confidence,
                        timestamp=datetime.fromisoformat(timestamp) if isinstance(timestamp, str) else timestamp,
                        bounding_box=bbox
                    )
                    detected_behaviors.append(behavior)
                    
                    if frame_capture:
                        frame_captures.append(frame_capture)
                
                # Only include session if it has matching behaviors (when filters are applied)
                if not filters.behavior_types and not filters.min_confidence:
                    # No behavior filters, include all sessions
                    include_session = True
                else:
                    # Behavior filters applied, only include if has matching behaviors
                    include_session = len(detected_behaviors) > 0
                
                if include_session:
                    session = BehaviorSession(
                        session_id=session_id,
                        timestamp=datetime.fromisoformat(start_ts) if isinstance(start_ts, str) else start_ts,
                        duration=timedelta(seconds=duration_secs),
                        detected_behaviors=detected_behaviors,
                        person_count=person_count,
                        frame_captures=frame_captures
                    )
                    result.append(session)
            
            return result
            
        finally:
            conn.close()
    
    def get_attendance_analytics(self, filters: AnalyticsFilter) -> List[AttendanceRecord]:
        """
        Retrieve attendance analytics with filtering.
        
        Requirements:
        - 11.1: Provide interface to view all attendance records
        - 11.2: Allow filtering by student name, date range, confidence threshold
        
        Args:
            filters: AnalyticsFilter object with filter criteria
            
        Returns:
            List of AttendanceRecord objects matching the filter criteria
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            # Build query with filters
            query = '''
                SELECT record_id, student_id, timestamp, confidence_score, 
                       frame_capture, session_id
                FROM attendance_records_enhanced
                WHERE 1=1
            '''
            params = []
            
            # Apply date range filter
            if filters.start_date:
                query += ' AND timestamp >= ?'
                params.append(filters.start_date)
            
            if filters.end_date:
                query += ' AND timestamp <= ?'
                params.append(filters.end_date)
            
            # Apply student ID filter
            if filters.student_ids:
                placeholders = ','.join('?' * len(filters.student_ids))
                query += f' AND student_id IN ({placeholders})'
                params.extend(filters.student_ids)
            
            # Apply confidence filter
            if filters.min_confidence is not None:
                query += ' AND confidence_score >= ?'
                params.append(filters.min_confidence)
            
            query += ' ORDER BY timestamp DESC'
            
            cursor.execute(query, params)
            records = cursor.fetchall()
            
            result = []
            for row in records:
                record_id, student_id, timestamp, confidence, frame_capture, session_id = row
                
                record = AttendanceRecord(
                    record_id=record_id,
                    student_id=student_id,
                    timestamp=datetime.fromisoformat(timestamp) if isinstance(timestamp, str) else timestamp,
                    confidence_score=confidence,
                    frame_capture=frame_capture,
                    session_id=session_id
                )
                result.append(record)
            
            return result
            
        finally:
            conn.close()
    
    def get_unknown_detections(self, filters: AnalyticsFilter) -> List[UnknownPersonDetection]:
        """
        Retrieve unknown person detections with filtering.
        
        Requirement 7.4: Allow admin to view all unknown person detections
        
        Args:
            filters: AnalyticsFilter object with filter criteria
            
        Returns:
            List of UnknownPersonDetection objects matching the filter criteria
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            # Build query with filters
            query = '''
                SELECT detection_id, temporary_id, timestamp, consecutive_frames, frame_capture
                FROM unknown_detections
                WHERE 1=1
            '''
            params = []
            
            # Apply date range filter
            if filters.start_date:
                query += ' AND timestamp >= ?'
                params.append(filters.start_date)
            
            if filters.end_date:
                query += ' AND timestamp <= ?'
                params.append(filters.end_date)
            
            query += ' ORDER BY timestamp DESC'
            
            cursor.execute(query, params)
            detections = cursor.fetchall()
            
            result = []
            for row in detections:
                detection_id, temp_id, timestamp, consecutive_frames, frame_capture = row
                
                detection = UnknownPersonDetection(
                    detection_id=detection_id,
                    temporary_id=temp_id,
                    timestamp=datetime.fromisoformat(timestamp) if isinstance(timestamp, str) else timestamp,
                    frame_capture=frame_capture,
                    consecutive_frames=consecutive_frames
                )
                result.append(detection)
            
            return result
            
        finally:
            conn.close()

    
    def delete_behavior_records(self, record_ids: List[str] = None, 
                                date_range: Tuple[datetime, datetime] = None) -> int:
        """
        Delete behavior records individually or in batch.
        
        Requirements:
        - 4.5: Allow admin to delete individual or batch records
        - 11.4: Allow admin to delete individual attendance records
        - 11.5: Allow admin to batch delete by date range
        - 11.6: Require confirmation before permanent deletion (handled by caller)
        
        Args:
            record_ids: List of session IDs to delete (for individual deletion)
            date_range: Tuple of (start_date, end_date) for batch deletion
            
        Returns:
            Number of records deleted
            
        Raises:
            ValueError: If neither record_ids nor date_range is provided
        """
        if not record_ids and not date_range:
            raise ValueError("Must provide either record_ids or date_range")
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            deleted_count = 0
            
            if record_ids:
                # Individual deletion
                placeholders = ','.join('?' * len(record_ids))
                cursor.execute(
                    f'DELETE FROM behavior_sessions WHERE session_id IN ({placeholders})',
                    record_ids
                )
                deleted_count = cursor.rowcount
            
            elif date_range:
                # Batch deletion by date range
                start_date, end_date = date_range
                cursor.execute(
                    'DELETE FROM behavior_sessions WHERE start_timestamp >= ? AND start_timestamp <= ?',
                    (start_date, end_date)
                )
                deleted_count = cursor.rowcount
            
            conn.commit()
            return deleted_count
            
        finally:
            conn.close()
    
    def delete_attendance_records(self, record_ids: List[str] = None,
                                  date_range: Tuple[datetime, datetime] = None,
                                  student_id: str = None) -> int:
        """
        Delete attendance records individually or in batch.
        
        Requirements:
        - 11.4: Allow admin to delete individual attendance records
        - 11.5: Allow admin to batch delete by date range or student name
        - 11.6: Require confirmation before permanent deletion (handled by caller)
        
        Args:
            record_ids: List of record IDs to delete (for individual deletion)
            date_range: Tuple of (start_date, end_date) for batch deletion
            student_id: Student ID for batch deletion by student
            
        Returns:
            Number of records deleted
            
        Raises:
            ValueError: If no deletion criteria provided
        """
        if not record_ids and not date_range and not student_id:
            raise ValueError("Must provide record_ids, date_range, or student_id")
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            deleted_count = 0
            
            if record_ids:
                # Individual deletion
                placeholders = ','.join('?' * len(record_ids))
                cursor.execute(
                    f'DELETE FROM attendance_records_enhanced WHERE record_id IN ({placeholders})',
                    record_ids
                )
                deleted_count = cursor.rowcount
            
            elif date_range:
                # Batch deletion by date range
                start_date, end_date = date_range
                cursor.execute(
                    'DELETE FROM attendance_records_enhanced WHERE timestamp >= ? AND timestamp <= ?',
                    (start_date, end_date)
                )
                deleted_count = cursor.rowcount
            
            elif student_id:
                # Batch deletion by student
                cursor.execute(
                    'DELETE FROM attendance_records_enhanced WHERE student_id = ?',
                    (student_id,)
                )
                deleted_count = cursor.rowcount
            
            conn.commit()
            return deleted_count
            
        finally:
            conn.close()

    
    def get_student_analytics(self, student_id: str, filters: AnalyticsFilter = None) -> dict:
        """
        Get analytics for a specific student (student-specific access).
        
        Requirements:
        - 12.1: Display only analytics data associated with student's identity
        - 12.2: Allow student to view attendance history
        - 12.3: Allow student to view behavior analytics
        - 12.5: Prevent student from accessing unknown person detections
        
        Args:
            student_id: ID of the student
            filters: Optional additional filters (date range, etc.)
            
        Returns:
            Dictionary with 'attendance' and 'behavior' keys containing respective records
        """
        if filters is None:
            filters = AnalyticsFilter(
                start_date=None,
                end_date=None,
                student_ids=[student_id],
                behavior_types=None,
                min_confidence=None,
                session_duration_min=None
            )
        else:
            # Override student_ids to ensure only this student's data
            filters.student_ids = [student_id]
        
        # Get attendance records for this student
        attendance_records = self.get_attendance_analytics(filters)
        
        # Get behavior analytics for this student
        # Note: Behavior analytics are linked to attendance through sessions
        # For now, return empty list as behavior detection doesn't directly link to students
        behavior_records = []
        
        return {
            'attendance': attendance_records,
            'behavior': behavior_records
        }
    
    def archive_student(self, student_id: str) -> bool:
        """
        Archive a student while preserving their historical analytics data.
        
        Requirement 14.5: When student is removed, change status to 'archived'
        and preserve all historical analytics data.
        
        Args:
            student_id: ID of the student to archive
            
        Returns:
            True if successful, False otherwise
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            # Change student status to 'archived'
            cursor.execute(
                'UPDATE students SET status = ? WHERE student_id = ?',
                ('archived', student_id)
            )
            
            conn.commit()
            
            # Verify the update
            cursor.execute(
                'SELECT status FROM students WHERE student_id = ?',
                (student_id,)
            )
            row = cursor.fetchone()
            
            if row and row[0] == 'archived':
                return True
            return False
            
        finally:
            conn.close()
    
    def get_student_status(self, student_id: str) -> Optional[str]:
        """
        Get the status of a student (active or archived).
        
        Args:
            student_id: ID of the student
            
        Returns:
            Status string ('active' or 'archived') or None if student not found
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                'SELECT status FROM students WHERE student_id = ?',
                (student_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return row[0]
            return None
            
        finally:
            conn.close()
    
    def generate_attendance_report(self, start_date: datetime, end_date: datetime) -> 'AttendanceReport':
        """
        Generate attendance report for a specified date range.
        
        Requirements:
        - 10.1: Allow admin to generate report for specified date range
        - 10.2: Include student name, total sessions, timestamps, average confidence
        - 10.4: Complete processing within 10 seconds for 1000 records
        - 10.5: Sort students alphabetically by name
        
        Args:
            start_date: Start of date range
            end_date: End of date range
            
        Returns:
            AttendanceReport object with aggregated student summaries
        """
        from models.data_models import AttendanceReport, StudentAttendanceSummary
        
        # Create filter for date range
        filters = AnalyticsFilter(
            start_date=start_date,
            end_date=end_date,
            student_ids=None,
            behavior_types=None,
            min_confidence=None,
            session_duration_min=None
        )
        
        # Retrieve attendance records
        attendance_records = self.get_attendance_analytics(filters)
        
        # Aggregate by student ID
        student_data = {}
        for record in attendance_records:
            student_id = record.student_id
            
            if student_id not in student_data:
                student_data[student_id] = {
                    'timestamps': [],
                    'confidences': []
                }
            
            student_data[student_id]['timestamps'].append(record.timestamp)
            student_data[student_id]['confidences'].append(record.confidence_score)
        
        # Get student names and create summaries
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            student_summaries = []
            
            for student_id, data in student_data.items():
                # Get student name from database
                cursor.execute(
                    'SELECT student_name FROM students WHERE student_id = ?',
                    (student_id,)
                )
                row = cursor.fetchone()
                student_name = row[0] if row else f"Unknown ({student_id})"
                
                # Calculate metrics
                total_sessions = len(data['timestamps'])
                session_timestamps = sorted(data['timestamps'])
                average_confidence = sum(data['confidences']) / len(data['confidences'])
                
                # Create summary
                summary = StudentAttendanceSummary(
                    student_id=student_id,
                    student_name=student_name,
                    total_sessions=total_sessions,
                    session_timestamps=session_timestamps,
                    average_confidence=average_confidence
                )
                student_summaries.append(summary)
            
            # Sort alphabetically by name (Requirement 10.5)
            student_summaries.sort(key=lambda s: s.student_name)
            
            # Create report
            report = AttendanceReport(
                report_id=str(uuid.uuid4()),
                generation_timestamp=datetime.utcnow(),
                date_range=(start_date, end_date),
                student_summaries=student_summaries
            )
            
            return report
            
        finally:
            conn.close()
    
    def export_to_csv(self, report: 'AttendanceReport', output_path: str) -> bool:
        """
        Export attendance report to CSV format.
        
        Requirement 10.3: Export attendance report in CSV format
        
        CSV Format:
        - Headers: Student ID, Student Name, Total Sessions, Average Confidence, Session Timestamps
        - Timestamps formatted as ISO 8601 strings
        - Confidence scores formatted to 2 decimal places
        - Multiple timestamps comma-separated in a single cell
        
        Args:
            report: AttendanceReport object to export
            output_path: Path to output CSV file
            
        Returns:
            True if successful, False otherwise
        """
        import csv
        
        try:
            # Create output directory if it doesn't exist
            os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)
            
            with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                
                # Write header
                writer.writerow([
                    'Student ID',
                    'Student Name',
                    'Total Sessions',
                    'Average Confidence',
                    'Session Timestamps'
                ])
                
                # Write data rows
                for summary in report.student_summaries:
                    # Format timestamps as ISO 8601 strings, comma-separated
                    timestamps_str = ', '.join([
                        ts.isoformat() for ts in summary.session_timestamps
                    ])
                    
                    # Format confidence to 2 decimal places
                    confidence_str = f"{summary.average_confidence:.2f}"
                    
                    writer.writerow([
                        summary.student_id,
                        summary.student_name,
                        summary.total_sessions,
                        confidence_str,
                        timestamps_str
                    ])
            
            return True
            
        except Exception as e:
            print(f"Error exporting to CSV: {e}")
            return False
    
    def export_to_pdf(self, report: 'AttendanceReport', output_path: str) -> bool:
        """
        Export attendance report to PDF format.
        
        Requirement 10.3: Export attendance report in PDF format
        
        PDF Format:
        - Report title and date range
        - Table with columns: Student Name, Total Sessions, Average Confidence
        - Proper formatting and alignment
        - Page breaks if needed for large reports
        
        Args:
            report: AttendanceReport object to export
            output_path: Path to output PDF file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.enums import TA_CENTER, TA_LEFT
        except ImportError:
            print("Error: reportlab library not installed. Install with: pip install reportlab")
            return False
        
        try:
            # Create output directory if it doesn't exist
            os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)
            
            # Create PDF document
            doc = SimpleDocTemplate(output_path, pagesize=letter)
            elements = []
            
            # Get styles
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                textColor=colors.HexColor('#1a1a1a'),
                spaceAfter=12,
                alignment=TA_CENTER
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Normal'],
                fontSize=12,
                textColor=colors.HexColor('#666666'),
                spaceAfter=20,
                alignment=TA_CENTER
            )
            
            # Add title
            title = Paragraph("Attendance Report", title_style)
            elements.append(title)
            
            # Add date range
            start_date_str = report.date_range[0].strftime('%Y-%m-%d')
            end_date_str = report.date_range[1].strftime('%Y-%m-%d')
            subtitle = Paragraph(f"Period: {start_date_str} to {end_date_str}", subtitle_style)
            elements.append(subtitle)
            
            elements.append(Spacer(1, 0.2 * inch))
            
            # Prepare table data
            table_data = [
                ['Student Name', 'Total Sessions', 'Average Confidence']
            ]
            
            for summary in report.student_summaries:
                table_data.append([
                    summary.student_name,
                    str(summary.total_sessions),
                    f"{summary.average_confidence:.2f}"
                ])
            
            # Create table
            table = Table(table_data, colWidths=[3.5 * inch, 1.5 * inch, 1.5 * inch])
            
            # Style the table
            table.setStyle(TableStyle([
                # Header row styling
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4472C4')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                
                # Data rows styling
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
                ('ALIGN', (0, 1), (0, -1), 'LEFT'),  # Student name left-aligned
                ('ALIGN', (1, 1), (-1, -1), 'CENTER'),  # Numbers center-aligned
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
                ('TOPPADDING', (0, 1), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 1), (-1, -1), 8),
                
                # Grid and borders
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#4472C4')),
                
                # Alternating row colors for better readability
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F2F2F2')])
            ]))
            
            elements.append(table)
            
            # Build PDF
            doc.build(elements)
            
            return True
            
        except Exception as e:
            print(f"Error exporting to PDF: {e}")
            return False

    def generate_attendance_report(self, start_date: datetime, end_date: datetime) -> 'AttendanceReport':
        """
        Generate attendance report for a specified date range.

        Requirements:
        - 10.1: Allow admin to generate report for specified date range
        - 10.2: Include student name, total sessions, timestamps, average confidence
        - 10.4: Complete processing within 10 seconds for 1000 records
        - 10.5: Sort students alphabetically by name

        Args:
            start_date: Start of date range
            end_date: End of date range

        Returns:
            AttendanceReport object with aggregated student summaries
        """
        from models.data_models import AttendanceReport, StudentAttendanceSummary

        # Create filter for date range
        filters = AnalyticsFilter(
            start_date=start_date,
            end_date=end_date,
            student_ids=None,
            behavior_types=None,
            min_confidence=None,
            session_duration_min=None
        )

        # Retrieve attendance records
        attendance_records = self.get_attendance_analytics(filters)

        # Aggregate by student ID
        student_data = {}
        for record in attendance_records:
            student_id = record.student_id

            if student_id not in student_data:
                student_data[student_id] = {
                    'timestamps': [],
                    'confidences': []
                }

            student_data[student_id]['timestamps'].append(record.timestamp)
            student_data[student_id]['confidences'].append(record.confidence_score)

        # Get student names and create summaries
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            student_summaries = []

            for student_id, data in student_data.items():
                # Get student name from database
                cursor.execute(
                    'SELECT student_name FROM students WHERE student_id = ?',
                    (student_id,)
                )
                row = cursor.fetchone()
                student_name = row[0] if row else f"Unknown ({student_id})"

                # Calculate metrics
                total_sessions = len(data['timestamps'])
                session_timestamps = sorted(data['timestamps'])
                average_confidence = sum(data['confidences']) / len(data['confidences'])

                # Create summary
                summary = StudentAttendanceSummary(
                    student_id=student_id,
                    student_name=student_name,
                    total_sessions=total_sessions,
                    session_timestamps=session_timestamps,
                    average_confidence=average_confidence
                )
                student_summaries.append(summary)

            # Sort alphabetically by name (Requirement 10.5)
            student_summaries.sort(key=lambda s: s.student_name)

            # Create report
            report = AttendanceReport(
                report_id=str(uuid.uuid4()),
                generation_timestamp=datetime.utcnow(),
                date_range=(start_date, end_date),
                student_summaries=student_summaries
            )

            return report

        finally:
            conn.close()


    def export_to_csv(self, report: 'AttendanceReport', output_path: str) -> bool:
        """
        Export attendance report to CSV format.

        Requirement 10.3: Export attendance report in CSV format

        CSV Format:
        - Headers: Student ID, Student Name, Total Sessions, Average Confidence, Session Timestamps
        - Timestamps formatted as ISO 8601 strings
        - Confidence scores formatted to 2 decimal places
        - Multiple timestamps comma-separated in a single cell

        Args:
            report: AttendanceReport object to export
            output_path: Path to output CSV file

        Returns:
            True if successful, False otherwise
        """
        import csv

        try:
            # Create output directory if it doesn't exist
            os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)

            with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)

                # Write header
                writer.writerow([
                    'Student ID',
                    'Student Name',
                    'Total Sessions',
                    'Average Confidence',
                    'Session Timestamps'
                ])

                # Write data rows
                for summary in report.student_summaries:
                    # Format timestamps as ISO 8601 strings, comma-separated
                    timestamps_str = ', '.join([
                        ts.isoformat() for ts in summary.session_timestamps
                    ])

                    # Format confidence to 2 decimal places
                    confidence_str = f"{summary.average_confidence:.2f}"

                    writer.writerow([
                        summary.student_id,
                        summary.student_name,
                        summary.total_sessions,
                        confidence_str,
                        timestamps_str
                    ])

            return True

        except Exception as e:
            print(f"Error exporting to CSV: {e}")
            return False

    def export_to_pdf(self, report: 'AttendanceReport', output_path: str) -> bool:
        """
        Export attendance report to PDF format.

        Requirement 10.3: Export attendance report in PDF format

        PDF Format:
        - Report title and date range
        - Table with columns: Student Name, Total Sessions, Average Confidence
        - Proper formatting and alignment
        - Page breaks if needed for large reports

        Args:
            report: AttendanceReport object to export
            output_path: Path to output PDF file

        Returns:
            True if successful, False otherwise
        """
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.enums import TA_CENTER, TA_LEFT
        except ImportError:
            print("Error: reportlab library not installed. Install with: pip install reportlab")
            return False

        try:
            # Create output directory if it doesn't exist
            os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)

            # Create PDF document
            doc = SimpleDocTemplate(output_path, pagesize=letter)
            elements = []

            # Get styles
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                textColor=colors.HexColor('#1a1a1a'),
                spaceAfter=12,
                alignment=TA_CENTER
            )

            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Normal'],
                fontSize=12,
                textColor=colors.HexColor('#666666'),
                spaceAfter=20,
                alignment=TA_CENTER
            )

            # Add title
            title = Paragraph("Attendance Report", title_style)
            elements.append(title)

            # Add date range
            start_date_str = report.date_range[0].strftime('%Y-%m-%d')
            end_date_str = report.date_range[1].strftime('%Y-%m-%d')
            subtitle = Paragraph(f"Period: {start_date_str} to {end_date_str}", subtitle_style)
            elements.append(subtitle)

            elements.append(Spacer(1, 0.2 * inch))

            # Prepare table data
            table_data = [
                ['Student Name', 'Total Sessions', 'Average Confidence']
            ]

            for summary in report.student_summaries:
                table_data.append([
                    summary.student_name,
                    str(summary.total_sessions),
                    f"{summary.average_confidence:.2f}"
                ])

            # Create table
            table = Table(table_data, colWidths=[3.5 * inch, 1.5 * inch, 1.5 * inch])

            # Style the table
            table.setStyle(TableStyle([
                # Header row styling
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4472C4')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),

                # Data rows styling
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
                ('ALIGN', (0, 1), (0, -1), 'LEFT'),  # Student name left-aligned
                ('ALIGN', (1, 1), (-1, -1), 'CENTER'),  # Numbers center-aligned
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
                ('TOPPADDING', (0, 1), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 1), (-1, -1), 8),

                # Grid and borders
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#4472C4')),

                # Alternating row colors for better readability
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F2F2F2')])
            ]))

            elements.append(table)

            # Build PDF
            doc.build(elements)

            return True

        except Exception as e:
            print(f"Error exporting to PDF: {e}")
            return False


