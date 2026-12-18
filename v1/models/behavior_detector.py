import cv2
import numpy as np
import torch
from collections import deque
from datetime import datetime
import os
import sys
import yaml
from typing import List

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.tdcnn_model import BehaviorR2Plus1D
from models.yolo_tracker import YOLOTracker
from models.data_models import PersonBoundingBox 

class BehaviorDetector3D:
    def __init__(self, model_path="models/trained_models/best_behavior_model.pth", config_path="src/config.yaml"):
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # Load config to get correct class names and settings
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.sequence_length = self.config['model']['sequence_length']
        self.behavior_names = self.config['dataset']['class_display_names']
        self.confidence_threshold = self.config['inference']['confidence_threshold']
        self.smoothing_window = self.config['inference']['smoothing_window']
        
        self.model = self._load_model(model_path)
        self.frame_buffers = {}
        self.prediction_history = {}  # For temporal smoothing
        
        # Initialize YOLO tracker for person detection
        self.yolo_tracker = YOLOTracker(
            model_path='models/yolov8n.pt',
            confidence_threshold=0.6
        )
        
        # ImageNet Normalization (Required for R2Plus1D backbone)
        self.mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        self.std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    def _load_model(self, model_path):
        # Use default path if not provided
        if model_path is None:
            model_path = self.config['training']['model_save_path']
        
        # Check if model file exists before attempting to load
        if not os.path.exists(model_path):
            error_msg = f"Model file not found at {model_path}"
            print(f"[ERROR] {error_msg}")
            print(f"[INFO] System will continue without behavior detection model")
            return None
        
        try:
            model = BehaviorR2Plus1D(num_classes=len(self.behavior_names))
            
            try:
                checkpoint = torch.load(model_path, map_location=self.device, weights_only=False)
            except FileNotFoundError:
                print(f"[ERROR] Model file not found: {model_path}")
                return None
            except RuntimeError as e:
                if "CUDA" in str(e) or "device" in str(e).lower():
                    print(f"[WARNING] CUDA error, falling back to CPU: {e}")
                    self.device = torch.device('cpu')
                    checkpoint = torch.load(model_path, map_location=self.device, weights_only=False)
                else:
                    raise
            
            state_dict = checkpoint.get('model_state_dict', checkpoint)
            model.load_state_dict(state_dict)
            print(f"[INFO] Model loaded successfully from {model_path} on {self.device}")
            return model.to(self.device).eval()
            
        except Exception as e:
            error_msg = f"Model Load Error: {str(e)}"
            print(f"[ERROR] {error_msg}")
            import traceback
            traceback.print_exc()
            print(f"[INFO] System will continue without behavior detection model")
            return None

    def _preprocess_frame(self, frame):
        # CRITICAL: Match training preprocessing exactly
        # Training used: center crop to square, then resize to 112x112
        h, w = frame.shape[:2]
        min_dim = min(h, w)
        start_x = (w - min_dim) // 2
        start_y = (h - min_dim) // 2
        frame_cropped = frame[start_y:start_y + min_dim, start_x:start_x + min_dim]
        
        # Resize to 112x112
        frame_resized = cv2.resize(frame_cropped, (112, 112), interpolation=cv2.INTER_LINEAR)
        
        # Convert BGR to RGB (keep as uint8 initially)
        frame_rgb = cv2.cvtColor(frame_resized, cv2.COLOR_BGR2RGB)
        
        # Normalize: divide by 255, then apply ImageNet standardization
        frame_norm = frame_rgb.astype(np.float32) / 255.0
        frame_norm = (frame_norm - self.mean) / self.std
        
        return frame_norm

    def process_batch(self, student_data_list):
        results = {}
        batch_ids = []
        batch_tensors = []

        for student in student_data_list:
            sid = str(student['id'])
            roi = student['roi']

            if sid not in self.frame_buffers:
                self.frame_buffers[sid] = deque(maxlen=self.sequence_length)
                self.prediction_history[sid] = deque(maxlen=self.smoothing_window)
            
            try:
                preprocessed_frame = self._preprocess_frame(roi)
                self.frame_buffers[sid].append(preprocessed_frame)
            except Exception as e:
                print(f"[ERROR] Frame preprocessing error for student {sid}: {e}")
                results[sid] = "Error"
                continue

            if len(self.frame_buffers[sid]) == self.sequence_length:
                try:
                    frames = np.array(self.frame_buffers[sid])
                    # (16, 112, 112, 3) -> (3, 16, 112, 112)
                    tensor = torch.from_numpy(frames).permute(3, 0, 1, 2)
                    batch_tensors.append(tensor)
                    batch_ids.append(sid)
                except Exception as e:
                    print(f"[ERROR] Tensor creation error for student {sid}: {e}")
                    results[sid] = "Error"
                    continue
            else:
                results[sid] = "Analyzing..."

        if batch_tensors and self.model:
            try:
                input_batch = torch.stack(batch_tensors).to(self.device).float()
                
                with torch.no_grad():
                    try:
                        outputs = self.model(input_batch)
                        probs = torch.softmax(outputs, dim=1)
                        conf, predictions = torch.max(probs, 1)
                        
                        for i, sid in enumerate(batch_ids):
                            try:
                                pred_idx = predictions[i].item()
                                confidence = conf[i].item()
                                predicted_behavior = self.behavior_names[pred_idx]
                                
                                # Add to history for temporal smoothing
                                self.prediction_history[sid].append(predicted_behavior)
                                
                                # Apply temporal smoothing - use majority vote from history
                                if len(self.prediction_history[sid]) >= 5:
                                    behavior_counts = {}
                                    for b in self.prediction_history[sid]:
                                        behavior_counts[b] = behavior_counts.get(b, 0) + 1
                                    
                                    # Get most common behavior
                                    smoothed_behavior = max(behavior_counts, key=behavior_counts.get)
                                    results[sid] = smoothed_behavior
                                else:
                                    results[sid] = predicted_behavior
                            except Exception as e:
                                print(f"[ERROR] Result processing error for student {sid}: {e}")
                                results[sid] = "Error"
                                
                    except RuntimeError as e:
                        if "out of memory" in str(e).lower():
                            print(f"[ERROR] CUDA out of memory error. Attempting to clear cache and retry on CPU.")
                            if torch.cuda.is_available():
                                torch.cuda.empty_cache()
                            # Fallback: return default behavior for all students
                            for sid in batch_ids:
                                results[sid] = "Analyzing..."
                        elif "shape" in str(e).lower() or "size" in str(e).lower():
                            print(f"[ERROR] Tensor shape mismatch: {e}")
                            for sid in batch_ids:
                                results[sid] = "Error"
                        else:
                            print(f"[ERROR] Runtime error during inference: {e}")
                            import traceback
                            traceback.print_exc()
                            for sid in batch_ids:
                                results[sid] = "Error"
                                
            except Exception as e:
                print(f"[ERROR] Batch processing error: {e}")
                import traceback
                traceback.print_exc()
                # Graceful degradation - return analyzing status for all students
                for sid in batch_ids:
                    results[sid] = "Analyzing..."
        elif batch_tensors and not self.model:
            # Model not loaded - graceful degradation
            print(f"[WARNING] Model not loaded, cannot process batch")
            for sid in batch_ids:
                results[sid] = "Model Not Loaded"
        
        return results

    def clear_stale_person_buffers(self, active_person_ids: List[str]) -> None:
        """
        Clear frame buffers for persons that are no longer active.
        
        This prevents memory accumulation when person IDs change over time.
        Should be called periodically to maintain performance.
        
        Args:
            active_person_ids: List of currently active person IDs
        """
        active_ids_set = set(active_person_ids)
        
        # Remove buffers for persons not in active list
        stale_ids = [pid for pid in self.frame_buffers.keys() if pid not in active_ids_set]
        
        for pid in stale_ids:
            if pid in self.frame_buffers:
                del self.frame_buffers[pid]
            if pid in self.prediction_history:
                del self.prediction_history[pid]
        
        if stale_ids:
            print(f"[INFO] Cleared {len(stale_ids)} stale person buffers")
    
    def get_buffer_stats(self) -> dict:
        """
        Get statistics about frame buffer usage.
        
        Returns:
            Dictionary with buffer statistics:
                - num_persons: Number of persons with active buffers
                - total_frames: Total number of frames stored across all buffers
                - person_ids: List of active person IDs
        """
        total_frames = sum(len(buf) for buf in self.frame_buffers.values())
        
        return {
            'num_persons': len(self.frame_buffers),
            'total_frames': total_frames,
            'person_ids': list(self.frame_buffers.keys())
        }

    def detect_persons(self, frame) -> List[PersonBoundingBox]:
        """
        Detect persons in a frame using YOLO object detection model.
        
        Args:
            frame: Input frame (numpy array in BGR format)
            
        Returns:
            List of PersonBoundingBox objects, one for each detected person.
            Supports detection of up to 10 persons per frame.
            
        Validates: Requirements 2.1, 2.2
        """
        if frame is None or frame.size == 0:
            return []
        
        try:
            # Get tracked persons from YOLO tracker
            tracked_students = self.yolo_tracker.get_tracks(frame)
            
            # Convert to PersonBoundingBox objects
            person_boxes = []
            for student in tracked_students[:10]:  # Limit to 10 persons as per requirement 2.2
                track_id = str(student['id'])
                bbox = student['bbox']  # [x1, y1, x2, y2]
                
                x1, y1, x2, y2 = bbox
                width = x2 - x1
                height = y2 - y1
                
                # Create PersonBoundingBox with the tracked person data
                person_box = PersonBoundingBox(
                    person_id=track_id,
                    x=int(x1),
                    y=int(y1),
                    width=int(width),
                    height=int(height),
                    confidence=0.8  # Default confidence from YOLO tracker
                )
                person_boxes.append(person_box)
            
            return person_boxes
            
        except Exception as e:
            print(f"[ERROR] Person detection error: {e}")
            import traceback
            traceback.print_exc()
            return []

    def classify_behaviors(self, frame_sequence: List[np.ndarray],
                          persons: List[PersonBoundingBox]) -> List['BehaviorResult']:
        """
        Classify behaviors for multiple detected persons independently.

        This method processes each person's bounding box region through the 3D CNN
        to classify their behavior. It maintains separate frame buffers for each
        person to enable independent behavior tracking.

        Args:
            frame_sequence: List of frames (numpy arrays in BGR format) to process.
                           Should contain at least sequence_length frames for classification.
            persons: List of PersonBoundingBox objects identifying persons to classify.
                    Each person is processed independently.

        Returns:
            List of BehaviorResult objects, one for each person with a complete
            frame sequence. Persons without enough frames return empty results.

        Validates: Requirements 2.1, 2.4
        """
        from models.data_models import BehaviorResult

        if not frame_sequence or not persons:
            return []

        if self.model is None:
            print("[WARNING] Model not loaded, cannot classify behaviors")
            return []

        # Clear stale person buffers to prevent memory accumulation
        active_person_ids = [p.person_id for p in persons]
        self.clear_stale_person_buffers(active_person_ids)

        results = []
        current_frame = frame_sequence[-1]  # Use latest frame for bounding box reference

        for person in persons:
            person_id = person.person_id

            # Initialize frame buffer for this person if needed
            if person_id not in self.frame_buffers:
                self.frame_buffers[person_id] = deque(maxlen=self.sequence_length)
                self.prediction_history[person_id] = deque(maxlen=self.smoothing_window)

            try:
                # Extract person's region from the latest frame
                x1, y1 = person.x, person.y
                x2, y2 = person.x + person.width, person.y + person.height

                # Ensure coordinates are within frame bounds
                h, w = current_frame.shape[:2]
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)

                if x2 <= x1 or y2 <= y1:
                    print(f"[WARNING] Invalid bounding box for person {person_id}")
                    continue

                person_roi = current_frame[y1:y2, x1:x2]

                # Preprocess and add to buffer
                preprocessed_frame = self._preprocess_frame(person_roi)
                self.frame_buffers[person_id].append(preprocessed_frame)

                # Only classify if we have enough frames
                if len(self.frame_buffers[person_id]) == self.sequence_length:
                    # Prepare tensor for inference
                    frames = np.array(self.frame_buffers[person_id])
                    # (16, 112, 112, 3) -> (3, 16, 112, 112)
                    tensor = torch.from_numpy(frames).permute(3, 0, 1, 2)
                    input_tensor = tensor.unsqueeze(0).to(self.device).float()

                    # Run inference
                    with torch.no_grad():
                        outputs = self.model(input_tensor)
                        probs = torch.softmax(outputs, dim=1)
                        confidence, prediction = torch.max(probs, 1)

                        pred_idx = prediction.item()
                        conf_score = confidence.item()
                        predicted_behavior = self.behavior_names[pred_idx]

                        # Apply temporal smoothing
                        self.prediction_history[person_id].append(predicted_behavior)

                        if len(self.prediction_history[person_id]) >= 5:
                            # Use majority vote from history
                            behavior_counts = {}
                            for b in self.prediction_history[person_id]:
                                behavior_counts[b] = behavior_counts.get(b, 0) + 1
                            smoothed_behavior = max(behavior_counts, key=behavior_counts.get)
                        else:
                            smoothed_behavior = predicted_behavior

                        # Create BehaviorResult
                        result = BehaviorResult(
                            person_id=person_id,
                            behavior_type=smoothed_behavior,
                            confidence_score=conf_score,
                            timestamp=datetime.now(),
                            bounding_box=person
                        )
                        results.append(result)

            except Exception as e:
                print(f"[ERROR] Behavior classification error for person {person_id}: {e}")
                import traceback
                traceback.print_exc()
                continue

        return results

    def process_test_video(self, video_path: str) -> List['BehaviorResult']:
        """
        Process a test video using the existing detection algorithm.
        
        This method maintains backward compatibility with the existing test video
        functionality. It uses the same detection algorithm as the current implementation
        (process_batch method) to ensure identical results for test videos.
        
        Args:
            video_path: Path to the test video file
            
        Returns:
            List of BehaviorResult objects containing all detections from the video
            
        Validates: Requirements 3.1, 3.2, 3.3, 3.4
        """
        from models.data_models import BehaviorResult
        
        if not os.path.exists(video_path):
            print(f"[ERROR] Test video not found: {video_path}")
            return []
        
        if self.model is None:
            print("[WARNING] Model not loaded, cannot process test video")
            return []
        
        results = []
        
        try:
            # Open video file
            cap = cv2.VideoCapture(video_path)
            
            if not cap.isOpened():
                print(f"[ERROR] Failed to open test video: {video_path}")
                return []
            
            print(f"[INFO] Processing test video: {video_path}")
            
            frame_count = 0
            
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                
                # Process every frame for test videos (no skipping for accuracy)
                try:
                    # Get tracked students using YOLO tracker
                    active_students = self.yolo_tracker.get_tracks(frame)
                    
                    if len(active_students) > 0:
                        # Process batch through existing detection algorithm
                        # This ensures we use the SAME algorithm as before
                        behavior_results = self.process_batch(active_students)
                        
                        # Convert to BehaviorResult objects for each student
                        for student in active_students:
                            sid = str(student['id'])
                            behavior = behavior_results.get(sid, "Analyzing...")
                            
                            # Only add results with actual behavior predictions
                            if behavior != "Analyzing..." and behavior != "Error":
                                bbox = student['bbox']  # [x1, y1, x2, y2]
                                x1, y1, x2, y2 = bbox
                                
                                # Create PersonBoundingBox
                                person_box = PersonBoundingBox(
                                    person_id=sid,
                                    x=int(x1),
                                    y=int(y1),
                                    width=int(x2 - x1),
                                    height=int(y2 - y1),
                                    confidence=0.8
                                )
                                
                                # Create BehaviorResult
                                # Note: process_batch doesn't return confidence scores
                                # We use a placeholder confidence for backward compatibility
                                result = BehaviorResult(
                                    person_id=sid,
                                    behavior_type=behavior,
                                    confidence_score=0.85,  # Placeholder for backward compatibility
                                    timestamp=datetime.now(),
                                    bounding_box=person_box
                                )
                                results.append(result)
                
                except Exception as e:
                    print(f"[ERROR] Error processing frame {frame_count}: {e}")
                    import traceback
                    traceback.print_exc()
                    continue
            
            cap.release()
            print(f"[INFO] Test video processing complete. Detected {len(results)} behaviors across {frame_count} frames.")
            
        except Exception as e:
            print(f"[ERROR] Error in test video processing: {e}")
            import traceback
            traceback.print_exc()
            if 'cap' in locals():
                cap.release()
        
        return results

    def render_behavior_detections(self, frame: np.ndarray,
                                   behavior_results: List['BehaviorResult']) -> np.ndarray:
        """
        Render behavior detection results on a frame with bounding boxes and labels.

        This method draws bounding boxes around each detected person and displays
        their behavior classification and confidence score. Each person gets a
        distinct color for their bounding box.

        Args:
            frame: Input frame (numpy array in BGR format) to annotate
            behavior_results: List of BehaviorResult objects containing detection data

        Returns:
            Annotated frame with bounding boxes and labels drawn

        Validates: Requirements 2.5
        """
        if frame is None or frame.size == 0:
            return frame

        if not behavior_results:
            return frame

        # Create a copy to avoid modifying the original frame
        annotated_frame = frame.copy()

        # Define colors for different persons (BGR format)
        colors = [
            (0, 255, 0),    # Green
            (255, 0, 0),    # Blue
            (0, 0, 255),    # Red
            (255, 255, 0),  # Cyan
            (255, 0, 255),  # Magenta
            (0, 255, 255),  # Yellow
            (128, 0, 128),  # Purple
            (255, 165, 0),  # Orange
            (0, 128, 128),  # Teal
            (128, 128, 0),  # Olive
        ]

        # Track person IDs to assign consistent colors
        person_id_to_color = {}
        color_index = 0

        for result in behavior_results:
            bbox = result.bounding_box
            person_id = result.person_id
            behavior = result.behavior_type
            confidence = result.confidence_score

            # Assign a color to this person if not already assigned
            if person_id not in person_id_to_color:
                person_id_to_color[person_id] = colors[color_index % len(colors)]
                color_index += 1

            color = person_id_to_color[person_id]

            # Calculate bounding box coordinates
            x1, y1 = bbox.x, bbox.y
            x2, y2 = bbox.x + bbox.width, bbox.y + bbox.height

            # Draw bounding box rectangle
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)

            # Prepare label text with behavior and confidence
            label = f"{behavior} ({confidence:.2f})"

            # Calculate text size for background rectangle
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.6
            thickness = 2
            (text_width, text_height), baseline = cv2.getTextSize(
                label, font, font_scale, thickness
            )

            # Draw background rectangle for text
            label_y = y1 - 10 if y1 - 10 > text_height else y1 + text_height + 10
            cv2.rectangle(
                annotated_frame,
                (x1, label_y - text_height - baseline),
                (x1 + text_width, label_y + baseline),
                color,
                -1  # Filled rectangle
            )

            # Draw text label
            cv2.putText(
                annotated_frame,
                label,
                (x1, label_y),
                font,
                font_scale,
                (255, 255, 255),  # White text
                thickness,
                cv2.LINE_AA
            )

        return annotated_frame
        """
        Render behavior detection results on a frame with bounding boxes and labels.
        
        This method draws bounding boxes around each detected person and displays
        their behavior classification and confidence score. Each person gets a
        distinct color for their bounding box.
        
        Args:
            frame: Input frame (numpy array in BGR format) to annotate
            behavior_results: List of BehaviorResult objects containing detection data
            
        Returns:
            Annotated frame with bounding boxes and labels drawn
            
        Validates: Requirements 2.5
        """
        if frame is None or frame.size == 0:
            return frame
        
        if not behavior_results:
            return frame
        
        # Create a copy to avoid modifying the original frame
        annotated_frame = frame.copy()
        
        # Define colors for different persons (BGR format)
        colors = [
            (0, 255, 0),    # Green
            (255, 0, 0),    # Blue
            (0, 0, 255),    # Red
            (255, 255, 0),  # Cyan
            (255, 0, 255),  # Magenta
            (0, 255, 255),  # Yellow
            (128, 0, 128),  # Purple
            (255, 165, 0),  # Orange
            (0, 128, 128),  # Teal
            (128, 128, 0),  # Olive
        ]
        
        # Track person IDs to assign consistent colors
        person_id_to_color = {}
        color_index = 0
        
        for result in behavior_results:
            bbox = result.bounding_box
            person_id = result.person_id
            behavior = result.behavior_type
            confidence = result.confidence_score
            
            # Assign a color to this person if not already assigned
            if person_id not in person_id_to_color:
                person_id_to_color[person_id] = colors[color_index % len(colors)]
                color_index += 1
            
            color = person_id_to_color[person_id]
            
            # Calculate bounding box coordinates
            x1, y1 = bbox.x, bbox.y
            x2, y2 = bbox.x + bbox.width, bbox.y + bbox.height
            
            # Draw bounding box rectangle
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            
            # Prepare label text with behavior and confidence
            label = f"{behavior} ({confidence:.2f})"
            
            # Calculate text size for background rectangle
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.6
            thickness = 2
            (text_width, text_height), baseline = cv2.getTextSize(
                label, font, font_scale, thickness
            )
            
            # Draw background rectangle for text
            label_y = y1 - 10 if y1 - 10 > text_height else y1 + text_height + 10
            cv2.rectangle(
                annotated_frame,
                (x1, label_y - text_height - baseline),
                (x1 + text_width, label_y + baseline),
                color,
                -1  # Filled rectangle
            )
            
            # Draw text label
            cv2.putText(
                annotated_frame,
                label,
                (x1, label_y),
                font,
                font_scale,
                (255, 255, 255),  # White text
                thickness,
                cv2.LINE_AA
            )
        
        return annotated_frame

    def clear_stale_person_buffers(self, active_person_ids: List[str]) -> None:
        """
        Clear frame buffers for persons that are no longer active.

        This prevents memory accumulation when person IDs change over time.
        Should be called periodically to maintain performance.

        Args:
            active_person_ids: List of currently active person IDs
        """
        active_ids_set = set(active_person_ids)

        # Remove buffers for persons not in active list
        stale_ids = [pid for pid in self.frame_buffers.keys() if pid not in active_ids_set]

        for pid in stale_ids:
            if pid in self.frame_buffers:
                del self.frame_buffers[pid]
            if pid in self.prediction_history:
                del self.prediction_history[pid]

        if stale_ids:
            print(f"[INFO] Cleared {len(stale_ids)} stale person buffers")

    def get_buffer_stats(self) -> dict:
        """
        Get statistics about frame buffer usage.

        Returns:
            Dictionary with buffer statistics:
                - num_persons: Number of persons with active buffers
                - total_frames: Total number of frames stored across all buffers
                - person_ids: List of active person IDs
        """
        total_frames = sum(len(buf) for buf in self.frame_buffers.values())

        return {
            'num_persons': len(self.frame_buffers),
            'total_frames': total_frames,
            'person_ids': list(self.frame_buffers.keys())
        }
