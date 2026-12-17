"""
Live Inference Engine - Unified behavior detection for test samples
Supports webcam and video file input
Generates real-time analytics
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

from models.tdcnn_model import BehaviorR2Plus1D
from ultralytics import YOLO


class LiveInferenceEngine:
    """Unified inference engine for live behavior detection"""
    
    def __init__(self, mode='test_samples', config_path="src/config.yaml", model_path="models/trained_models/best_behavior_model.pth"):
        """
        Initialize live inference engine
        
        Args:
            mode: 'test_samples' for behavior detection
            config_path: Path to config file
            model_path: Path to trained model
        """
        self.mode = mode
        
        # Load config
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # Load model
        self.model = BehaviorR2Plus1D(
            num_classes=len(self.config['dataset']['class_display_names']),
            pretrained=False,
            dropout_rate=self.config['model']['dropout']
        )
        
        checkpoint = torch.load(model_path, map_location=self.device, weights_only=False)
        state_dict = checkpoint.get('model_state_dict', checkpoint)
        self.model.load_state_dict(state_dict)
        self.model.to(self.device).eval()
        
        # Enable GPU optimizations
        if self.device.type == 'cuda':
            torch.cuda.empty_cache()
            # Enable cuDNN auto-tuner for faster convolutions
            torch.backends.cudnn.benchmark = True
            print("GPU acceleration enabled")
        
        # Load YOLO
        self.yolo = YOLO('models/yolov8n.pt')
        
        # Set YOLO to GPU if available
        if self.device.type == 'cuda':
            self.yolo.to(self.device)
        
        # Warmup YOLO with a dummy frame
        try:
            dummy_frame = np.zeros((640, 640, 3), dtype=np.uint8)
            _ = self.yolo(dummy_frame, conf=0.5, verbose=False)
            print("YOLO warmup completed")
        except Exception as e:
            print(f"YOLO warmup warning: {e}")
        
        # Configuration
        self.class_names = self.config['dataset']['class_display_names']
        self.seq_len = self.config['model']['sequence_length']
        self.target_size = tuple(self.config['augmentation']['target_size'])
        
        # Normalization
        self.mean = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 1, 1, 3)
        self.std = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 1, 1, 3)
        
        # Frame buffers
        self.frame_buffer = []  # Global buffer for test samples mode
        
        # Predictions cache
        self.person_predictions = {}
        self.behavior_history = {}
        self.smoothing_window = 2
        
        # Confidence thresholds
        self.class_confidence_thresholds = {
            'using_phone': 0.8,
            'arguing': 0.6,
            'eating': 0.6,
            'hand_raising': 0.4,
            'reading': 0.3,
            'writing': 0.4,
            'sitting': 0.5
        }
        
        # Person tracking
        self.person_id_counter = 0
        self.person_centroids = {}
        self.centroid_distance_threshold = 50
        
        # YOLO cache
        self.yolo_cache = None
        self.yolo_frame_counter = 0
        self.yolo_interval = 1  # Run YOLO on every frame initially, then cache every 3 frames
        
        # Color map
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

    def preprocess_frame(self, frame):
        """Preprocess frame for model input"""
        h, w = frame.shape[:2]
        min_dim = min(h, w)
        start_x = (w - min_dim) // 2
        start_y = (h - min_dim) // 2
        frame_cropped = frame[start_y:start_y + min_dim, start_x:start_x + min_dim]
        
        frame_resized = cv2.resize(frame_cropped, self.target_size, interpolation=cv2.INTER_LINEAR)
        frame_rgb = cv2.cvtColor(frame_resized, cv2.COLOR_BGR2RGB)
        
        return frame_rgb

    def preprocess_person_region(self, frame, x1, y1, x2, y2):
        """Preprocess person region for individual detection"""
        h, w = frame.shape[:2]
        
        box_h = y2 - y1
        box_w = x2 - x1
        pad_h = int(box_h * 0.2)
        pad_w = int(box_w * 0.2)
        
        x1_padded = max(0, x1 - pad_w)
        y1_padded = max(0, y1 - pad_h)
        x2_padded = min(w, x2 + pad_w)
        y2_padded = min(h, y2 + pad_h)
        
        person_region = frame[y1_padded:y2_padded, x1_padded:x2_padded]
        
        if person_region.size == 0:
            return None
        
        region_h, region_w = person_region.shape[:2]
        min_dim = min(region_h, region_w)
        start_x = (region_w - min_dim) // 2
        start_y = (region_h - min_dim) // 2
        person_cropped = person_region[start_y:start_y + min_dim, start_x:start_x + min_dim]
        
        person_resized = cv2.resize(person_cropped, self.target_size, interpolation=cv2.INTER_LINEAR)
        person_rgb = cv2.cvtColor(person_resized, cv2.COLOR_BGR2RGB)
        
        return person_rgb

    def smooth_behavior_prediction(self, person_id, behavior, confidence):
        """Apply temporal smoothing"""
        if person_id not in self.behavior_history:
            self.behavior_history[person_id] = deque(maxlen=self.smoothing_window)
        
        self.behavior_history[person_id].append((behavior, confidence))
        
        if len(self.behavior_history[person_id]) < 2:
            return behavior, confidence
        
        behavior_scores = {}
        for hist_behavior, hist_confidence in self.behavior_history[person_id]:
            if hist_behavior not in behavior_scores:
                behavior_scores[hist_behavior] = 0
            behavior_scores[hist_behavior] += hist_confidence
        
        smoothed_behavior = max(behavior_scores, key=behavior_scores.get)
        smoothed_confidence = behavior_scores[smoothed_behavior] / len(self.behavior_history[person_id])
        
        return smoothed_behavior, smoothed_confidence

    def assign_person_id(self, x1, y1, x2, y2):
        """Assign stable person ID"""
        cx = (x1 + x2) // 2
        cy = (y1 + y2) // 2
        
        best_id = None
        best_distance = float('inf')
        
        for person_id, (prev_cx, prev_cy) in self.person_centroids.items():
            distance = np.sqrt((cx - prev_cx)**2 + (cy - prev_cy)**2)
            if distance < best_distance and distance < self.centroid_distance_threshold:
                best_distance = distance
                best_id = person_id
        
        if best_id is None:
            best_id = self.person_id_counter
            self.person_id_counter += 1
        
        self.person_centroids[best_id] = (cx, cy)
        return best_id

    def normalize_clip(self, frames):
        """Normalize frame clip"""
        if len(frames) < self.seq_len:
            return None
        
        current_frame_idx = len(frames) - 1
        
        if len(frames) == self.seq_len:
            clip = frames
        else:
            indices = np.linspace(0, current_frame_idx, self.seq_len, dtype=int)
            clip = [frames[i] for i in indices]
        
        clip = np.array(clip, dtype=np.uint8)
        clip = clip.astype(np.float32) / 255.0
        clip = (clip - self.mean) / self.std
        clip = torch.from_numpy(clip).permute(3, 0, 1, 2).unsqueeze(0)
        
        return clip

    def predict_behavior(self, frames, confidence_threshold=0.5):
        """Predict behavior from frames"""
        if len(frames) < self.seq_len:
            return "sitting", 0.0
        
        if len(frames) < 20:
            return "sitting", 0.0
        
        clip = self.normalize_clip(frames)
        if clip is None:
            return "sitting", 0.0
        
        with torch.no_grad():
            clip = clip.to(self.device)
            output = self.model(clip)
            probs = torch.softmax(output, dim=1)
            confidence, pred_idx = torch.max(probs, dim=1)
            behavior = self.class_names[pred_idx.item()]
            confidence = confidence.item()
            all_probs = probs[0].cpu().numpy()
        
        class_threshold = self.class_confidence_thresholds.get(behavior, confidence_threshold)
        
        if confidence < class_threshold:
            behavior = "sitting"
        else:
            if behavior == 'using_phone' and confidence < 0.75:
                eating_idx = 1
                eating_confidence = all_probs[eating_idx]
                
                if eating_confidence > confidence * 0.85:
                    behavior = 'eating'
                    confidence = eating_confidence
        
        return behavior, confidence

    def process_frame(self, frame):
        """Process frame and detect behaviors"""
        self.frame_count += 1
        
        # Update YOLO cache - run detection every 3 frames for better performance
        if self.yolo_frame_counter % self.yolo_interval == 0:
            try:
                results = self.yolo(frame, conf=0.5, verbose=False, device=self.device)
                self.yolo_cache = results
            except Exception as e:
                print(f"Error running YOLO: {e}")
                self.yolo_cache = None
        
        self.yolo_frame_counter += 1
        
        visible_person_ids = set()
        
        # Test samples mode - use global frame buffer for detection
        processed_frame = self.preprocess_frame(frame)
        self.frame_buffer.append(processed_frame)
        
        if len(self.frame_buffer) >= self.seq_len:
            behavior, confidence = self.predict_behavior(self.frame_buffer, confidence_threshold=0.5)
        else:
            behavior = "sitting"
            confidence = 0.0
        
        # Process detected people
        if self.yolo_cache is not None and self.yolo_cache[0].boxes is not None:
            for box in self.yolo_cache[0].boxes:
                if int(box.cls) == 0:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                    person_id = self.assign_person_id(x1, y1, x2, y2)
                    visible_person_ids.add(person_id)
                    
                    smoothed_behavior, smoothed_confidence = self.smooth_behavior_prediction(
                        person_id, behavior, confidence
                    )
                    
                    self.person_predictions[person_id] = (smoothed_behavior, smoothed_confidence, (x1, y1, x2, y2))
                    
                    # Track analytics
                    self.behavior_counts[smoothed_behavior] += 1
                    self.behavior_confidences[smoothed_behavior].append(smoothed_confidence)
                    self.total_people_detected += 1
        
        # Cleanup
        for person_id in list(self.person_predictions.keys()):
            if person_id not in visible_person_ids:
                del self.person_predictions[person_id]
                if person_id in self.person_frame_buffers:
                    del self.person_frame_buffers[person_id]
                if person_id in self.behavior_history:
                    del self.behavior_history[person_id]
        
        return self.person_predictions

    def draw_predictions(self, frame, person_predictions):
        """Draw predictions on frame"""
        display_frame = frame.copy()
        
        if person_predictions:
            for person_id, (behavior, confidence, (x1, y1, x2, y2)) in person_predictions.items():
                color = self.color_map.get(behavior, (0, 255, 0))
                
                cv2.rectangle(display_frame, (x1, y1), (x2, y2), color, 2)
                
                label = f"{behavior.upper()}"
                conf_label = f"{confidence:.0%}"
                
                font = cv2.FONT_HERSHEY_SIMPLEX
                font_scale = 0.6
                thickness = 1
                
                label_size = cv2.getTextSize(label, font, font_scale, thickness)[0]
                conf_size = cv2.getTextSize(conf_label, font, font_scale, thickness)[0]
                
                label_y = max(y1 - 30, 20)
                label_x = max(x1, 10)
                
                cv2.rectangle(display_frame, 
                            (label_x - 5, label_y - label_size[1] - 5),
                            (label_x + label_size[0] + 5, label_y + 5),
                            color, -1)
                cv2.putText(display_frame, label, (label_x, label_y),
                           font, font_scale, (0, 0, 0), thickness)
                
                conf_y = label_y + 20
                cv2.rectangle(display_frame,
                            (label_x - 5, conf_y - conf_size[1] - 5),
                            (label_x + conf_size[0] + 5, conf_y + 5),
                            color, -1)
                cv2.putText(display_frame, conf_label, (label_x, conf_y),
                           font, font_scale, (0, 0, 0), thickness)
                
                id_label = f"ID: {person_id}"
                id_size = cv2.getTextSize(id_label, font, font_scale, thickness)[0]
                id_y = y2 + 20
                cv2.rectangle(display_frame,
                            (x1 - 5, id_y - id_size[1] - 5),
                            (x1 + id_size[0] + 5, id_y + 5),
                            color, -1)
                cv2.putText(display_frame, id_label, (x1, id_y),
                           font, font_scale, (0, 0, 0), thickness)
        else:
            cv2.putText(display_frame, "No people detected", (20, 40),
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        return display_frame

    def get_frame_as_base64(self, frame):
        """Convert frame to base64 for transmission"""
        _, buffer = cv2.imencode('.jpg', frame)
        return base64.b64encode(buffer).decode('utf-8')

    def get_analytics(self):
        """Get current analytics"""
        total_detections = sum(self.behavior_counts.values())
        
        analytics = {}
        for behavior in self.class_names:
            count = self.behavior_counts.get(behavior, 0)
            confidences = self.behavior_confidences.get(behavior, [])
            avg_confidence = np.mean(confidences) if confidences else 0.0
            
            analytics[behavior] = {
                'count': count,
                'avg_confidence': avg_confidence
            }
        
        elapsed_time = (datetime.now() - self.start_time).total_seconds()
        fps = self.frame_count / elapsed_time if elapsed_time > 0 else 0
        
        return {
            'analytics': analytics,
            'total_people': len(self.person_predictions),
            'frame_count': self.frame_count,
            'fps': fps,
            'avg_confidence': np.mean([c for confs in self.behavior_confidences.values() for c in confs]) if self.behavior_confidences else 0.0
        }
