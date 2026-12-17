"""
Core data model classes for the classroom monitoring system.

This module defines dataclasses for behavior detection, face recognition,
attendance tracking, and analytics functionality.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import List, Optional, Tuple
import numpy as np


# ============================================================================
# Behavior Detection Models
# ============================================================================

@dataclass
class PersonBoundingBox:
    """Bounding box for a detected person in a frame."""
    person_id: str
    x: int
    y: int
    width: int
    height: int
    confidence: float


@dataclass
class BehaviorResult:
    """Result of behavior classification for a detected person."""
    person_id: str
    behavior_type: str
    confidence_score: float
    timestamp: datetime
    bounding_box: PersonBoundingBox


@dataclass
class BehaviorSession:
    """Complete session data for a behavior detection run."""
    session_id: str
    timestamp: datetime
    duration: timedelta
    detected_behaviors: List[BehaviorResult]
    person_count: int
    frame_captures: List[bytes]  # Thumbnail images


# ============================================================================
# Face Recognition Models
# ============================================================================

@dataclass
class FaceBoundingBox:
    """Bounding box for a detected face in a frame."""
    face_id: str
    x: int
    y: int
    width: int
    height: int
    quality_score: float


@dataclass
class FeatureVector:
    """Facial feature vector for identity matching."""
    dimensions: np.ndarray  # 128-dimensional, normalized [0,1]
    quality_score: float
    extraction_timestamp: datetime


@dataclass
class IdentityMatch:
    """Result of matching a face to a registered identity."""
    student_id: Optional[str]  # None for unknown persons
    confidence_score: float
    is_unknown: bool
    temporary_id: Optional[str]  # For tracking unknown persons


# ============================================================================
# Attendance Models
# ============================================================================

@dataclass
class AttendanceRecord:
    """Record of a student's attendance detection."""
    record_id: str
    student_id: str
    timestamp: datetime
    confidence_score: float
    frame_capture: bytes
    session_id: str


@dataclass
class UnknownPersonDetection:
    """Record of an unknown person detected in the system."""
    detection_id: str
    temporary_id: str
    timestamp: datetime
    frame_capture: bytes
    consecutive_frames: int


# ============================================================================
# Analytics and Reporting Models
# ============================================================================

@dataclass
class AnalyticsFilter:
    """Filter criteria for querying analytics data."""
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    student_ids: Optional[List[str]]
    behavior_types: Optional[List[str]]
    min_confidence: Optional[float]
    session_duration_min: Optional[timedelta]


@dataclass
class AttendanceReport:
    """Generated attendance report for a date range."""
    report_id: str
    generation_timestamp: datetime
    date_range: Tuple[datetime, datetime]
    student_summaries: List['StudentAttendanceSummary']


@dataclass
class StudentAttendanceSummary:
    """Summary of a student's attendance for a report."""
    student_id: str
    student_name: str
    total_sessions: int
    session_timestamps: List[datetime]
    average_confidence: float


# ============================================================================
# User and Access Control Models
# ============================================================================

class UserRole(Enum):
    """User role enumeration for access control."""
    ADMIN = "admin"
    STUDENT = "student"


@dataclass
class User:
    """User account information."""
    user_id: str
    username: str
    role: UserRole
    student_id: Optional[str]  # Only for student users
