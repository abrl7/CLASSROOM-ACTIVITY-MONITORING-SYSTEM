"""
Thread-Safe Frame Buffer Component
Implements a circular buffer for video frames with thread-safe operations
"""

import threading
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from datetime import datetime


class FrameBuffer:
    """
    Thread-safe circular buffer for video frames
    
    Holds the most recent 30 frames in a circular buffer with thread-safe
    read/write operations. Allows capture thread to write frames without
    blocking and display thread to read latest frame without blocking.
    
    Validates: Requirements 1.1, 1.3
    """
    
    def __init__(self, max_size: int = 30):
        """
        Initialize frame buffer
        
        Args:
            max_size: Maximum number of frames to store (default: 30)
        """
        self._buffer = deque(maxlen=max_size)
        self._lock = threading.RLock()  # Reentrant lock for nested calls
        self._max_size = max_size
        self._frame_count = 0  # Total frames added
        self._last_write_time = None
        self._last_read_time = None
    
    def add_frame(self, frame: np.ndarray) -> bool:
        """
        Add a new frame to the buffer (thread-safe)
        
        Automatically overwrites oldest frame when buffer is full (circular behavior).
        This method is non-blocking and always succeeds.
        
        Args:
            frame: Video frame as numpy array
            
        Returns:
            True if frame was added successfully
            
        Raises:
            ValueError: If frame is None or invalid
        """
        if frame is None:
            raise ValueError("Frame cannot be None")
        
        if not isinstance(frame, np.ndarray):
            raise ValueError("Frame must be a numpy array")
        
        if frame.size == 0:
            raise ValueError("Frame cannot be empty")
        
        with self._lock:
            self._buffer.append({
                'frame': frame.copy(),  # Copy to prevent external modifications
                'timestamp': datetime.now(),
                'frame_id': self._frame_count
            })
            self._frame_count += 1
            self._last_write_time = datetime.now()
        
        return True
    
    def get_latest_frame(self) -> Optional[np.ndarray]:
        """
        Retrieve the most recent frame (thread-safe, non-blocking)
        
        Returns a copy of the latest frame to prevent race conditions.
        Returns None if buffer is empty.
        
        Returns:
            Latest frame as numpy array, or None if buffer is empty
        """
        with self._lock:
            if len(self._buffer) == 0:
                return None
            
            self._last_read_time = datetime.now()
            latest = self._buffer[-1]
            return latest['frame'].copy()  # Return copy to prevent external modifications
    
    def get_buffer_status(self) -> Dict[str, Any]:
        """
        Check buffer fill level and status (thread-safe)
        
        Returns:
            Dictionary containing:
                - size: Current number of frames in buffer
                - max_size: Maximum buffer capacity
                - fill_percentage: Buffer fill level as percentage (0-100)
                - is_full: Whether buffer is at capacity
                - is_empty: Whether buffer is empty
                - total_frames_added: Total number of frames added since initialization
                - last_write_time: Timestamp of last write operation (or None)
                - last_read_time: Timestamp of last read operation (or None)
        """
        with self._lock:
            current_size = len(self._buffer)
            fill_percentage = (current_size / self._max_size) * 100 if self._max_size > 0 else 0
            
            return {
                'size': current_size,
                'max_size': self._max_size,
                'fill_percentage': fill_percentage,
                'is_full': current_size == self._max_size,
                'is_empty': current_size == 0,
                'total_frames_added': self._frame_count,
                'last_write_time': self._last_write_time,
                'last_read_time': self._last_read_time
            }
    
    def clear(self) -> None:
        """
        Clear all frames from buffer (thread-safe)
        
        Resets buffer to empty state but preserves frame count statistics.
        """
        with self._lock:
            self._buffer.clear()
    
    def get_frame_by_index(self, index: int) -> Optional[np.ndarray]:
        """
        Get frame at specific index (thread-safe)
        
        Args:
            index: Index in buffer (0 = oldest, -1 = newest)
            
        Returns:
            Frame at specified index, or None if index is out of range
        """
        with self._lock:
            if len(self._buffer) == 0:
                return None
            
            try:
                frame_data = self._buffer[index]
                return frame_data['frame'].copy()
            except IndexError:
                return None
    
    def get_all_frames(self) -> list:
        """
        Get all frames in buffer (thread-safe)
        
        Returns:
            List of all frames (oldest to newest), empty list if buffer is empty
        """
        with self._lock:
            return [item['frame'].copy() for item in self._buffer]
    
    def get_frame_metadata(self, index: int = -1) -> Optional[Dict[str, Any]]:
        """
        Get metadata for frame at specific index (thread-safe)
        
        Args:
            index: Index in buffer (0 = oldest, -1 = newest)
            
        Returns:
            Dictionary with timestamp and frame_id, or None if index is out of range
        """
        with self._lock:
            if len(self._buffer) == 0:
                return None
            
            try:
                frame_data = self._buffer[index]
                return {
                    'timestamp': frame_data['timestamp'],
                    'frame_id': frame_data['frame_id']
                }
            except IndexError:
                return None
