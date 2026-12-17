"""
VideoProcessor Component
Manages webcam capture, frame buffering, and ML processing coordination
"""

import cv2
import threading
import time
import logging
import queue
from typing import Optional
from datetime import datetime
import numpy as np

from src.frame_buffer import FrameBuffer
from src.display_renderer import DisplayRenderer


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VideoProcessor:
    """
    Video processor for webcam capture and frame management
    
    Handles webcam capture in a separate thread, maintains frame buffer,
    and provides frame rate monitoring with performance warnings.
    
    Validates: Requirements 1.1, 1.2, 1.4
    """
    
    def __init__(self, buffer_size: int = 30, target_fps: int = 30):
        """
        Initialize video processor
        
        Args:
            buffer_size: Size of frame buffer (default: 30)
            target_fps: Target capture frame rate (default: 30)
        """
        self.frame_buffer = FrameBuffer(max_size=buffer_size)
        self.target_fps = target_fps
        self.capture = None
        self.capture_thread = None
        self.is_capturing = False
        self._lock = threading.Lock()
        
        # Frame rate monitoring
        self._frame_times = []
        self._frame_rate_window = 30  # Calculate FPS over last 30 frames
        self._last_warning_time = None
        self._warning_cooldown = 5.0  # Seconds between warnings
        
        # Performance thresholds
        self.min_fps_threshold = 10.0  # Log warning below this FPS
        
        # Processing queues for ML operations (thread-safe, non-blocking)
        # Using maxsize to prevent unbounded memory growth
        self.behavior_detection_queue = queue.Queue(maxsize=100)
        self.face_recognition_queue = queue.Queue(maxsize=100)
        
        # Display renderer for showing detection results
        self.display_renderer = DisplayRenderer()
        
        # Latest detection results (for rendering)
        self.latest_behavior_results = []
        self.latest_face_results = []
        self._results_lock = threading.Lock()
        
    def start_webcam_capture(self, camera_id: int = 0) -> None:
        """
        Start webcam capture in separate thread
        
        Initializes webcam, starts capture thread that continuously reads
        frames at target FPS and stores them in the frame buffer.
        
        Args:
            camera_id: Camera device ID (default: 0 for primary webcam)
            
        Raises:
            RuntimeError: If webcam cannot be opened or capture already running
        """
        with self._lock:
            if self.is_capturing:
                raise RuntimeError("Webcam capture is already running")
            
            # Open webcam
            self.capture = cv2.VideoCapture(camera_id)
            
            if not self.capture.isOpened():
                raise RuntimeError(f"Failed to open webcam with camera_id={camera_id}")
            
            # Set capture properties for optimal performance
            self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.capture.set(cv2.CAP_PROP_FPS, self.target_fps)
            
            # Start capture thread
            self.is_capturing = True
            self.capture_thread = threading.Thread(
                target=self._capture_loop,
                daemon=True,
                name="WebcamCaptureThread"
            )
            self.capture_thread.start()
            
            logger.info(f"Webcam capture started on camera {camera_id} at {self.target_fps} FPS")
    
    def stop_webcam_capture(self) -> None:
        """
        Stop webcam capture and cleanup resources
        
        Stops the capture thread, releases webcam, and clears frame buffer.
        This method is thread-safe and can be called multiple times.
        """
        with self._lock:
            if not self.is_capturing:
                return
            
            # Signal thread to stop
            self.is_capturing = False
        
        # Wait for thread to finish (outside lock to avoid deadlock)
        if self.capture_thread is not None:
            self.capture_thread.join(timeout=2.0)
            self.capture_thread = None
        
        # Release webcam
        if self.capture is not None:
            self.capture.release()
            self.capture = None
        
        # Clear buffer and frame times
        self.frame_buffer.clear()
        self._frame_times.clear()
        
        # Clear processing queues
        self._clear_queue(self.behavior_detection_queue)
        self._clear_queue(self.face_recognition_queue)
        
        logger.info("Webcam capture stopped")
    
    def get_latest_frame(self) -> Optional[np.ndarray]:
        """
        Get the most recent captured frame (non-blocking)
        
        Returns the latest frame from the buffer without blocking.
        Returns None if no frames are available.
        
        Returns:
            Latest frame as numpy array, or None if buffer is empty
        """
        return self.frame_buffer.get_latest_frame()
    
    def get_frame_rate(self) -> float:
        """
        Calculate current frame rate
        
        Computes actual FPS based on recent frame timestamps.
        Returns 0.0 if insufficient frames have been captured.
        
        Returns:
            Current frame rate in frames per second
        """
        if len(self._frame_times) < 2:
            return 0.0
        
        # Calculate FPS from recent frame times
        time_span = self._frame_times[-1] - self._frame_times[0]
        if time_span <= 0:
            return 0.0
        
        fps = (len(self._frame_times) - 1) / time_span
        return fps
    
    def _capture_loop(self) -> None:
        """
        Main capture loop running in separate thread
        
        Continuously reads frames from webcam at target FPS,
        stores them in buffer, and monitors performance.
        """
        frame_interval = 1.0 / self.target_fps
        
        while self.is_capturing:
            loop_start = time.time()
            
            # Read frame from webcam
            ret, frame = self.capture.read()
            
            if not ret:
                logger.error("Failed to read frame from webcam")
                time.sleep(frame_interval)
                continue
            
            # Add frame to buffer
            try:
                self.frame_buffer.add_frame(frame)
                
                # Update frame rate tracking
                current_time = time.time()
                self._frame_times.append(current_time)
                
                # Keep only recent frame times for FPS calculation
                if len(self._frame_times) > self._frame_rate_window:
                    self._frame_times.pop(0)
                
                # Check frame rate and log warning if below threshold
                if len(self._frame_times) >= self._frame_rate_window:
                    current_fps = self.get_frame_rate()
                    
                    if current_fps < self.min_fps_threshold:
                        self._log_performance_warning(current_fps)
                
            except Exception as e:
                logger.error(f"Error processing frame: {e}")
            
            # Sleep to maintain target FPS
            elapsed = time.time() - loop_start
            sleep_time = max(0, frame_interval - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)
    
    def _log_performance_warning(self, current_fps: float) -> None:
        """
        Log performance warning when frame rate drops below threshold
        
        Implements cooldown to avoid spamming logs with warnings.
        
        Args:
            current_fps: Current frame rate that triggered the warning
        """
        current_time = time.time()
        
        # Check cooldown
        if self._last_warning_time is not None:
            time_since_last_warning = current_time - self._last_warning_time
            if time_since_last_warning < self._warning_cooldown:
                return
        
        # Log warning
        logger.warning(
            f"Performance warning: Frame rate dropped to {current_fps:.2f} FPS "
            f"(threshold: {self.min_fps_threshold} FPS)"
        )
        
        self._last_warning_time = current_time
    
    def _clear_queue(self, q: queue.Queue) -> None:
        """
        Clear all items from a queue
        
        Args:
            q: Queue to clear
        """
        while not q.empty():
            try:
                q.get_nowait()
            except queue.Empty:
                break
    
    def get_capture_status(self) -> dict:
        """
        Get current capture status and statistics
        
        Returns:
            Dictionary containing:
                - is_capturing: Whether capture is active
                - frame_rate: Current FPS
                - buffer_status: Frame buffer status
                - target_fps: Target capture FPS
        """
        buffer_status = self.frame_buffer.get_buffer_status()
        
        return {
            'is_capturing': self.is_capturing,
            'frame_rate': self.get_frame_rate(),
            'buffer_status': buffer_status,
            'target_fps': self.target_fps
        }
    
    def enqueue_for_behavior_detection(self, frame: np.ndarray) -> None:
        """
        Add frame to behavior detection processing queue (non-blocking)
        
        Enqueues frame for asynchronous behavior detection processing.
        If queue is full, drops the oldest frame to prevent blocking
        the video display thread.
        
        Args:
            frame: Frame to process for behavior detection
            
        Validates: Requirements 1.3
        """
        try:
            # Try to add frame without blocking
            self.behavior_detection_queue.put_nowait(frame)
        except queue.Full:
            # Queue is full - drop oldest frame and add new one
            try:
                self.behavior_detection_queue.get_nowait()
                self.behavior_detection_queue.put_nowait(frame)
                logger.debug("Behavior detection queue full - dropped oldest frame")
            except (queue.Empty, queue.Full):
                # Race condition - just skip this frame
                logger.debug("Behavior detection queue full - skipped frame")
    
    def enqueue_for_face_recognition(self, frame: np.ndarray) -> None:
        """
        Add frame to face recognition processing queue (non-blocking)
        
        Enqueues frame for asynchronous face recognition processing.
        If queue is full, drops the oldest frame to prevent blocking
        the video display thread.
        
        Args:
            frame: Frame to process for face recognition
            
        Validates: Requirements 1.3
        """
        try:
            # Try to add frame without blocking
            self.face_recognition_queue.put_nowait(frame)
        except queue.Full:
            # Queue is full - drop oldest frame and add new one
            try:
                self.face_recognition_queue.get_nowait()
                self.face_recognition_queue.put_nowait(frame)
                logger.debug("Face recognition queue full - dropped oldest frame")
            except (queue.Empty, queue.Full):
                # Race condition - just skip this frame
                logger.debug("Face recognition queue full - skipped frame")
    
    def update_behavior_results(self, behavior_results: list) -> None:
        """
        Update the latest behavior detection results for display.
        
        This method should be called by the BehaviorWorkerPool when new
        detection results are available.
        
        Args:
            behavior_results: List of BehaviorResult objects
            
        Validates: Requirements 2.5
        """
        with self._results_lock:
            self.latest_behavior_results = behavior_results if behavior_results else []
    
    def update_face_results(self, face_results: list) -> None:
        """
        Update the latest face recognition results for display.
        
        This method should be called by the FaceRecognitionWorkerPool when new
        recognition results are available.
        
        Args:
            face_results: List of dicts with 'face_box' and 'identity_match'
            
        Validates: Requirements 6.4, 7.2
        """
        with self._results_lock:
            self.latest_face_results = face_results if face_results else []
    
    def get_rendered_frame(self, show_confidence: bool = True) -> Optional[np.ndarray]:
        """
        Get the latest frame with detection results rendered on it.
        
        This method retrieves the latest captured frame and renders both
        behavior detection and face recognition results on it. The rendering
        is designed to be fast and non-blocking to maintain 15+ FPS display.
        
        Args:
            show_confidence: Whether to display confidence scores
            
        Returns:
            Rendered frame with detection results, or None if no frame available
            
        Validates: Requirements 1.2, 2.5, 6.4, 7.2
        """
        # Get latest frame (non-blocking)
        frame = self.get_latest_frame()
        
        if frame is None:
            return None
        
        # Get latest detection results (thread-safe)
        with self._results_lock:
            behavior_results = self.latest_behavior_results.copy()
            face_results = self.latest_face_results.copy()
        
        # Render detection results on frame
        rendered_frame = self.display_renderer.render_frame(
            frame,
            behavior_results=behavior_results,
            face_results=face_results,
            show_confidence=show_confidence
        )
        
        return rendered_frame
    
    def get_render_stats(self) -> dict:
        """
        Get rendering performance statistics.
        
        Returns:
            Dictionary with rendering performance metrics
        """
        return self.display_renderer.get_render_stats()
