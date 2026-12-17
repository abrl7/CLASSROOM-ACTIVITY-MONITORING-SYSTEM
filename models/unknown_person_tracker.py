"""
Unknown Person Tracker for maintaining consistent temporary IDs across frames.

This module implements tracking logic to assign and maintain consistent temporary
identifiers for unknown persons detected across consecutive frames.
"""

import uuid
import time
from typing import Dict, Optional, Tuple
from datetime import datetime, timedelta
import numpy as np
import logging

from models.data_models import FaceBoundingBox, FeatureVector

logger = logging.getLogger(__name__)


class UnknownPersonTracker:
    """
    Tracks unknown persons across frames using feature similarity.
    
    Maintains consistent temporary IDs for unknown persons that appear in
    consecutive frames. Uses feature vector similarity to match unknown
    persons across frames. Automatically expires IDs after a timeout period.
    
    Validates: Requirements 7.5
    """
    
    def __init__(self, similarity_threshold: float = 0.7, timeout_seconds: float = 5.0):
        """
        Initialize the unknown person tracker.
        
        Args:
            similarity_threshold: Minimum cosine similarity to consider same person (default 0.7)
            timeout_seconds: Time in seconds before expiring an unknown person ID (default 5.0)
        """
        self.similarity_threshold = similarity_threshold
        self.timeout_seconds = timeout_seconds
        
        # Track unknown persons: temporary_id -> (features, last_seen_time, consecutive_frames)
        self._tracked_persons: Dict[str, Tuple[FeatureVector, float, int]] = {}
        
        logger.info(f"UnknownPersonTracker initialized with similarity_threshold={similarity_threshold}, "
                   f"timeout={timeout_seconds}s")
    
    def track_unknown_person(self, features: FeatureVector) -> Tuple[str, int]:
        """
        Track an unknown person and return their temporary ID.
        
        If the person matches an existing tracked unknown person (based on feature
        similarity), returns the existing temporary ID. Otherwise, creates a new
        temporary ID. Automatically expires IDs that haven't been seen for more
        than timeout_seconds.
        
        Args:
            features: Feature vector of the unknown person
            
        Returns:
            Tuple of (temporary_id, consecutive_frames)
            - temporary_id: Consistent ID for this unknown person
            - consecutive_frames: Number of consecutive frames this person has been seen
            
        Validates: Requirements 7.5
        """
        current_time = time.time()
        
        # Clean up expired IDs
        self._cleanup_expired_ids(current_time)
        
        # Try to match with existing tracked persons
        best_match_id = None
        best_similarity = -1.0
        
        for temp_id, (tracked_features, last_seen, frames) in self._tracked_persons.items():
            similarity = self._cosine_similarity(features.dimensions, tracked_features.dimensions)
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_match_id = temp_id
        
        # If we found a good match, update and return existing ID
        if best_match_id is not None and best_similarity >= self.similarity_threshold:
            # Update last seen time and increment frame count
            old_features, old_time, old_frames = self._tracked_persons[best_match_id]
            new_frames = old_frames + 1
            self._tracked_persons[best_match_id] = (features, current_time, new_frames)
            
            logger.debug(f"Matched unknown person to existing ID {best_match_id} "
                        f"(similarity={best_similarity:.3f}, frames={new_frames})")
            
            return best_match_id, new_frames
        
        # No match found - create new temporary ID
        new_temp_id = f"unknown_{uuid.uuid4().hex[:8]}"
        self._tracked_persons[new_temp_id] = (features, current_time, 1)
        
        logger.debug(f"Created new temporary ID {new_temp_id} for unknown person")
        
        return new_temp_id, 1
    
    def _cleanup_expired_ids(self, current_time: float) -> None:
        """
        Remove temporary IDs that haven't been seen for more than timeout_seconds.
        
        Args:
            current_time: Current timestamp in seconds
        """
        expired_ids = []
        
        for temp_id, (features, last_seen, frames) in self._tracked_persons.items():
            if current_time - last_seen > self.timeout_seconds:
                expired_ids.append(temp_id)
        
        for temp_id in expired_ids:
            del self._tracked_persons[temp_id]
            logger.debug(f"Expired temporary ID {temp_id} after {self.timeout_seconds}s timeout")
    
    def _cosine_similarity(self, vector1: np.ndarray, vector2: np.ndarray) -> float:
        """
        Calculate cosine similarity between two feature vectors.
        
        Args:
            vector1: First feature vector
            vector2: Second feature vector
            
        Returns:
            Cosine similarity score in range [-1, 1]
        """
        # Normalize vectors
        norm1 = np.linalg.norm(vector1)
        norm2 = np.linalg.norm(vector2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        # Calculate cosine similarity
        similarity = np.dot(vector1, vector2) / (norm1 * norm2)
        
        return float(similarity)
    
    def get_tracked_count(self) -> int:
        """
        Get the number of currently tracked unknown persons.
        
        Returns:
            Number of active temporary IDs
        """
        return len(self._tracked_persons)
    
    def clear_all(self) -> None:
        """Clear all tracked unknown persons."""
        count = len(self._tracked_persons)
        self._tracked_persons.clear()
        logger.info(f"Cleared {count} tracked unknown persons")
    
    def get_person_info(self, temporary_id: str) -> Optional[Tuple[FeatureVector, int]]:
        """
        Get information about a tracked unknown person.
        
        Args:
            temporary_id: Temporary ID to look up
            
        Returns:
            Tuple of (features, consecutive_frames) if found, None otherwise
        """
        if temporary_id in self._tracked_persons:
            features, last_seen, frames = self._tracked_persons[temporary_id]
            return features, frames
        return None
