"""
Pose and Object-Based Behavior Detection
Detects behaviors based on pose keypoints and objects being held/used
"""

import torch
import cv2
import numpy as np
from ultralytics import YOLO
from collections import defaultdict, deque
from datetime import datetime

class PoseObjectBehaviorDetector:
    """
    Detects behaviors using pose estimation and object detection
    Logic-based approach instead of CNN model
    """
    
    def __init__(self, config_path="src/config.yaml"):
        """Initialize pose and object detector"""
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # Load YOLO for person detection
        self.yolo_person = YOLO('models/yolov8n.pt')
        if self.device.type == 'cuda':
            self.yolo_person.to(self.device)
        
        # Load YOLO for pose estimation
        self.yolo_pose = YOLO('models/yolov8n-pose.pt')
        if self.device.type == 'cuda':
            self.yolo_pose.to(self.device)
        
        # Load YOLO for object detection
        self.yolo_objects = YOLO('models/yolov8n.pt')
        if self.device.type == 'cuda':
            self.yolo_objects.to(self.device)
        
        # Pose keypoint indices (COCO format)
        self.KEYPOINTS = {
            'nose': 0, 'left_eye': 1, 'right_eye': 2,
            'left_ear': 3, 'right_ear': 4,
            'left_shoulder': 5, 'right_shoulder': 6,
            'left_elbow': 7, 'right_elbow': 8,
            'left_wrist': 9, 'right_wrist': 10,
            'left_hip': 11, 'right_hip': 12,
            'left_knee': 13, 'right_knee': 14,
            'left_ankle': 15, 'right_ankle': 16
        }
        
        # Object classes to detect
        self.OBJECT_CLASSES = {
            'phone': ['cell phone', 'mobile phone', 'phone'],
            'book': ['book', 'textbook', 'notebook'],
            'pen': ['pen', 'pencil', 'marker'],
            'food': ['food', 'apple', 'banana', 'sandwich', 'pizza', 'cup', 'bottle']
        }
        
        # Behavior tracking
        self.person_behaviors = {}  # person_id -> behavior history
        self.person_objects = {}    # person_id -> detected objects
        self.smoothing_window = 3
        
        # Person tracking (IoU-based with re-identification support)
        self.tracked_persons = {}   # person_id -> {'bbox': (x1,y1,x2,y2), 'last_seen': frame_count, 'center': (cx, cy)}
        self.next_person_id = 0
        self.max_frames_missing = 150  # Keep person data for 150 frames (~5 seconds at 30fps)
        self.iou_threshold = 0.35  # Minimum IoU to consider same person (increased for stricter matching)
        self.center_distance_threshold = 120  # Max pixel distance between centers for re-identification
        
        # Analytics
        self.frame_count = 0
        self.behavior_counts = defaultdict(int)
        self.behavior_confidences = defaultdict(list)
        self.total_people_detected = 0
        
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
        
        print("[PoseObjectDetector] Initialized successfully")
    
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
        
        if union == 0:
            return 0.0
        
        return intersection / union
    
    def calculate_center(self, bbox):
        """Calculate center point of bounding box"""
        x1, y1, x2, y2 = bbox
        cx = (x1 + x2) / 2
        cy = (y1 + y2) / 2
        return (cx, cy)
    
    def calculate_distance(self, point1, point2):
        """Calculate Euclidean distance between two points"""
        return np.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)
    
    def match_person_to_tracked(self, bbox):
        """
        Match detected person to existing tracked person using IoU and center distance
        Uses hybrid approach: IoU for active tracking, center distance for re-identification
        Also considers spatial position (left/right) to prevent swapping
        """
        best_match_id = None
        best_score = 0.0
        current_center = self.calculate_center(bbox)
        current_position = 'left' if current_center[0] < 320 else 'right'
        
        for person_id, tracked_data in self.tracked_persons.items():
            tracked_bbox = tracked_data['bbox']
            tracked_center = tracked_data['center']
            tracked_position = tracked_data.get('spatial_position', 'unknown')
            frames_missing = self.frame_count - tracked_data['last_seen']
            
            # Calculate IoU
            iou = self.calculate_iou(bbox, tracked_bbox)
            
            # Calculate center distance
            center_dist = self.calculate_distance(current_center, tracked_center)
            
            # Spatial position penalty: Penalize if person switched sides
            position_penalty = 0.0
            if tracked_position != 'unknown' and current_position != tracked_position:
                position_penalty = 0.3  # Reduce score if person switched sides
            
            # Scoring strategy:
            # - If person was seen recently (< 10 frames): Prioritize IoU
            # - If person was missing longer: Use center distance for re-identification
            
            if frames_missing <= 10:
                # Active tracking: Use IoU primarily
                if iou >= self.iou_threshold:
                    score = iou - position_penalty
                    if score > best_score:
                        best_score = score
                        best_match_id = person_id
            else:
                # Re-identification: Use center distance
                # Person might have moved slightly, so IoU might be low
                if center_dist < self.center_distance_threshold:
                    # Score based on proximity (closer = higher score)
                    score = 1.0 - (center_dist / self.center_distance_threshold)
                    # Also consider IoU if available
                    if iou > 0:
                        score = (score + iou) / 2
                    
                    # Apply position penalty
                    score = score - position_penalty
                    
                    if score > best_score:
                        best_score = score
                        best_match_id = person_id
        
        return best_match_id, best_score
    
    def update_tracked_persons(self):
        """Remove persons that haven't been seen for too long"""
        persons_to_remove = []
        
        for person_id, tracked_data in self.tracked_persons.items():
            if self.frame_count - tracked_data['last_seen'] > self.max_frames_missing:
                persons_to_remove.append(person_id)
        
        for person_id in persons_to_remove:
            del self.tracked_persons[person_id]
            # Also clean up behavior history
            if person_id in self.person_behaviors:
                del self.person_behaviors[person_id]
            if person_id in self.person_objects:
                del self.person_objects[person_id]
    
    def get_or_create_person_id(self, bbox):
        """Get existing person ID or create new one based on bbox matching and re-identification"""
        matched_id, score = self.match_person_to_tracked(bbox)
        center = self.calculate_center(bbox)
        
        if matched_id is not None:
            # Update tracked person with new position
            self.tracked_persons[matched_id]['bbox'] = bbox
            self.tracked_persons[matched_id]['center'] = center
            self.tracked_persons[matched_id]['spatial_position'] = 'left' if center[0] < 320 else 'right'
            self.tracked_persons[matched_id]['last_seen'] = self.frame_count
            
            # Log re-identification if person was missing
            frames_missing = self.frame_count - self.tracked_persons[matched_id].get('last_logged', 0)
            if frames_missing > 30 and self.frame_count % 30 == 0:
                print(f"[Tracking] Person {matched_id} re-identified after {frames_missing} frames at {bbox}")
                self.tracked_persons[matched_id]['last_logged'] = self.frame_count
            
            # Debug: Log matching score
            if self.frame_count % 60 == 0:
                print(f"[Tracking] Person {matched_id} matched with score {score:.3f} at {bbox}")
            
            return matched_id
        else:
            # Create new person
            new_id = self.next_person_id
            self.next_person_id += 1
            self.tracked_persons[new_id] = {
                'bbox': bbox,
                'center': center,
                'last_seen': self.frame_count,
                'last_logged': self.frame_count,
                'spatial_position': 'left' if center[0] < 320 else 'right'  # Assume 640px width
            }
            print(f"[Tracking] New person detected: ID {new_id} at {bbox} (center: {center})")
            return new_id
    
    def detect_pose(self, frame):
        """Detect pose keypoints in frame"""
        try:
            results = self.yolo_pose(frame, conf=0.5, verbose=False, device=self.device)
            return results
        except Exception as e:
            print(f"[PoseObjectDetector] Pose detection error: {e}")
            return None
    
    def detect_objects(self, frame):
        """Detect objects in frame"""
        try:
            results = self.yolo_objects(frame, conf=0.5, verbose=False, device=self.device)
            return results
        except Exception as e:
            print(f"[PoseObjectDetector] Object detection error: {e}")
            return None
    
    def get_keypoint(self, keypoints, keypoint_name):
        """Get keypoint coordinates and confidence"""
        if keypoint_name not in self.KEYPOINTS:
            return None, 0
        
        idx = self.KEYPOINTS[keypoint_name]
        if keypoints is None or len(keypoints) <= idx:
            return None, 0
        
        kp = keypoints[idx]
        
        # Handle both (x, y, conf) and (x, y) formats
        if len(kp) == 3:
            x, y, conf = kp
        elif len(kp) == 2:
            x, y = kp
            conf = 0.5  # Default confidence if not provided
        else:
            return None, 0
        
        if conf < 0.3:  # Low confidence threshold
            return None, conf
        
        return (float(x), float(y)), conf
    
    def is_hand_raised(self, keypoints):
        """Check if hand is raised above shoulder"""
        left_wrist, left_conf = self.get_keypoint(keypoints, 'left_wrist')
        right_wrist, right_conf = self.get_keypoint(keypoints, 'right_wrist')
        left_shoulder, _ = self.get_keypoint(keypoints, 'left_shoulder')
        right_shoulder, _ = self.get_keypoint(keypoints, 'right_shoulder')
        
        if left_wrist and left_shoulder:
            if left_wrist[1] < left_shoulder[1] - 30:  # Wrist above shoulder
                return True, 0.9
        
        if right_wrist and right_shoulder:
            if right_wrist[1] < right_shoulder[1] - 30:  # Wrist above shoulder
                return True, 0.9
        
        return False, 0.0
    
    def is_sitting(self, keypoints):
        """
        Check if person is sitting
        In classroom: students sit at desks, legs are blocked
        Detection based on upper body posture only
        """
        # Get upper body keypoints
        left_shoulder, left_shoulder_conf = self.get_keypoint(keypoints, 'left_shoulder')
        right_shoulder, right_shoulder_conf = self.get_keypoint(keypoints, 'right_shoulder')
        left_elbow, left_elbow_conf = self.get_keypoint(keypoints, 'left_elbow')
        right_elbow, right_elbow_conf = self.get_keypoint(keypoints, 'right_elbow')
        left_hip, left_hip_conf = self.get_keypoint(keypoints, 'left_hip')
        right_hip, right_hip_conf = self.get_keypoint(keypoints, 'right_hip')
        
        # In classroom setting, we can't rely on legs (blocked by desk)
        # Instead, check if shoulders and hips are visible and relatively aligned
        # Sitting posture: shoulders and hips form a vertical line
        
        if left_shoulder and right_shoulder and (left_hip or right_hip):
            # Check if shoulders are roughly at same height (sitting posture)
            shoulder_y_diff = abs(left_shoulder[1] - right_shoulder[1])
            
            # If shoulders are roughly level (within 50 pixels), person is likely sitting
            if shoulder_y_diff < 50:
                return True, 0.85
        
        # Alternative: if we can see elbows and they're below shoulders, likely sitting
        if left_shoulder and left_elbow:
            if left_elbow[1] > left_shoulder[1]:  # Elbow below shoulder
                return True, 0.75
        
        if right_shoulder and right_elbow:
            if right_elbow[1] > right_shoulder[1]:  # Elbow below shoulder
                return True, 0.75
        
        return False, 0.0
    
    def is_hand_near_face(self, keypoints):
        """Check if hand is near face (phone or eating)"""
        left_wrist, left_conf = self.get_keypoint(keypoints, 'left_wrist')
        right_wrist, right_conf = self.get_keypoint(keypoints, 'right_wrist')
        nose, _ = self.get_keypoint(keypoints, 'nose')
        
        if not nose:
            return False, 0.0
        
        hand_near_face = False
        max_conf = 0
        
        if left_wrist:
            dist = np.sqrt((left_wrist[0] - nose[0])**2 + (left_wrist[1] - nose[1])**2)
            if dist < 100:  # Within 100 pixels of face
                hand_near_face = True
                max_conf = max(max_conf, left_conf)
        
        if right_wrist:
            dist = np.sqrt((right_wrist[0] - nose[0])**2 + (right_wrist[1] - nose[1])**2)
            if dist < 100:  # Within 100 pixels of face
                hand_near_face = True
                max_conf = max(max_conf, right_conf)
        
        return hand_near_face, max_conf if hand_near_face else 0.0
    
    def is_hand_near_body(self, keypoints):
        """Check if hand is near body (writing or reading)"""
        left_wrist, left_conf = self.get_keypoint(keypoints, 'left_wrist')
        right_wrist, right_conf = self.get_keypoint(keypoints, 'right_wrist')
        left_hip, _ = self.get_keypoint(keypoints, 'left_hip')
        right_hip, _ = self.get_keypoint(keypoints, 'right_hip')
        
        if not (left_hip or right_hip):
            return False, 0.0
        
        hand_near_body = False
        max_conf = 0
        
        hip_x = (left_hip[0] + right_hip[0]) / 2 if (left_hip and right_hip) else (left_hip[0] if left_hip else right_hip[0])
        hip_y = (left_hip[1] + right_hip[1]) / 2 if (left_hip and right_hip) else (left_hip[1] if left_hip else right_hip[1])
        
        if left_wrist:
            dist = np.sqrt((left_wrist[0] - hip_x)**2 + (left_wrist[1] - hip_y)**2)
            if dist < 150:  # Within 150 pixels of body
                hand_near_body = True
                max_conf = max(max_conf, left_conf)
        
        if right_wrist:
            dist = np.sqrt((right_wrist[0] - hip_x)**2 + (right_wrist[1] - hip_y)**2)
            if dist < 150:  # Within 150 pixels of body
                hand_near_body = True
                max_conf = max(max_conf, right_conf)
        
        return hand_near_body, max_conf if hand_near_body else 0.0
    
    def detect_held_objects(self, frame, bbox, keypoints=None):
        """
        Detect objects using HYBRID approach: YOLO + Feature-based detection
        Combines deep learning with classical CV for better small object detection
        """
        x1, y1, x2, y2 = bbox
        
        # Expand bbox significantly to capture objects near hands
        padding = 40
        x1_exp = max(0, x1 - padding)
        y1_exp = max(0, y1 - padding)
        x2_exp = min(frame.shape[1], x2 + padding)
        y2_exp = min(frame.shape[0], y2 + padding)
        
        person_region = frame[y1_exp:y2_exp, x1_exp:x2_exp]
        
        if person_region.size == 0:
            return []
        
        try:
            detected_objects = []
            
            # ===== YOLO-BASED DETECTION (Multiple Passes) =====
            
            # PASS 1: Full person region with LOW confidence for better book/pen detection
            results_full = self.yolo_objects(person_region, conf=0.15, verbose=False, device=self.device)
            
            if results_full and results_full[0].boxes:
                for box in results_full[0].boxes:
                    class_id = int(box.cls)
                    class_name = results_full[0].names.get(class_id, "unknown")
                    confidence = float(box.conf)
                    
                    if self.is_classroom_object(class_name):
                        obj_bbox = box.xyxy[0].cpu().numpy()
                        obj_center_x = (obj_bbox[0] + obj_bbox[2]) / 2
                        obj_center_y = (obj_bbox[1] + obj_bbox[3]) / 2
                        detected_objects.append((class_name, confidence, obj_center_x, obj_center_y, 'yolo'))
            
            # PASS 2: Enhanced contrast for better small object detection
            person_region_enhanced = cv2.convertScaleAbs(person_region, alpha=1.4, beta=25)
            results_enhanced = self.yolo_objects(person_region_enhanced, conf=0.15, verbose=False, device=self.device)
            
            if results_enhanced and results_enhanced[0].boxes:
                for box in results_enhanced[0].boxes:
                    class_id = int(box.cls)
                    class_name = results_enhanced[0].names.get(class_id, "unknown")
                    confidence = float(box.conf)
                    
                    if self.is_classroom_object(class_name):
                        obj_bbox = box.xyxy[0].cpu().numpy()
                        obj_center_x = (obj_bbox[0] + obj_bbox[2]) / 2
                        obj_center_y = (obj_bbox[1] + obj_bbox[3]) / 2
                        confidence = min(1.0, confidence * 1.2)  # Boost for enhanced detection
                        detected_objects.append((class_name, confidence, obj_center_x, obj_center_y, 'yolo_enhanced'))
            
            # PASS 3: Hand regions with EXTREMELY low confidence
            if keypoints is not None:
                left_wrist, _ = self.get_keypoint(keypoints, 'left_wrist')
                right_wrist, _ = self.get_keypoint(keypoints, 'right_wrist')
                
                hand_regions = []
                if left_wrist:
                    lw_x, lw_y = int(left_wrist[0]), int(left_wrist[1])
                    hand_regions.append(('left', lw_x, lw_y))
                
                if right_wrist:
                    rw_x, rw_y = int(right_wrist[0]), int(right_wrist[1])
                    hand_regions.append(('right', rw_x, rw_y))
                
                for hand_name, hx, hy in hand_regions:
                    # Create 220x220 region around hand
                    hand_x1 = max(0, hx - 110)
                    hand_y1 = max(0, hy - 110)
                    hand_x2 = min(frame.shape[1], hx + 110)
                    hand_y2 = min(frame.shape[0], hy + 110)
                    
                    hand_crop = frame[hand_y1:hand_y2, hand_x1:hand_x2]
                    
                    if hand_crop.size > 0:
                        # YOLO detection on hand region with LOW confidence for books/pens
                        results_hand = self.yolo_objects(hand_crop, conf=0.08, verbose=False, device=self.device)
                        
                        if results_hand and results_hand[0].boxes:
                            for box in results_hand[0].boxes:
                                class_id = int(box.cls)
                                class_name = results_hand[0].names.get(class_id, "unknown")
                                confidence = float(box.conf)
                                
                                if self.is_classroom_object(class_name):
                                    confidence = min(1.0, confidence * 2.0)  # Boost for hand region
                                    
                                    obj_bbox = box.xyxy[0].cpu().numpy()
                                    obj_center_x = (obj_bbox[0] + obj_bbox[2]) / 2 + (hand_x1 - x1_exp)
                                    obj_center_y = (obj_bbox[1] + obj_bbox[3]) / 2 + (hand_y1 - y1_exp)
                                    
                                    detected_objects.append((class_name, confidence, obj_center_x, obj_center_y, 'yolo_hand'))
                        
                        # Enhanced contrast on hand region with VERY LOW confidence
                        hand_crop_enhanced = cv2.convertScaleAbs(hand_crop, alpha=1.6, beta=35)
                        results_hand_enh = self.yolo_objects(hand_crop_enhanced, conf=0.08, verbose=False, device=self.device)
                        
                        if results_hand_enh and results_hand_enh[0].boxes:
                            for box in results_hand_enh[0].boxes:
                                class_id = int(box.cls)
                                class_name = results_hand_enh[0].names.get(class_id, "unknown")
                                confidence = float(box.conf)
                                
                                if self.is_classroom_object(class_name):
                                    confidence = min(1.0, confidence * 2.2)  # Higher boost for enhanced hand region
                                    
                                    obj_bbox = box.xyxy[0].cpu().numpy()
                                    obj_center_x = (obj_bbox[0] + obj_bbox[2]) / 2 + (hand_x1 - x1_exp)
                                    obj_center_y = (obj_bbox[1] + obj_bbox[3]) / 2 + (hand_y1 - y1_exp)
                                    
                                    detected_objects.append((class_name, confidence, obj_center_x, obj_center_y, 'yolo_hand_enh'))
                        
                        # ===== FEATURE-BASED DETECTION DISABLED =====
                        # Feature-based detection was causing too many false positives
                        # Relying only on YOLO for more accurate detection
            
            # ===== FEATURE-BASED DETECTION ON FULL PERSON REGION DISABLED =====
            
            # Remove duplicates and merge similar detections
            unique_objects = []
            seen_categories = {}
            
            for obj_name, obj_conf, obj_x, obj_y, detection_type in detected_objects:
                category = self.classify_object(obj_name)
                
                if category:
                    if category not in seen_categories:
                        seen_categories[category] = []
                    
                    seen_categories[category].append({
                        'name': obj_name,
                        'conf': obj_conf,
                        'x': obj_x,
                        'y': obj_y,
                        'type': detection_type
                    })
            
            # For each category, keep the highest confidence detection
            # APPLY MINIMUM CONFIDENCE THRESHOLD
            for category, detections in seen_categories.items():
                # Sort by confidence
                detections.sort(key=lambda x: x['conf'], reverse=True)
                best = detections[0]
                
                # MINIMUM CONFIDENCE THRESHOLDS (lowered for better book/pen detection)
                min_confidence = {
                    'phone': 0.30,  # Phones need 30% confidence
                    'pen': 0.18,    # Pens need 18% confidence (lowered - pens are hard to detect)
                    'book': 0.20,   # Books need 20% confidence (lowered)
                    'food': 0.35    # Food needs 35% confidence (kept high to avoid false positives)
                }
                
                # Skip if below minimum confidence
                if best['conf'] < min_confidence.get(category, 0.30):
                    continue
                
                # If multiple detections agree, boost confidence
                if len(detections) > 1:
                    best['conf'] = min(1.0, best['conf'] * 1.25)
                
                unique_objects.append((best['name'], best['conf']))
            
            # Check if objects are near hands (MORE LENIENT for books/pens)
            if keypoints is not None and unique_objects:
                left_wrist, _ = self.get_keypoint(keypoints, 'left_wrist')
                right_wrist, _ = self.get_keypoint(keypoints, 'right_wrist')
                
                validated_objects = []
                for obj_name, obj_conf in unique_objects:
                    # Find this object's position
                    for det_name, det_conf, det_x, det_y, det_type in detected_objects:
                        if self.classify_object(det_name) == self.classify_object(obj_name):
                            # Convert to frame coordinates
                            frame_x = det_x + x1_exp
                            frame_y = det_y + y1_exp
                            
                            # Check distance to hands - MORE LENIENT for books/pens
                            near_hand = False
                            min_distance = float('inf')
                            
                            # Different distance thresholds for different objects
                            category = self.classify_object(obj_name)
                            if category in ['book', 'pen']:
                                max_distance = 220  # Books/pens can be further (on desk/lap)
                            else:
                                max_distance = 150  # Phones/food should be closer
                            
                            if left_wrist:
                                dist = np.sqrt((frame_x - left_wrist[0])**2 + (frame_y - left_wrist[1])**2)
                                min_distance = min(min_distance, dist)
                                if dist < max_distance:
                                    near_hand = True
                            
                            if right_wrist:
                                dist = np.sqrt((frame_x - right_wrist[0])**2 + (frame_y - right_wrist[1])**2)
                                min_distance = min(min_distance, dist)
                                if dist < max_distance:
                                    near_hand = True
                            
                            # Accept objects that are near hands OR in person region for books/pens
                            if near_hand or category in ['book', 'pen']:
                                # Boost confidence if very close to hand
                                if min_distance < 100:
                                    obj_conf = min(1.0, obj_conf * 1.3)
                                elif min_distance < max_distance:
                                    obj_conf = min(1.0, obj_conf * 1.1)
                                validated_objects.append((obj_name, obj_conf))
                            
                            break
                
                unique_objects = validated_objects
            else:
                # If no keypoints, keep objects anyway (can't validate position)
                # This helps when pose detection fails but object detection works
                pass
            
            # Sort by confidence (highest first)
            unique_objects.sort(key=lambda x: x[1], reverse=True)
            
            return unique_objects
        except Exception as e:
            print(f"[PoseObjectDetector] Object detection error: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def detect_phone_by_features(self, region):
        """Detect phone using color and shape features (rectangular dark object)"""
        try:
            if region is None or region.size == 0:
                return False, 0.0
            
            # Convert to HSV for better color detection
            hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
            
            # Phone screens are often dark/black or bright (screen on)
            # Dark phone detection
            lower_dark = np.array([0, 0, 0])
            upper_dark = np.array([180, 255, 80])
            dark_mask = cv2.inRange(hsv, lower_dark, upper_dark)
            
            # Find contours
            contours, _ = cv2.findContours(dark_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours:
                area = cv2.contourArea(contour)
                # Phone-sized object (adjust based on distance)
                if 500 < area < 15000:
                    # Check if rectangular
                    x, y, w, h = cv2.boundingRect(contour)
                    aspect_ratio = float(w) / h if h > 0 else 0
                    # Phones are typically 0.4-0.7 aspect ratio (portrait) or 1.4-2.5 (landscape)
                    if (0.35 < aspect_ratio < 0.75) or (1.3 < aspect_ratio < 2.8):
                        return True, 0.7
            
            return False, 0.0
        except Exception as e:
            print(f"[ERROR] detect_phone_by_features: {e}")
            return False, 0.0
    
    def detect_book_by_features(self, region):
        """Detect book/paper using edge detection and color"""
        try:
            if region is None or region.size == 0:
                return False, 0.0
            
            # Books often have rectangular edges and paper-like colors
            gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
            
            # Edge detection
            edges = cv2.Canny(gray, 50, 150)
            
            # Find contours
            contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours:
                area = cv2.contourArea(contour)
                # Book-sized object
                if 2000 < area < 50000:
                    # Check if rectangular
                    x, y, w, h = cv2.boundingRect(contour)
                    aspect_ratio = float(w) / h if h > 0 else 0
                    # Books are typically rectangular (0.6-1.5 aspect ratio)
                    if 0.5 < aspect_ratio < 1.8:
                        # Check for paper-like colors (white, cream, light colors)
                        roi = region[y:y+h, x:x+w]
                        if roi.size > 0:
                            avg_brightness = np.mean(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY))
                            # Paper is usually bright
                            if avg_brightness > 100:
                                return True, 0.65
            
            return False, 0.0
        except Exception as e:
            print(f"[ERROR] detect_book_by_features: {e}")
            return False, 0.0
    
    def detect_pen_by_features(self, region):
        """Detect pen using shape detection (thin elongated object)"""
        try:
            if region is None or region.size == 0:
                return False, 0.0
            
            gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
            
            # Edge detection
            edges = cv2.Canny(gray, 30, 100)
            
            # Find lines using Hough transform
            lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=30, minLineLength=30, maxLineGap=10)
            
            if lines is not None:
                for line in lines:
                    x1, y1, x2, y2 = line[0]
                    length = np.sqrt((x2-x1)**2 + (y2-y1)**2)
                    # Pen-like length (3-15cm in pixels, depends on distance)
                    if 40 < length < 200:
                        return True, 0.6
            
            return False, 0.0
        except Exception as e:
            print(f"[ERROR] detect_pen_by_features: {e}")
            return False, 0.0
    
    def detect_food_by_features(self, region):
        """Detect food using color detection (various food colors)"""
        try:
            if region is None or region.size == 0:
                return False, 0.0
            
            hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
            
            # Food colors: red (apple), yellow (banana), brown (sandwich), etc.
            food_detected = False
            
            # Red/orange foods
            lower_red1 = np.array([0, 50, 50])
            upper_red1 = np.array([10, 255, 255])
            lower_red2 = np.array([170, 50, 50])
            upper_red2 = np.array([180, 255, 255])
            red_mask = cv2.inRange(hsv, lower_red1, upper_red1) | cv2.inRange(hsv, lower_red2, upper_red2)
            
            # Yellow foods
            lower_yellow = np.array([20, 50, 50])
            upper_yellow = np.array([35, 255, 255])
            yellow_mask = cv2.inRange(hsv, lower_yellow, upper_yellow)
            
            # Brown foods
            lower_brown = np.array([10, 50, 20])
            upper_brown = np.array([20, 255, 200])
            brown_mask = cv2.inRange(hsv, lower_brown, upper_brown)
            
            combined_mask = red_mask | yellow_mask | brown_mask
            
            # Check if significant food-colored area
            food_pixels = np.sum(combined_mask > 0)
            total_pixels = region.shape[0] * region.shape[1]
            
            if food_pixels > total_pixels * 0.05:  # 5% of region
                return True, 0.6
            
            return False, 0.0
        except Exception as e:
            print(f"[ERROR] detect_food_by_features: {e}")
            return False, 0.0
    
    def is_classroom_object(self, class_name):
        """Check if detected object is relevant for classroom behavior detection"""
        class_name_lower = class_name.lower()
        
        # YOLO class names that are relevant for classroom
        classroom_keywords = [
            # Phone/Mobile
            'cell phone', 'phone', 'mobile', 'iphone', 'smartphone', 'cellphone', 'remote',
            # Writing instruments (YOLO often misclassifies these)
            'pen', 'pencil', 'marker', 'crayon', 'highlighter', 'stylus', 
            'toothbrush',  # YOLO sometimes detects pens as toothbrush
            'knife', 'spoon', 'fork',  # Sometimes thin objects are detected as utensils
            # Books/Papers (YOLO often misclassifies these)
            'book', 'notebook', 'textbook', 'paper', 'document', 'magazine', 'journal',
            'laptop', 'keyboard', 'mouse', 'tablet', 'ipad',  # Electronic reading devices
            # Food/Drink
            'apple', 'banana', 'sandwich', 'pizza', 'donut', 'food', 'cake', 'cookie',
            'cup', 'bottle', 'glass', 'water bottle', 'coffee cup', 'mug', 'drink',
            'orange', 'hot dog', 'carrot', 'broccoli', 'wine glass', 'bowl',
            # Other classroom objects
            'scissors', 'backpack', 'handbag', 'tie', 'umbrella'
        ]
        
        for keyword in classroom_keywords:
            if keyword in class_name_lower:
                return True
        
        return False
    
    def classify_object(self, object_name):
        """Classify detected object into behavior categories with improved matching"""
        object_name_lower = object_name.lower()
        
        # Phone detection - expanded keywords
        phone_keywords = ['cell phone', 'phone', 'mobile', 'iphone', 'smartphone', 'cellphone', 'remote']
        if any(kw in object_name_lower for kw in phone_keywords):
            return 'phone'
        
        # Writing instrument detection - expanded keywords (YOLO misclassifies these often)
        writing_keywords = [
            'pen', 'pencil', 'marker', 'crayon', 'highlighter', 'stylus',
            'toothbrush',  # YOLO sometimes detects pens as toothbrush
            'knife', 'spoon', 'fork'  # Sometimes thin objects detected as utensils
        ]
        if any(kw in object_name_lower for kw in writing_keywords):
            return 'pen'
        
        # Book/Reading material detection - expanded keywords (YOLO misclassifies these often)
        book_keywords = [
            'book', 'notebook', 'textbook', 'journal', 'magazine', 'paper', 'document',
            'laptop', 'keyboard', 'tablet', 'ipad'  # Electronic reading devices
        ]
        if any(kw in object_name_lower for kw in book_keywords):
            return 'book'
        
        # Food/Drink detection - STRICT keywords only (removed items that could be confused with academic objects)
        food_keywords = [
            'apple', 'banana', 'sandwich', 'pizza', 'donut', 'cake', 'cookie',
            'orange', 'hot dog', 'carrot', 'broccoli'
        ]
        if any(kw in object_name_lower for kw in food_keywords):
            return 'food'
        
        # Drink detection - separate from food to be more specific
        drink_keywords = ['cup', 'bottle', 'glass', 'water bottle', 'coffee cup', 'mug', 'drink', 'bowl']
        if any(kw in object_name_lower for kw in drink_keywords):
            # Only classify as food if it's clearly a drink container
            # Bottles and cups are less likely to be confused with books
            return 'food'
        
        return None
    
    def predict_behavior(self, frame, bbox, keypoints, person_id):
        """
        Predict behavior based on pose and objects with READING PRIORITY
        New Priority: hand_raising > using_phone > reading (book) > writing (book + pen) > eating > sitting
        """
        behavior = "sitting"
        confidence = 0.5
        
        # Handle None keypoints
        if keypoints is None:
            return behavior, confidence
        
        try:
            # 1. Check if hand is raised (HIGHEST PRIORITY - most distinctive)
            hand_raised, raise_conf = self.is_hand_raised(keypoints)
            if hand_raised:
                behavior = "hand_raising"
                confidence = raise_conf
                return behavior, confidence
            
            # 2. Check if sitting (DEFAULT POSTURE) - DON'T RETURN YET
            is_sitting, sit_conf = self.is_sitting(keypoints)
            if not is_sitting:
                sit_conf = 0.3
            
            # 3. Detect held objects with VERY aggressive detection
            detected_objects = self.detect_held_objects(frame, bbox, keypoints)
            
            # Debug: ALWAYS print detection attempts
            if self.frame_count % 30 == 0:
                print(f"[DEBUG] Person {person_id} - Attempting object detection...")
                if detected_objects:
                    print(f"[DEBUG] Person {person_id} detected objects: {detected_objects}")
                else:
                    print(f"[DEBUG] Person {person_id} - NO objects detected")
            
            if detected_objects:
                # Store detected objects for this person
                self.person_objects[person_id] = detected_objects
                
                # Classify ALL objects by category
                has_phone = False
                has_pen = False
                has_book = False
                has_food = False
                
                phone_conf = 0.0
                pen_conf = 0.0
                book_conf = 0.0
                food_conf = 0.0
                
                # First pass: collect all detections
                all_categories = []
                for obj_name, obj_conf in detected_objects:
                    category = self.classify_object(obj_name)
                    
                    if self.frame_count % 30 == 0:
                        print(f"[DEBUG] Object: {obj_name} -> Category: {category}, Conf: {obj_conf:.2f}")
                    
                    if category:
                        all_categories.append((category, obj_conf, obj_name))
                
                # Second pass: resolve conflicts (book/pen takes priority over food)
                has_academic = False  # Track if we have book or pen
                
                for category, obj_conf, obj_name in all_categories:
                    if category == 'phone':
                        has_phone = True
                        phone_conf = max(phone_conf, obj_conf)
                    elif category == 'pen':
                        has_pen = True
                        pen_conf = max(pen_conf, obj_conf)
                        has_academic = True
                    elif category == 'book':
                        has_book = True
                        book_conf = max(book_conf, obj_conf)
                        has_academic = True
                    elif category == 'food':
                        # Only accept food if no academic items detected
                        # This prevents misclassification of books/pens as food
                        if not has_academic:
                            has_food = True
                            food_conf = max(food_conf, obj_conf)
                        else:
                            if self.frame_count % 30 == 0:
                                print(f"[DEBUG] Ignoring food detection '{obj_name}' because academic items (book/pen) detected")
                
                # Debug: Print what was found
                if self.frame_count % 30 == 0:
                    print(f"[DEBUG] Categories found - Phone: {has_phone}, Pen: {has_pen}, Book: {has_book}, Food: {has_food}")
                    print(f"[DEBUG] Academic items detected: {has_academic}")
                
                # Check hand positions
                hand_near_face, face_conf = self.is_hand_near_face(keypoints)
                hand_near_body, body_conf = self.is_hand_near_body(keypoints)
                
                # BEHAVIOR CLASSIFICATION WITH STRICT PRIORITY
                # Priority: Phone > Reading (book) > Writing (book+pen or pen) > Eating (food + hand near face)
                
                # Priority 1: Phone (highest priority after hand raising)
                if has_phone:
                    behavior = "using_phone"
                    if hand_near_face:
                        confidence = max(phone_conf, face_conf) * 0.95
                    else:
                        confidence = phone_conf * 0.90
                    
                    if self.frame_count % 30 == 0:
                        print(f"[DEBUG] Person {person_id} -> USING_PHONE (conf: {confidence:.2f})")
                    return behavior, confidence
                
                # Priority 2: Reading (book/paper detected - HIGHEST PRIORITY for academic activities)
                if has_book:
                    # Check if pen is also detected
                    if has_pen and pen_conf > 0.25:  # Pen must have reasonable confidence
                        # Book + Pen = Writing (only if hand near body)
                        if hand_near_body:
                            behavior = "writing"
                            combined_conf = (pen_conf + book_conf) / 2
                            confidence = max(combined_conf, body_conf) * 0.95
                            
                            if self.frame_count % 30 == 0:
                                print(f"[DEBUG] Person {person_id} -> WRITING (book+pen, conf: {confidence:.2f})")
                            return behavior, confidence
                        else:
                            # If pen detected but hand not near body, assume reading
                            behavior = "reading"
                            confidence = book_conf * 0.90
                            
                            if self.frame_count % 30 == 0:
                                print(f"[DEBUG] Person {person_id} -> READING (book+pen but hand not near body, conf: {confidence:.2f})")
                            return behavior, confidence
                    else:
                        # Book only = Reading
                        behavior = "reading"
                        if hand_near_body:
                            confidence = max(book_conf, body_conf) * 0.95
                        else:
                            confidence = book_conf * 0.90
                        
                        if self.frame_count % 30 == 0:
                            print(f"[DEBUG] Person {person_id} -> READING (book only, conf: {confidence:.2f})")
                        return behavior, confidence
                
                # Priority 3: Writing (pen only, no book detected)
                # Only if hand is near body (writing posture)
                if has_pen:
                    if hand_near_body:
                        behavior = "writing"
                        confidence = max(pen_conf, body_conf) * 0.80
                        
                        if self.frame_count % 30 == 0:
                            print(f"[DEBUG] Person {person_id} -> WRITING (pen only, conf: {confidence:.2f})")
                        return behavior, confidence
                    else:
                        # Pen detected but hand not near body - might be holding pen while not writing
                        # Default to sitting
                        if self.frame_count % 30 == 0:
                            print(f"[DEBUG] Person {person_id} -> Pen detected but hand not near body, defaulting to SITTING")
                
                # Priority 4: Eating (food detected AND hand near face)
                # STRICT: Must have hand near face to be eating
                if has_food and hand_near_face:
                    behavior = "eating"
                    confidence = max(food_conf, face_conf) * 0.90
                    
                    if self.frame_count % 30 == 0:
                        print(f"[DEBUG] Person {person_id} -> EATING (food + hand near face, conf: {confidence:.2f})")
                    return behavior, confidence
                elif has_food and not hand_near_face:
                    # Food detected but hand not near face - likely false positive
                    if self.frame_count % 30 == 0:
                        print(f"[DEBUG] Person {person_id} -> Food detected but hand NOT near face, ignoring (likely false positive)")
            
            # 4. No objects detected - DEFAULT TO SITTING
            # Removed inference-based detection to prevent false positives
            
            # 5. Default to sitting
            behavior = "sitting"
            confidence = sit_conf
            
            if self.frame_count % 30 == 0:
                print(f"[DEBUG] Person {person_id} -> SITTING (default, conf: {confidence:.2f})")
            
        except Exception as e:
            print(f"[PoseObjectDetector] Error in predict_behavior: {e}")
            import traceback
            traceback.print_exc()
            behavior = "sitting"
            confidence = 0.5
        
        return behavior, confidence
    
    def smooth_behavior(self, person_id, behavior, confidence):
        """Apply temporal smoothing to behavior predictions"""
        if person_id not in self.person_behaviors:
            self.person_behaviors[person_id] = deque(maxlen=self.smoothing_window)
        
        self.person_behaviors[person_id].append((behavior, confidence))
        
        if len(self.person_behaviors[person_id]) < 2:
            return behavior, confidence
        
        # Weighted average based on confidence
        behavior_scores = defaultdict(float)
        total_weight = 0
        
        for hist_behavior, hist_confidence in self.person_behaviors[person_id]:
            behavior_scores[hist_behavior] += hist_confidence
            total_weight += hist_confidence
        
        if total_weight == 0:
            return behavior, confidence
        
        smoothed_behavior = max(behavior_scores, key=behavior_scores.get)
        smoothed_confidence = behavior_scores[smoothed_behavior] / len(self.person_behaviors[person_id])
        
        return smoothed_behavior, smoothed_confidence
    
    def process_frame(self, frame):
        """Process frame and detect behaviors with person tracking"""
        self.frame_count += 1
        
        # Clean up old tracked persons
        self.update_tracked_persons()
        
        # Detect people
        try:
            person_results = self.yolo_person(frame, conf=0.5, verbose=False, device=self.device)
        except Exception as e:
            print(f"[PoseObjectDetector] Person detection error: {e}")
            return {}
        
        # Detect poses
        try:
            pose_results = self.detect_pose(frame)
        except Exception as e:
            print(f"[PoseObjectDetector] Pose detection error: {e}")
            pose_results = None
        
        person_predictions = {}
        detected_persons = []  # Store all detected persons first
        
        if person_results and person_results[0].boxes:
            for box_idx, box in enumerate(person_results[0].boxes):
                if int(box.cls) == 0:  # Person class
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                    bbox = (x1, y1, x2, y2)
                    
                    # Get keypoints for this person by index
                    keypoints = None
                    if pose_results and pose_results[0].keypoints:
                        try:
                            if box_idx < len(pose_results[0].keypoints.xy):
                                kp_data = pose_results[0].keypoints.xy[box_idx]
                                if kp_data is not None and len(kp_data) > 0:
                                    keypoints = kp_data
                        except Exception as e:
                            print(f"[PoseObjectDetector] Keypoint extraction error: {e}")
                            keypoints = None
                    
                    detected_persons.append({
                        'bbox': bbox,
                        'keypoints': keypoints,
                        'box_idx': box_idx
                    })
            
            # Now assign person IDs using tracking
            for person_data in detected_persons:
                try:
                    bbox = person_data['bbox']
                    keypoints = person_data['keypoints']
                    
                    # Get or create consistent person ID using tracking
                    person_id = self.get_or_create_person_id(bbox)
                    
                    # Predict behavior
                    behavior, confidence = self.predict_behavior(
                        frame, bbox, keypoints, person_id
                    )
                    
                    # Apply smoothing
                    smoothed_behavior, smoothed_confidence = self.smooth_behavior(
                        person_id, behavior, confidence
                    )
                    
                    person_predictions[person_id] = (smoothed_behavior, smoothed_confidence, bbox)
                    
                    # Track analytics
                    self.behavior_counts[smoothed_behavior] += 1
                    self.behavior_confidences[smoothed_behavior].append(smoothed_confidence)
                    self.total_people_detected += 1
                    
                    # Debug logging every 30 frames
                    if self.frame_count % 30 == 0:
                        print(f"[Frame {self.frame_count}] Person {person_id}: {smoothed_behavior} ({smoothed_confidence:.2f}) at bbox {bbox}")
                        if person_id in self.person_objects:
                            print(f"  Detected objects: {self.person_objects[person_id]}")
                
                except Exception as e:
                    print(f"[PoseObjectDetector] Error processing person: {e}")
                    import traceback
                    traceback.print_exc()
                    continue
        
        return person_predictions
    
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
        """Convert frame to base64 for web display"""
        import base64
        from io import BytesIO
        
        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        frame_b64 = base64.b64encode(buffer).decode('utf-8')
        return frame_b64
    
    def get_analytics(self):
        """Get analytics data"""
        total_count = sum(self.behavior_counts.values())
        
        analytics = {}
        for behavior in self.color_map.keys():
            count = self.behavior_counts[behavior]
            confidences = self.behavior_confidences[behavior]
            avg_confidence = np.mean(confidences) if confidences else 0.0
            
            analytics[behavior] = {
                'count': count,
                'avg_confidence': avg_confidence
            }
        
        fps = self.frame_count / max(1, (datetime.now() - datetime.now()).total_seconds() + 1)
        
        return {
            'analytics': analytics,
            'total_people': len(self.person_behaviors),
            'frame_count': self.frame_count,
            'fps': fps,
            'avg_confidence': np.mean([c for confs in self.behavior_confidences.values() for c in confs]) if any(self.behavior_confidences.values()) else 0.0
        }
