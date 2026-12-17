"""
Face Recognition Rendering Module

This module provides rendering functionality for face recognition results,
including bounding boxes, identity labels, and confidence scores.
"""

import cv2
import numpy as np
from typing import List, Tuple, Optional

from models.data_models import FaceBoundingBox, IdentityMatch


class FaceRecognitionRenderer:
    """
    Renders face recognition results on video frames.
    
    Draws bounding boxes around detected faces with identity labels
    (or "Unknown" labels) and confidence scores.
    
    Validates: Requirements 6.4, 7.2, 8.5
    """
    
    def __init__(self):
        """Initialize the face recognition renderer."""
        # Colors (BGR format)
        self.known_color = (0, 255, 0)  # Green for known persons
        self.unknown_color = (0, 0, 255)  # Red for unknown persons
        self.text_color = (255, 255, 255)  # White text
        self.bg_color = (0, 0, 0)  # Black background for text
        
        # Font settings
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        self.font_scale = 0.6
        self.font_thickness = 2
        self.line_thickness = 2
    
    def render_face_recognition(self, 
                                frame: np.ndarray,
                                faces: List[FaceBoundingBox],
                                identities: List[IdentityMatch],
                                show_confidence: bool = True) -> np.ndarray:
        """
        Render face recognition results on a frame.
        
        Draws bounding boxes and labels for each detected face. Known persons
        are shown in green, unknown persons in red with "Unknown" label.
        
        Args:
            frame: Input frame to render on
            faces: List of detected face bounding boxes
            identities: List of identity matches corresponding to faces
            show_confidence: Whether to display confidence scores
            
        Returns:
            Frame with rendered bounding boxes and labels
            
        Validates: Requirements 6.4, 7.2, 8.5
        """
        # Create a copy to avoid modifying the original
        output_frame = frame.copy()
        
        # Render each face
        for face, identity in zip(faces, identities):
            # Determine color and label based on identity
            if identity.is_unknown:
                color = self.unknown_color
                label = f"Unknown ({identity.temporary_id[:8]})"
            else:
                color = self.known_color
                label = identity.student_id or "Unknown"
            
            # Add confidence score if enabled
            if show_confidence:
                label += f" ({identity.confidence_score:.2f})"
            
            # Draw bounding box
            self._draw_bounding_box(output_frame, face, color)
            
            # Draw label
            self._draw_label(output_frame, face, label, color)
        
        return output_frame
    
    def _draw_bounding_box(self, 
                          frame: np.ndarray,
                          face: FaceBoundingBox,
                          color: Tuple[int, int, int]) -> None:
        """
        Draw a bounding box around a face.
        
        Args:
            frame: Frame to draw on
            face: Face bounding box
            color: Box color (BGR)
        """
        x1, y1 = face.x, face.y
        x2, y2 = face.x + face.width, face.y + face.height
        
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, self.line_thickness)
    
    def _draw_label(self,
                   frame: np.ndarray,
                   face: FaceBoundingBox,
                   label: str,
                   color: Tuple[int, int, int]) -> None:
        """
        Draw a label above a face bounding box.
        
        Args:
            frame: Frame to draw on
            face: Face bounding box
            label: Label text
            color: Label color (BGR)
        """
        # Get text size
        (text_width, text_height), baseline = cv2.getTextSize(
            label, self.font, self.font_scale, self.font_thickness
        )
        
        # Calculate label position (above the bounding box)
        x1 = face.x
        y1 = face.y - text_height - 10
        
        # Ensure label stays within frame bounds
        if y1 < 0:
            y1 = face.y + face.height + text_height + 10
        
        # Draw background rectangle for text
        bg_x1 = x1
        bg_y1 = y1 - text_height - 5
        bg_x2 = x1 + text_width + 10
        bg_y2 = y1 + 5
        
        cv2.rectangle(frame, (bg_x1, bg_y1), (bg_x2, bg_y2), self.bg_color, -1)
        
        # Draw text
        text_x = x1 + 5
        text_y = y1
        cv2.putText(frame, label, (text_x, text_y), self.font, 
                   self.font_scale, self.text_color, self.font_thickness)
    
    def render_face_count(self,
                         frame: np.ndarray,
                         total_faces: int,
                         known_faces: int,
                         unknown_faces: int) -> np.ndarray:
        """
        Render face count statistics on the frame.
        
        Args:
            frame: Input frame
            total_faces: Total number of detected faces
            known_faces: Number of known persons
            unknown_faces: Number of unknown persons
            
        Returns:
            Frame with statistics overlay
        """
        output_frame = frame.copy()
        
        # Create statistics text
        stats_text = [
            f"Total Faces: {total_faces}",
            f"Known: {known_faces}",
            f"Unknown: {unknown_faces}"
        ]
        
        # Draw statistics in top-left corner
        y_offset = 30
        for text in stats_text:
            cv2.putText(output_frame, text, (10, y_offset), self.font,
                       0.7, self.text_color, 2)
            y_offset += 30
        
        return output_frame
