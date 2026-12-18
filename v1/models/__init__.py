"""
Models package for the classroom monitoring system.

This package contains ML models and data structures for behavior detection,
face recognition, and attendance tracking.
"""

from models.data_models import (
    # Behavior Detection Models
    PersonBoundingBox,
    BehaviorResult,
    BehaviorSession,
    
    # Face Recognition Models
    FaceBoundingBox,
    FeatureVector,
    IdentityMatch,
    
    # Attendance Models
    AttendanceRecord,
    UnknownPersonDetection,
    
    # Analytics and Reporting Models
    AnalyticsFilter,
    AttendanceReport,
    StudentAttendanceSummary,
    
    # User and Access Control Models
    User,
    UserRole,
)

__all__ = [
    # Behavior Detection Models
    'PersonBoundingBox',
    'BehaviorResult',
    'BehaviorSession',
    
    # Face Recognition Models
    'FaceBoundingBox',
    'FeatureVector',
    'IdentityMatch',
    
    # Attendance Models
    'AttendanceRecord',
    'UnknownPersonDetection',
    
    # Analytics and Reporting Models
    'AnalyticsFilter',
    'AttendanceReport',
    'StudentAttendanceSummary',
    
    # User and Access Control Models
    'User',
    'UserRole',
]
