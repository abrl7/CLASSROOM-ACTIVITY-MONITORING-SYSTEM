"""
Camera Inference Engine - Pose and Object-Based Behavior Detection
Uses pose estimation and object detection instead of CNN model
Supports USB connection and WiFi streaming (via Camo or similar apps)
"""

import torch
import cv2
import numpy as np
import yaml
import os
import sys
from collections import defaultdict, deque
from datetime import datetime
import base64
from io import BytesIO

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.pose_object_detector import PoseObjectBehaviorDetector
from utils.camera_utils import open_local_camera, open_network_stream


class CameraInferenceEngine:
    """Unified inference engine for external camera behavior detection"""
    
    def __init__(self, connection_type='usb', camera_id=0, camera_ip=None, port=8554, config_path="src/config.yaml", model_path=None):
        """
        Initialize camera inference engine with pose and object-based detection
        
        Args:
            connection_type: 'usb' or 'wifi'
            camera_id: Camera device ID for USB (0, 1, 2, etc.)
            camera_ip: IP address for WiFi streaming
            port: Port for WiFi streaming (default 8554 for RTSP)
            config_path: Path to config file
            model_path: Not used (kept for compatibility)
        """
        self.connection_type = connection_type
        self.camera_id = camera_id
        self.camera_ip = camera_ip
        self.port = port
        self.is_initialized = False
        self.initialization_error = None
        self.cap = None
        self.is_connected = False
        
        try:
            # Load config
            with open(config_path, 'r') as f:
                self.config = yaml.safe_load(f)
            
            # Initialize pose and object-based detector
            self.detector = PoseObjectBehaviorDetector(config_path=config_path)
            
            # Get class names from config
            self.class_names = self.config['dataset']['class_display_names']
            
            # Color map for visualization
            self.color_map = {
                'writing': (0, 255, 0),
                'sitting': (200, 200, 200),
                'reading': (255, 255, 0),
                'using_phone': (0, 0, 255),
                'hand_raising': (0, 165, 255),
                'eating': (255, 0, 255),
                'arguing': (0, 0, 139)
            }
            
            # Analytics tracking
            self.frame_count = 0
            self.behavior_counts = defaultdict(int)
            self.behavior_confidences = defaultdict(list)
            self.total_people_detected = 0
            self.start_time = datetime.now()
            
            # Latest frame for display
            self.latest_frame = None
            self.latest_display_frame = None
            
            self.is_initialized = True
            print(f"[Camera] CameraInferenceEngine initialized successfully with pose/object detection")
            
        except Exception as e:
            self.is_initialized = False
            self.initialization_error = str(e)
            print(f"[Camera] Initialization error: {e}")
            import traceback
            traceback.print_exc()

    def connect(self):
        """Connect to camera"""
        try:
            if self.connection_type == 'usb':
                return self.connect_usb()
            elif self.connection_type == 'wifi':
                return self.connect_wifi()
            else:
                return False, f"Unknown connection type: {self.connection_type}"
        except Exception as e:
            return False, f"Connection error: {str(e)}"

    def connect_usb(self):
        """Connect to camera via USB"""
        try:
            print(f"[Camera USB] Attempting connection...")
            
            # Opens the device, sets 640x480 and checks that frames arrive
            # (with a macOS camera-permission hint on failure).
            self.cap, error = open_local_camera(self.camera_id)
            if self.cap is None:
                return False, error
            
            self.is_connected = True
            print(f"[Camera USB] Connected successfully")
            return True, "Camera connected successfully"
            
        except Exception as e:
            if self.cap:
                self.cap.release()
                self.cap = None
            self.is_connected = False
            error_msg = f"Camera connection error: {str(e)}"
            print(f"[Camera] {error_msg}")
            return False, error_msg

    def connect_wifi(self):
        """Connect to a WiFi / network camera (phone camera app or IP camera).

        camera_ip may be a bare IP, "IP:port" or a full stream URL; see
        utils.camera_utils.candidate_stream_urls for what is tried.
        """
        try:
            if not self.camera_ip:
                return False, "Camera IP address or stream URL required for WiFi connection"

            print(f"[Camera WiFi] Attempting connection to {self.camera_ip}...")
            cap, url, error = open_network_stream(self.camera_ip)
            if cap is None:
                return False, error

            self.cap = cap
            self.stream_url = url
            self.is_connected = True
            return True, f"Connected to camera via WiFi ({url})"

        except Exception as e:
            self.is_connected = False
            error_msg = f"WiFi connection error: {str(e)}"
            print(f"[Camera] {error_msg}")
            return False, error_msg

    def disconnect(self):
        """Disconnect from camera"""
        try:
            if self.cap:
                self.cap.release()
                self.cap = None
            self.is_connected = False
            print(f"[Camera] Disconnected")
            return True, "Disconnected successfully"
        except Exception as e:
            return False, f"Disconnection error: {str(e)}"

    def preprocess_frame(self, frame):
        """Preprocess frame (not used with pose/object detection)"""
        # This method is kept for compatibility but not used
        # Pose and object detection work directly on raw frames
        return frame

    def preprocess_person_region(self, frame, x1, y1, x2, y2):
        """Preprocess person region (not used with pose/object detection)"""
        # This method is kept for compatibility but not used
        # Pose and object detection work directly on raw frames
        return frame[y1:y2, x1:x2]

    def smooth_behavior_prediction(self, person_id, behavior, confidence):
        """Apply temporal smoothing (delegated to detector)"""
        # Smoothing is handled by the pose_object_detector
        return behavior, confidence

    def assign_person_id(self, x1, y1, x2, y2):
        """Assign stable person ID (not used with pose/object detection)"""
        # Person tracking is handled by YOLO detection
        return 0

    def normalize_clip(self, frames):
        """Normalize frame clip (not used with pose/object detection)"""
        # This method is kept for compatibility but not used
        return None

    def predict_behavior(self, frames, confidence_threshold=0.5):
        """Predict behavior (delegated to pose_object_detector)"""
        # Behavior prediction is handled by the pose_object_detector
        return "sitting", 0.0

    def process_frame(self, frame):
        """Process frame using pose and object-based detection"""
        self.frame_count += 1
        
        # Use the pose and object detector
        person_predictions = self.detector.process_frame(frame)
        
        # Update analytics
        for person_id, (behavior, confidence, bbox) in person_predictions.items():
            self.behavior_counts[behavior] += 1
            self.behavior_confidences[behavior].append(confidence)
            self.total_people_detected += 1
        
        self.person_predictions = person_predictions
        return person_predictions

    def draw_predictions(self, frame, person_predictions):
        """Draw predictions on frame"""
        return self.detector.draw_predictions(frame, person_predictions)

    def get_frame_as_base64(self, frame):
        """Convert frame to base64 for transmission"""
        return self.detector.get_frame_as_base64(frame)

    def get_analytics(self):
        """Get current analytics"""
        return self.detector.get_analytics()

