"""
Unified Inference Engine for Classroom Behavior Detection
Uses trained CNN model + MediaPipe Pose for accurate behavior detection

IMPROVEMENTS:
- Enhanced person detection with deduplication (fixes multiple person detection issue)
- Stricter YOLO confidence threshold (0.6) and NMS
- IoU-based bounding box deduplication
- Area-based filtering to remove false positives
- Improved visual feedback with person count and warnings
- Debug mode for troubleshooting detection issues
- MediaPipe Pose estimation for pose-based behavior detection
- Hybrid approach: CNN + Pose rules for better accuracy
"""

import torch
import cv2
import numpy as np
import yaml
import os
import sys
from collections import deque
import time
import argparse
import albumentations as A
import mediapipe as mp

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.tdcnn_model import create_model
from models.yolo_tracker import YOLOTracker


class UnifiedBehaviorDetector:
    """
    Unified detector using trained CNN model for behavior detection
    Works across different cameras, lighting, angles, and distances
    """
    
    def __init__(self, config_path="src/config.yaml", model_path="models/trained_models/best_behavior_model.pth"):
        """Initialize detector with trained model"""
        # Load config
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)
        
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"[INFO] Using device: {self.device}")
        
        # Load trained CNN model
        print(f"[INFO] Loading trained model from {model_path}...")
        self.model = create_model(
            num_classes=self.config['model']['num_classes'],
            device=self.device,
            dropout_rate=self.config['model']['dropout']
        )
        
        if os.path.exists(model_path):
            checkpoint = torch.load(model_path, map_location=self.device)
            self.model.load_state_dict(checkpoint['model_state_dict'])
            print(f"[OK] Model loaded (Epoch {checkpoint['epoch']}, Val F1: {checkpoint['val_f1']:.4f})")
        else:
            print(f"[ERROR] Model not found at {model_path}")
            raise FileNotFoundError(f"Model not found at {model_path}")
        
        self.model.eval()
        
        # Load YOLO tracker for student detection with higher confidence
        self.yolo_tracker = YOLOTracker(confidence_threshold=0.6)  # Increased from 0.5 to 0.6
        print(f"[OK] YOLO tracker loaded")
        
        # Class names and colors
        self.class_names = self.config["dataset"]["class_display_names"]
        self.color_map = {
            'writing': (0, 255, 0), 
            'sitting': (200, 200, 200), 
            'reading': (255, 255, 0),
            'using_phone': (0, 0, 255), 
            'hand_raising': (0, 165, 255), 
            'eating': (255, 0, 255),
            'arguing': (0, 0, 139)
        }
        
        # Temporal smoothing - keep history of predictions
        self.prediction_history = {}  # student_id -> deque of predictions
        self.smoothing_window = 20
        
        # Frame buffer for each student (for temporal CNN input)
        # Use lists (growing) instead of deques (fixed) to match test_inference behavior
        # This ensures uniform temporal sampling from frame 0 to current frame
        self.frame_buffers = {}  # student_id -> list of frames (grows with video)
        self.seq_len = self.config['model']['sequence_length']
        
        # FPS tracking
        self.fps_history = deque(maxlen=30)
        self.last_time = time.time()
        
        # Bounding box deduplication - prevent multiple detections of same person
        self.iou_threshold = 0.5  # IoU threshold for considering boxes as duplicates
        
        # Debug mode
        self.debug_mode = False  # Set to True for detailed logging
        
        # Initialize MediaPipe Pose
        print(f"[INFO] Initializing MediaPipe Pose...")
        self.mp_pose = mp.solutions.pose
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
        self.pose = self.mp_pose.Pose(
            static_image_mode=False,
            model_complexity=1,  # 0=Lite, 1=Full, 2=Heavy
            smooth_landmarks=True,
            enable_segmentation=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        print(f"[OK] MediaPipe Pose loaded")
        
        # Initialize YOLO for object detection (phone, pen, book)
        print(f"[INFO] Initializing YOLO for object detection...")
        from ultralytics import YOLO
        self.object_detector = YOLO('models/yolov8n.pt')
        
        # COCO class IDs for relevant objects
        self.object_classes = {
            67: 'cell phone',  # COCO class 67
            73: 'book',        # COCO class 73
            # Note: Pen is not in COCO, we'll infer from hand position + no phone/book
        }
        print(f"[OK] Object detector loaded")
        
        # Pose-based behavior detection
        self.use_pose_estimation = True  # Enable/disable pose-based detection
        self.use_object_detection = True  # Enable/disable object detection
        self.pose_history = {}  # student_id -> deque of pose landmarks
        self.pose_smoothing_window = 5
        self.object_history = {}  # student_id -> deque of detected objects
        self.object_smoothing_window = 10
        
        print(f"[INFO] Unified inference engine ready")
        print(f"[INFO] Detection settings: confidence={0.6}, iou_threshold={self.iou_threshold}")
        print(f"[INFO] Pose estimation: {'ENABLED' if self.use_pose_estimation else 'DISABLED'}")
        print(f"[INFO] Object detection: {'ENABLED' if self.use_object_detection else 'DISABLED'}")

    def extract_and_normalize_clip(self, frames):
        """Extract clip from frames and normalize for model input - MUST MATCH TRAINING"""
        if len(frames) < self.seq_len:
            return None
        
        # CRITICAL: Use same sampling strategy as test_inference
        # Sample uniformly from frame 0 to current frame (growing window)
        # This matches how test_inference samples during video playback
        
        if len(frames) == self.seq_len:
            # Already have correct number of frames
            clip = frames
        else:
            # Uniform sampling from 0 to current frame (matches test_inference)
            current_frame_idx = len(frames) - 1
            indices = np.linspace(0, current_frame_idx, self.seq_len, dtype=int)
            clip = [frames[i] for i in indices]
        
        clip = np.array(clip, dtype=np.uint8)
        
        # CRITICAL: Match training normalization exactly
        # 1. Convert uint8 to float32 and normalize to [0, 1]
        clip = clip.astype(np.float32) / 255.0
        
        # 2. Apply ImageNet normalization with proper reshape for broadcasting
        # MUST use reshape(1, 1, 1, 3) to match video_inference(s).py
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 1, 1, 3)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 1, 1, 3)
        clip = (clip - mean) / std
        
        # 3. Convert to tensor and permute: (T, H, W, C) -> (C, T, H, W)
        clip = torch.from_numpy(clip).permute(3, 0, 1, 2).unsqueeze(0)
        
        return clip
    


    def predict_behavior(self, frames, use_tta=True):
        """Predict behavior from frame sequence using trained CNN model with TTA"""
        if len(frames) < self.seq_len:
            return "sitting", 0.3
        
        # CRITICAL: Suppress predictions during warm-up period
        # Early frames have limited temporal context, leading to false positives
        # seq_len = 16 frames, at 30 FPS = 0.53 seconds
        # Warm-up: 20 frames = 0.67 seconds (1.25x sequence length)
        # This balances latency vs. false positive suppression
        if len(frames) < 20:
            return "sitting", 0.0
        
        # Extract and normalize clip
        clip = self.extract_and_normalize_clip(frames)
        if clip is None:
            return "sitting", 0.3
        
        # Run inference with test-time augmentation
        predictions = []
        confidences = []
        
        with torch.no_grad():
            clip = clip.to(self.device)
            
            # Original prediction
            output = self.model(clip)
            probs = torch.softmax(output, dim=1)
            confidence, pred_idx = torch.max(probs, dim=1)
            predictions.append(pred_idx.item())
            confidences.append(probs[0].cpu().numpy())
            
            # TTA: Horizontal flip
            if use_tta:
                clip_flipped = torch.flip(clip, dims=[-1])
                output_flipped = self.model(clip_flipped)
                probs_flipped = torch.softmax(output_flipped, dim=1)
                predictions.append(torch.argmax(probs_flipped, dim=1).item())
                confidences.append(probs_flipped[0].cpu().numpy())
        
        # Ensemble: average probabilities
        avg_probs = np.mean(confidences, axis=0)
        
        final_pred_idx = np.argmax(avg_probs)
        final_confidence = avg_probs[final_pred_idx]
        
        behavior = self.class_names[final_pred_idx]
        
        # Class-specific confidence thresholds
        class_confidence_thresholds = {
            'using_phone': 0.8,
            'arguing': 0.6,
            'eating': 0.6,
            'hand_raising': 0.4,
            'reading': 0.3,
            'writing': 0.4,
            'sitting': 0.5
        }
        
        # Use class-specific confidence threshold
        class_threshold = class_confidence_thresholds.get(behavior, 0.5)
        
        # If confidence is below class-specific threshold, default to sitting
        if final_confidence < class_threshold:
            behavior = "sitting"
        else:
            # CRITICAL: Eating/Using_Phone Disambiguation
            # Root cause: Both behaviors involve hand-to-face motion
            # Model confusion: eating → using_phone (3 test set misclassifications)
            # Solution: When using_phone is predicted with moderate confidence,
            # check if eating confidence is close. If so, default to eating.
            
            if behavior == 'using_phone' and final_confidence < 0.75:
                # Get eating class index (class 1 in config)
                eating_idx = 1  # eating is class 1
                eating_confidence = avg_probs[eating_idx]
                
                # If eating is close to using_phone (>85% of using_phone confidence),
                # it's likely eating, not using_phone
                if eating_confidence > final_confidence * 0.85:
                    behavior = 'eating'
                    final_confidence = eating_confidence
        
        return behavior, final_confidence

    def get_smoothed_prediction(self, student_id, current_prediction, confidence):
        """
        Apply light temporal smoothing - don't lock onto one prediction
        """
        if student_id not in self.prediction_history:
            self.prediction_history[student_id] = deque(maxlen=self.smoothing_window)
        
        # Add current prediction to history
        self.prediction_history[student_id].append(current_prediction)
        
        # Light smoothing: only use history if we have strong agreement
        if len(self.prediction_history[student_id]) >= 3:
            # Count occurrences
            behavior_counts = {}
            for pred in self.prediction_history[student_id]:
                behavior_counts[pred] = behavior_counts.get(pred, 0) + 1
            
            # Get most common behavior
            most_common = max(behavior_counts, key=behavior_counts.get)
            most_common_count = behavior_counts[most_common]
            
            # Only use smoothed prediction if we have strong agreement (>60%)
            agreement_ratio = most_common_count / len(self.prediction_history[student_id])
            
            if agreement_ratio > 0.6:
                smoothed_confidence = agreement_ratio
                return most_common, smoothed_confidence
        
        # Otherwise, trust current prediction more
        return current_prediction, confidence

    def calculate_iou(self, box1, box2):
        """Calculate Intersection over Union (IoU) between two bounding boxes"""
        x1_1, y1_1, x2_1, y2_1 = box1
        x1_2, y1_2, x2_2, y2_2 = box2
        
        # Calculate intersection area
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)
        
        if x2_i < x1_i or y2_i < y1_i:
            return 0.0
        
        intersection = (x2_i - x1_i) * (y2_i - y1_i)
        
        # Calculate union area
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0
    
    def deduplicate_detections(self, students):
        """Remove duplicate detections of the same person using IoU"""
        if len(students) <= 1:
            return students
        
        # Sort by bbox area (larger boxes first - usually more reliable)
        students_sorted = sorted(students, key=lambda s: (s['bbox'][2] - s['bbox'][0]) * (s['bbox'][3] - s['bbox'][1]), reverse=True)
        
        deduplicated = []
        removed_count = 0
        
        for student in students_sorted:
            is_duplicate = False
            for kept_student in deduplicated:
                iou = self.calculate_iou(student['bbox'], kept_student['bbox'])
                if iou > self.iou_threshold:
                    is_duplicate = True
                    removed_count += 1
                    if self.debug_mode:
                        print(f"[DEBUG] Removed duplicate detection (IoU={iou:.2f})")
                    break
            
            if not is_duplicate:
                deduplicated.append(student)
        
        if removed_count > 0 and self.debug_mode:
            print(f"[DEBUG] Deduplication: {len(students)} → {len(deduplicated)} (removed {removed_count})")
        
        return deduplicated
    
    def enable_debug_mode(self):
        """Enable debug mode for detailed logging"""
        self.debug_mode = True
        print("[INFO] Debug mode enabled")
    
    def disable_debug_mode(self):
        """Disable debug mode"""
        self.debug_mode = False
        print("[INFO] Debug mode disabled")
    
    def detect_objects_in_hand(self, frame, bbox, wrist_positions):
        """
        Detect objects near hand positions (phone, book, pen)
        Returns: dict of detected objects with confidence
        """
        x1, y1, x2, y2 = bbox
        
        # Extract person region with some padding for objects
        h, w = frame.shape[:2]
        pad = 50  # pixels
        x1_pad = max(0, x1 - pad)
        y1_pad = max(0, y1 - pad)
        x2_pad = min(w, x2 + pad)
        y2_pad = min(h, y2 + pad)
        
        person_region = frame[y1_pad:y2_pad, x1_pad:x2_pad]
        
        if person_region.size == 0:
            return {}
        
        # Run YOLO object detection on person region
        results = self.object_detector(
            person_region,
            conf=0.3,  # Lower confidence for small objects
            iou=0.5,
            verbose=False,
            classes=[67, 73]  # Only detect cell phone and book
        )[0]
        
        detected_objects = {}
        
        if results.boxes is not None:
            for box in results.boxes:
                class_id = int(box.cls)
                confidence = float(box.conf)
                
                if class_id in self.object_classes:
                    obj_name = self.object_classes[class_id]
                    
                    # Get object bounding box in person region coordinates
                    obj_x1, obj_y1, obj_x2, obj_y2 = box.xyxy[0].cpu().numpy()
                    
                    # Convert to frame coordinates
                    obj_x1 += x1_pad
                    obj_y1 += y1_pad
                    obj_x2 += x1_pad
                    obj_y2 += y1_pad
                    
                    # Calculate object center
                    obj_center_x = (obj_x1 + obj_x2) / 2
                    obj_center_y = (obj_y1 + obj_y2) / 2
                    
                    # Check if object is near any wrist
                    near_hand = False
                    for wrist_x, wrist_y in wrist_positions:
                        # Convert normalized coordinates to pixel coordinates
                        wrist_px = x1 + wrist_x * (x2 - x1)
                        wrist_py = y1 + wrist_y * (y2 - y1)
                        
                        # Calculate distance
                        distance = np.sqrt((obj_center_x - wrist_px)**2 + (obj_center_y - wrist_py)**2)
                        
                        # Object should be within 150 pixels of wrist
                        if distance < 150:
                            near_hand = True
                            break
                    
                    if near_hand:
                        detected_objects[obj_name] = {
                            'confidence': confidence,
                            'bbox': [obj_x1, obj_y1, obj_x2, obj_y2],
                            'center': [obj_center_x, obj_center_y]
                        }
                        
                        if self.debug_mode:
                            print(f"[OBJECT] Detected {obj_name} near hand (conf={confidence:.2f})")
        
        return detected_objects
    
    def get_smoothed_objects(self, student_id, detected_objects):
        """Apply temporal smoothing to object detections"""
        if student_id not in self.object_history:
            self.object_history[student_id] = deque(maxlen=self.object_smoothing_window)
        
        # Add current detections to history
        self.object_history[student_id].append(detected_objects)
        
        # Count object occurrences in history
        object_counts = {}
        for hist_objects in self.object_history[student_id]:
            for obj_name in hist_objects:
                object_counts[obj_name] = object_counts.get(obj_name, 0) + 1
        
        # Return objects that appear in at least 30% of history
        threshold = len(self.object_history[student_id]) * 0.3
        smoothed_objects = {
            obj: count for obj, count in object_counts.items() 
            if count >= threshold
        }
        
        return smoothed_objects
    
    def detect_pose_behavior(self, frame, bbox):
        """
        Detect behavior based on pose landmarks
        Returns: (behavior, confidence, landmarks)
        """
        x1, y1, x2, y2 = bbox
        
        # Extract person region
        person_roi = frame[y1:y2, x1:x2]
        if person_roi.size == 0:
            return None, 0.0, None
        
        # Convert BGR to RGB for MediaPipe
        person_rgb = cv2.cvtColor(person_roi, cv2.COLOR_BGR2RGB)
        
        # Process with MediaPipe Pose
        results = self.pose.process(person_rgb)
        
        if not results.pose_landmarks:
            return None, 0.0, None
        
        landmarks = results.pose_landmarks.landmark
        
        # Extract key landmarks
        nose = landmarks[self.mp_pose.PoseLandmark.NOSE]
        left_shoulder = landmarks[self.mp_pose.PoseLandmark.LEFT_SHOULDER]
        right_shoulder = landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER]
        left_elbow = landmarks[self.mp_pose.PoseLandmark.LEFT_ELBOW]
        right_elbow = landmarks[self.mp_pose.PoseLandmark.RIGHT_ELBOW]
        left_wrist = landmarks[self.mp_pose.PoseLandmark.LEFT_WRIST]
        right_wrist = landmarks[self.mp_pose.PoseLandmark.RIGHT_WRIST]
        left_hip = landmarks[self.mp_pose.PoseLandmark.LEFT_HIP]
        right_hip = landmarks[self.mp_pose.PoseLandmark.RIGHT_HIP]
        left_ear = landmarks[self.mp_pose.PoseLandmark.LEFT_EAR]
        right_ear = landmarks[self.mp_pose.PoseLandmark.RIGHT_EAR]
        
        # Calculate average shoulder and hip positions
        shoulder_y = (left_shoulder.y + right_shoulder.y) / 2
        hip_y = (left_hip.y + right_hip.y) / 2
        
        # Collect wrist positions for object detection
        wrist_positions = []
        if left_wrist.visibility > 0.5:
            wrist_positions.append((left_wrist.x, left_wrist.y))
        if right_wrist.visibility > 0.5:
            wrist_positions.append((right_wrist.x, right_wrist.y))
        
        # Behavior detection rules
        behavior = "sitting"
        confidence = 0.5
        
        # Rule 1: Hand Raising Detection
        # Check if either wrist is above shoulder level
        left_hand_raised = left_wrist.y < left_shoulder.y - 0.1 and left_wrist.visibility > 0.5
        right_hand_raised = right_wrist.y < right_shoulder.y - 0.1 and right_wrist.visibility > 0.5
        
        if left_hand_raised or right_hand_raised:
            # Check if hand is raised high (above head level)
            if (left_hand_raised and left_wrist.y < nose.y) or (right_hand_raised and right_wrist.y < nose.y):
                behavior = "hand_raising"
                confidence = 0.9
                if self.debug_mode:
                    print(f"[POSE] Hand raised detected (wrist above nose)")
                return behavior, confidence, results.pose_landmarks  # Return early for hand raising
        
        # Rule 2: Using Phone Detection
        # Check if hand is near ear (phone call gesture)
        left_hand_near_ear = (
            abs(left_wrist.x - left_ear.x) < 0.15 and 
            abs(left_wrist.y - left_ear.y) < 0.15 and
            left_wrist.visibility > 0.5 and
            left_ear.visibility > 0.5
        )
        right_hand_near_ear = (
            abs(right_wrist.x - right_ear.x) < 0.15 and 
            abs(right_wrist.y - right_ear.y) < 0.15 and
            right_wrist.visibility > 0.5 and
            right_ear.visibility > 0.5
        )
        
        if left_hand_near_ear or right_hand_near_ear:
            behavior = "using_phone"
            confidence = 0.85
            if self.debug_mode:
                print(f"[POSE] Phone usage detected (hand near ear)")
        
        # Rule 3: Writing Detection
        # Check if hand is in front of body at desk level (between hip and shoulder)
        left_hand_writing = (
            left_wrist.y > shoulder_y and 
            left_wrist.y < hip_y and
            left_wrist.visibility > 0.5 and
            left_elbow.y > shoulder_y
        )
        right_hand_writing = (
            right_wrist.y > shoulder_y and 
            right_wrist.y < hip_y and
            right_wrist.visibility > 0.5 and
            right_elbow.y > shoulder_y
        )
        
        if (left_hand_writing or right_hand_writing) and behavior == "sitting":
            # Check if hand is relatively stable (not raised, not near ear)
            if not (left_hand_raised or right_hand_raised or left_hand_near_ear or right_hand_near_ear):
                behavior = "writing"
                confidence = 0.7
                if self.debug_mode:
                    print(f"[POSE] Writing detected (hand at desk level)")
        
        # Rule 4: Eating Detection
        # Check if hand is near mouth/nose area
        left_hand_near_mouth = (
            abs(left_wrist.y - nose.y) < 0.15 and
            left_wrist.x > nose.x - 0.2 and
            left_wrist.x < nose.x + 0.2 and
            left_wrist.visibility > 0.5
        )
        right_hand_near_mouth = (
            abs(right_wrist.y - nose.y) < 0.15 and
            right_wrist.x > nose.x - 0.2 and
            right_wrist.x < nose.x + 0.2 and
            right_wrist.visibility > 0.5
        )
        
        if (left_hand_near_mouth or right_hand_near_mouth) and not (left_hand_near_ear or right_hand_near_ear):
            behavior = "eating"
            confidence = 0.75
            if self.debug_mode:
                print(f"[POSE] Eating detected (hand near mouth)")
        
        # Rule 5: Reading Detection
        # Check if person is leaning forward (head lower than normal sitting position)
        head_leaning = nose.y > shoulder_y - 0.1
        hands_down = (
            left_wrist.y > shoulder_y and 
            right_wrist.y > shoulder_y and
            left_wrist.visibility > 0.5 and
            right_wrist.visibility > 0.5
        )
        
        if head_leaning and hands_down and behavior == "sitting":
            behavior = "reading"
            confidence = 0.65
            if self.debug_mode:
                print(f"[POSE] Reading detected (head leaning, hands down)")
        
        return behavior, confidence, results.pose_landmarks
    
    def combine_predictions(self, cnn_behavior, cnn_confidence, pose_behavior, pose_confidence, detected_objects=None):
        """
        Combine CNN, pose, and object detection predictions using weighted voting
        Object detection has highest priority for disambiguation
        Pose detection has priority for specific gestures (hand raising)
        CNN has priority for complex behaviors (arguing)
        """
        # PRIORITY 1: Object-based disambiguation
        if detected_objects and self.use_object_detection:
            # If holding phone, it's using_phone (unless hand is raised)
            if 'cell phone' in detected_objects:
                if pose_behavior != 'hand_raising':
                    if self.debug_mode:
                        print(f"[OBJECT] Phone detected → using_phone")
                    return 'using_phone', 0.95
            
            # If holding book, it's reading
            if 'book' in detected_objects:
                if self.debug_mode:
                    print(f"[OBJECT] Book detected → reading")
                return 'reading', 0.90
            
            # If hand at desk level but no phone/book detected, likely writing (pen/pencil)
            if pose_behavior == 'writing' and 'cell phone' not in detected_objects:
                if self.debug_mode:
                    print(f"[OBJECT] No phone detected + writing pose → writing")
                return 'writing', 0.85
        
        # PRIORITY 2: High-confidence pose detections for gestures
        if pose_behavior == 'hand_raising' and pose_confidence > 0.8:
            return pose_behavior, pose_confidence
        
        # PRIORITY 3: Phone usage with hand near ear (even without object detection)
        if pose_behavior == 'using_phone' and pose_confidence > 0.8:
            # Only if no book detected
            if not detected_objects or 'book' not in detected_objects:
                return pose_behavior, pose_confidence
        
        # PRIORITY 4: Medium-confidence pose detections for eating
        if pose_behavior == 'eating' and pose_confidence > 0.7:
            # If CNN also predicts eating or using_phone, trust pose
            if cnn_behavior in ['eating', 'using_phone']:
                return 'eating', (pose_confidence + cnn_confidence) / 2
            return pose_behavior, pose_confidence
        
        # PRIORITY 5: Writing with object context
        if pose_behavior == 'writing' and pose_confidence > 0.6:
            # If no phone detected and hand at desk level, likely writing
            if not detected_objects or 'cell phone' not in detected_objects:
                if cnn_behavior in ['writing', 'sitting']:
                    return 'writing', (pose_confidence + cnn_confidence) / 2
                return 'writing', pose_confidence
        
        # PRIORITY 6: Reading - prefer CNN (more reliable for this behavior)
        if cnn_behavior == 'reading' and cnn_confidence > 0.5:
            return cnn_behavior, cnn_confidence
        
        # PRIORITY 7: Arguing - only CNN can detect (requires temporal context)
        if cnn_behavior == 'arguing' and cnn_confidence > 0.6:
            return cnn_behavior, cnn_confidence
        
        # PRIORITY 8: Default - use higher confidence prediction
        if pose_confidence > cnn_confidence:
            return pose_behavior, pose_confidence
        else:
            return cnn_behavior, cnn_confidence
    
    def run_webcam(self, camera_id=0):
        """Run inference on webcam using trained CNN model"""
        cap = cv2.VideoCapture(camera_id)
        
        if not cap.isOpened():
            print("[ERROR] Could not open camera")
            return
        
        # Set camera properties for better detection
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_FPS, 30)
        
        print(f"\n[START] Starting inference (Camera {camera_id})")
        print("Using trained CNN model + MediaPipe Pose + Object Detection")
        print("\nControls:")
        print("  'q' - Quit")
        print("  'd' - Toggle debug mode")
        print("  'p' - Toggle pose estimation")
        print("  'o' - Toggle object detection")
        print("  'r' - Reset frame buffers")
        print()
        
        frame_count = 0
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            
            # Detect students in frame
            active_students = self.yolo_tracker.get_tracks(frame)
            
            # Deduplicate detections (remove multiple detections of same person)
            active_students = self.deduplicate_detections(active_students)
            
            # Display frame
            display_frame = frame.copy()
            
            # Debug: Print detection count
            if self.debug_mode or (frame_count % 30 == 0):
                print(f"[DEBUG] Frame {frame_count}: Detected {len(active_students)} person(s)")
                if self.debug_mode and len(active_students) > 0:
                    for i, student in enumerate(active_students):
                        bbox = student['bbox']
                        area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
                        print(f"  Person {i+1} (ID {student['id']}): bbox={bbox}, area={area}")
            
            # Process each student
            for student in active_students:
                sid = str(student['id'])
                bbox = student['bbox']
                x1, y1, x2, y2 = bbox
                
                # Initialize frame buffer for this student if needed
                if sid not in self.frame_buffers:
                    self.frame_buffers[sid] = []  # Growing list (matches test_inference)
                
                # Extract student region (BGR from OpenCV)
                student_region = frame[y1:y2, x1:x2]
                h, w = student_region.shape[:2]
                
                # CRITICAL: Match training preprocessing exactly
                # Training uses: center crop to square, then resize to 112x112
                min_dim = min(h, w)
                start_x = (w - min_dim) // 2
                start_y = (h - min_dim) // 2
                student_region = student_region[start_y:start_y + min_dim, start_x:start_x + min_dim]
                
                # Now resize to target size (112x112)
                student_region = cv2.resize(student_region, tuple(self.config['augmentation']['target_size']))
                
                # Convert BGR to RGB (still uint8)
                student_region = cv2.cvtColor(student_region, cv2.COLOR_BGR2RGB)
                
                # Keep as uint8 (matches training)
                student_region = student_region.astype(np.uint8)
                
                # Add to frame buffer
                self.frame_buffers[sid].append(student_region)
                
                # Predict behavior using CNN if we have enough frames
                cnn_behavior = "sitting"
                cnn_confidence = 0.0
                
                if len(self.frame_buffers[sid]) >= self.seq_len:
                    cnn_behavior, cnn_confidence = self.predict_behavior(list(self.frame_buffers[sid]))
                
                # Detect pose-based behavior
                pose_behavior = "sitting"
                pose_confidence = 0.0
                pose_landmarks = None
                wrist_positions = []
                
                if self.use_pose_estimation:
                    pose_behavior, pose_confidence, pose_landmarks = self.detect_pose_behavior(frame, bbox)
                    if pose_behavior is None:
                        pose_behavior = "sitting"
                        pose_confidence = 0.0
                    
                    # Extract wrist positions for object detection
                    if pose_landmarks:
                        landmarks = pose_landmarks.landmark
                        left_wrist = landmarks[self.mp_pose.PoseLandmark.LEFT_WRIST]
                        right_wrist = landmarks[self.mp_pose.PoseLandmark.RIGHT_WRIST]
                        if left_wrist.visibility > 0.5:
                            wrist_positions.append((left_wrist.x, left_wrist.y))
                        if right_wrist.visibility > 0.5:
                            wrist_positions.append((right_wrist.x, right_wrist.y))
                
                # Detect objects in hand (phone, book, pen)
                detected_objects = {}
                smoothed_objects = {}
                
                if self.use_object_detection and len(wrist_positions) > 0:
                    detected_objects = self.detect_objects_in_hand(frame, bbox, wrist_positions)
                    smoothed_objects = self.get_smoothed_objects(sid, detected_objects)
                
                # Combine CNN, pose, and object predictions
                if self.use_pose_estimation and pose_behavior is not None:
                    final_behavior, final_confidence = self.combine_predictions(
                        cnn_behavior, cnn_confidence, 
                        pose_behavior, pose_confidence,
                        smoothed_objects
                    )
                else:
                    final_behavior = cnn_behavior
                    final_confidence = cnn_confidence
                
                # Apply temporal smoothing
                smoothed_behavior, smoothed_confidence = self.get_smoothed_prediction(
                    sid, final_behavior, final_confidence
                )
                
                # Debug: Print predictions
                if self.debug_mode:
                    print(f"[DEBUG] Student {sid}:")
                    print(f"  CNN: {cnn_behavior} ({cnn_confidence:.2%})")
                    print(f"  Pose: {pose_behavior} ({pose_confidence:.2%})")
                    if smoothed_objects:
                        print(f"  Objects: {list(smoothed_objects.keys())}")
                    print(f"  Final: {smoothed_behavior} ({smoothed_confidence:.2%})")
                
                # Draw detected objects
                if detected_objects and self.use_object_detection:
                    for obj_name, obj_data in detected_objects.items():
                        obj_bbox = obj_data['bbox']
                        obj_x1, obj_y1, obj_x2, obj_y2 = [int(c) for c in obj_bbox]
                        
                        # Draw object bounding box
                        obj_color = (255, 0, 255) if obj_name == 'cell phone' else (0, 255, 255)
                        cv2.rectangle(display_frame, (obj_x1, obj_y1), (obj_x2, obj_y2), obj_color, 2)
                        
                        # Draw object label
                        obj_label = f"{obj_name} ({obj_data['confidence']:.0%})"
                        cv2.putText(display_frame, obj_label, (obj_x1, obj_y1 - 5),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, obj_color, 1)
                
                # Draw pose landmarks if available
                if pose_landmarks and self.use_pose_estimation:
                    # Draw landmarks on the person ROI
                    person_roi = frame[y1:y2, x1:x2].copy()
                    self.mp_drawing.draw_landmarks(
                        person_roi,
                        pose_landmarks,
                        self.mp_pose.POSE_CONNECTIONS,
                        landmark_drawing_spec=self.mp_drawing_styles.get_default_pose_landmarks_style()
                    )
                    # Overlay back onto display frame
                    display_frame[y1:y2, x1:x2] = person_roi
                
                # Draw bounding box and label
                color = self.color_map.get(smoothed_behavior, (0, 255, 0))
                cv2.rectangle(display_frame, (x1, y1), (x2, y2), color, 2)
                
                # Create label with method indicator
                method_indicator = "P" if pose_confidence > cnn_confidence else "C"
                if smoothed_objects:
                    method_indicator = "O"  # Object detection used
                
                # Add object indicator to label
                obj_indicator = ""
                if smoothed_objects:
                    obj_names = list(smoothed_objects.keys())
                    if 'cell phone' in obj_names:
                        obj_indicator = " 📱"
                    elif 'book' in obj_names:
                        obj_indicator = " 📖"
                
                label = f"ID:{sid} {smoothed_behavior} ({smoothed_confidence:.0%}) [{method_indicator}]{obj_indicator}"
                cv2.putText(display_frame, label, (x1, y1 - 10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            
            # Calculate and display FPS
            current_time = time.time()
            fps = 1.0 / (current_time - self.last_time + 1e-6)
            self.fps_history.append(fps)
            avg_fps = np.mean(self.fps_history)
            self.last_time = current_time
            
            # Draw info overlay with better visibility
            h, w = display_frame.shape[:2]
            overlay = display_frame.copy()
            cv2.rectangle(overlay, (10, 10), (350, 120), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.7, display_frame, 0.3, 0, display_frame)
            
            # Display statistics
            cv2.putText(display_frame, f"FPS: {avg_fps:.1f}", 
                        (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.putText(display_frame, f"People Detected: {len(active_students)}", 
                        (20, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.putText(display_frame, f"Frame: {frame_count}", 
                        (20, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            
            # Show pose estimation status
            pose_status = "ON" if self.use_pose_estimation else "OFF"
            pose_color = (0, 255, 0) if self.use_pose_estimation else (0, 0, 255)
            cv2.putText(display_frame, f"Pose: {pose_status}", 
                        (20, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.6, pose_color, 1)
            
            # Show object detection status
            obj_status = "ON" if self.use_object_detection else "OFF"
            obj_color = (0, 255, 0) if self.use_object_detection else (0, 0, 255)
            cv2.putText(display_frame, f"Objects: {obj_status}", 
                        (20, 160), cv2.FONT_HERSHEY_SIMPLEX, 0.6, obj_color, 1)
            
            # Add warning if multiple people detected when expecting one
            if len(active_students) > 1:
                cv2.putText(display_frame, "WARNING: Multiple people detected!", 
                           (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            
            cv2.imshow("Behavior Detection (CNN + Pose + Objects)", display_frame)
            
            # Handle keys
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('d'):
                # Toggle debug mode
                if self.debug_mode:
                    self.disable_debug_mode()
                else:
                    self.enable_debug_mode()
            elif key == ord('p'):
                # Toggle pose estimation
                self.use_pose_estimation = not self.use_pose_estimation
                status = "ENABLED" if self.use_pose_estimation else "DISABLED"
                print(f"[INFO] Pose estimation {status}")
            elif key == ord('o'):
                # Toggle object detection
                self.use_object_detection = not self.use_object_detection
                status = "ENABLED" if self.use_object_detection else "DISABLED"
                print(f"[INFO] Object detection {status}")
            elif key == ord('r'):
                # Reset frame buffers
                self.frame_buffers.clear()
                self.prediction_history.clear()
                self.pose_history.clear()
                self.object_history.clear()
                print("[INFO] Frame buffers reset")
        
        cap.release()
        cv2.destroyAllWindows()
        print("\n[OK] Inference stopped")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Unified Behavior Detection Inference")
    parser.add_argument('--source', type=int, default=0, help='Camera ID')
    parser.add_argument('--config', type=str, default='src/config.yaml', help='Config file')
    parser.add_argument('--model', type=str, default='models/trained_models/best_behavior_model.pth', help='Model path')
    
    args = parser.parse_args()
    
    detector = UnifiedBehaviorDetector(config_path=args.config, model_path=args.model)
    detector.run_webcam(camera_id=args.source)


if __name__ == "__main__":
    main()
