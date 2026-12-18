"""
Display Renderer Component

This module integrates behavior detection and face recognition results
and renders them on the video display at 15+ FPS without blocking.

Validates: Requirements 1.2, 2.5, 6.4, 7.2
"""

import cv2
import numpy as np
import logging
from typing import List, Optional
import time

from models.behavior_detector import BehaviorDetector3D
from models.face_recognition_renderer import FaceRecognitionRenderer
from models.data_models import BehaviorResult, FaceBoundingBox, IdentityMatch


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DisplayRenderer:
    """
    Renders detection results on video frames for display.
    
    Integrates behavior detection and face recognition results,
    rendering bounding boxes and labels on frames while maintaining
    15+ FPS display performance.
    
    Validates: Requirements 1.2, 2.5, 6.4, 7.2
    """
    
    def __init__(self):
        """Initialize the display renderer."""
        # Initialize renderers
        self.behavior_detector = BehaviorDetector3D()
        self.face_renderer = FaceRecognitionRenderer()
        
        # Performance tracking
        self.render_times = []
        self.max_render_time_samples = 30
        
        # Target FPS for display
        self.target_fps = 15
        self.max_render_time = 1.0 / self.target_fps  # ~66ms for 15 FPS
        
        logger.info("DisplayRenderer initialized")
    
    def render_frame(self,
                    frame: np.ndarray,
                    behavior_results: Optional[List[BehaviorResult]] = None,
                    face_results: Optional[List[dict]] = None,
                    show_confidence: bool = True) -> np.ndarray:
        """
        Render detection results on a frame.
        
        This method combines behavior detection and face recognition results
        on a single frame. It ensures rendering completes quickly to maintain
        15+ FPS display performance.
        
        Args:
            frame: Input frame to render on (BGR format)
            behavior_results: List of BehaviorResult objects from behavior detection
            face_results: List of dicts with 'face_box' and 'identity_match' from face recognition
            show_confidence: Whether to display confidence scores
            
        Returns:
            Rendered frame with all detection results
            
        Validates: Requirements 1.2, 2.5, 6.4, 7.2
        """
        start_time = time.time()
        
        try:
            # Validate input
            if frame is None or frame.size == 0:
                logger.warning("Empty or None frame provided to render_frame")
                return frame
            
            # Create a copy to avoid modifying the original
            output_frame = frame.copy()
            
            # Render behavior detection results
            if behavior_results:
                output_frame = self._render_behavior_results(
                    output_frame, behavior_results
                )
            
            # Render face recognition results
            if face_results:
                output_frame = self._render_face_results(
                    output_frame, face_results, show_confidence
                )
            
            # Track rendering performance
            render_time = time.time() - start_time
            self._track_render_time(render_time)
            
            # Log warning if rendering is too slow
            if render_time > self.max_render_time:
                logger.warning(
                    f"Rendering took {render_time*1000:.1f}ms, "
                    f"exceeds target {self.max_render_time*1000:.1f}ms for {self.target_fps} FPS"
                )
            
            return output_frame
            
        except Exception as e:
            logger.error(f"Error in render_frame: {e}", exc_info=True)
            # Return original frame on error
            return frame
    
    def _render_behavior_results(self,
                                 frame: np.ndarray,
                                 behavior_results: List[BehaviorResult]) -> np.ndarray:
        """
        Render behavior detection results on a frame.
        
        Uses the BehaviorDetector3D's render_behavior_detections method
        to draw bounding boxes and behavior labels.
        
        Args:
            frame: Frame to render on
            behavior_results: List of BehaviorResult objects
            
        Returns:
            Frame with behavior detection results rendered
            
        Validates: Requirements 2.5
        """
        try:
            if not behavior_results:
                return frame
            
            # Use BehaviorDetector3D's rendering method
            rendered_frame = self.behavior_detector.render_behavior_detections(
                frame, behavior_results
            )
            
            return rendered_frame
            
        except Exception as e:
            logger.error(f"Error rendering behavior results: {e}", exc_info=True)
            return frame
    
    def _render_face_results(self,
                            frame: np.ndarray,
                            face_results: List[dict],
                            show_confidence: bool) -> np.ndarray:
        """
        Render face recognition results on a frame.
        
        Uses the FaceRecognitionRenderer to draw bounding boxes and
        identity labels (or "Unknown" labels) for each detected face.
        
        Args:
            frame: Frame to render on
            face_results: List of dicts with 'face_box' and 'identity_match'
            show_confidence: Whether to display confidence scores
            
        Returns:
            Frame with face recognition results rendered
            
        Validates: Requirements 6.4, 7.2
        """
        try:
            if not face_results:
                return frame
            
            # Extract face boxes and identity matches
            faces = []
            identities = []
            
            for result in face_results:
                face_box = result.get('face_box')
                identity_match = result.get('identity_match')
                
                if face_box and identity_match:
                    faces.append(face_box)
                    identities.append(identity_match)
            
            if not faces:
                return frame
            
            # Use FaceRecognitionRenderer to render
            rendered_frame = self.face_renderer.render_face_recognition(
                frame, faces, identities, show_confidence
            )
            
            return rendered_frame
            
        except Exception as e:
            logger.error(f"Error rendering face results: {e}", exc_info=True)
            return frame
    
    def _track_render_time(self, render_time: float) -> None:
        """
        Track rendering performance over time.
        
        Args:
            render_time: Time taken to render the frame (seconds)
        """
        self.render_times.append(render_time)
        
        # Keep only recent samples
        if len(self.render_times) > self.max_render_time_samples:
            self.render_times.pop(0)
    
    def get_average_render_time(self) -> float:
        """
        Get the average rendering time over recent frames.
        
        Returns:
            Average render time in seconds, or 0.0 if no samples
        """
        if not self.render_times:
            return 0.0
        
        return sum(self.render_times) / len(self.render_times)
    
    def get_render_fps(self) -> float:
        """
        Calculate the rendering FPS based on average render time.
        
        Returns:
            Estimated FPS for rendering, or 0.0 if no samples
        """
        avg_time = self.get_average_render_time()
        
        if avg_time <= 0:
            return 0.0
        
        return 1.0 / avg_time
    
    def get_render_stats(self) -> dict:
        """
        Get rendering performance statistics.
        
        Returns:
            Dictionary with:
                - average_render_time: Average time per frame (seconds)
                - render_fps: Estimated rendering FPS
                - target_fps: Target FPS for display
                - is_meeting_target: Whether rendering meets target FPS
        """
        avg_time = self.get_average_render_time()
        render_fps = self.get_render_fps()
        
        return {
            'average_render_time': avg_time,
            'render_fps': render_fps,
            'target_fps': self.target_fps,
            'is_meeting_target': render_fps >= self.target_fps
        }
