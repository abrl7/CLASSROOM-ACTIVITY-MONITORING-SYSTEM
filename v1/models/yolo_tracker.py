import cv2
from ultralytics import YOLO
from deep_sort_realtime.deepsort_tracker import DeepSort
import torch

class YOLOTracker:
    """
    Person tracking using YOLO detection and DeepSort IoU-based tracking.
    
    This class implements person detection and tracking across video frames using:
    - YOLO (You Only Look Once) for person detection in each frame
    - DeepSort for IoU-based tracking to maintain consistent person IDs
    
    Key Features:
    - Detects persons using YOLOv8 object detection model
    - Tracks persons across frames using Intersection over Union (IoU) matching
    - Maintains consistent person IDs as long as person remains visible
    - Automatically resets IDs when person leaves frame for >5 seconds
    - Filters false positives using area ratio and confidence thresholds
    
    IoU-Based Tracking:
    The tracker uses Intersection over Union (IoU) to match detected persons
    between consecutive frames. IoU measures the overlap between bounding boxes:
    - High IoU (>0.3) indicates same person in consecutive frames
    - Low IoU indicates different person or person has moved significantly
    - DeepSort combines IoU with appearance features for robust tracking
    
    Timeout Behavior:
    - Person IDs persist across frames as long as person is detected
    - If person leaves frame, ID is kept for up to 5 seconds (150 frames at 30 FPS)
    - After 5 seconds without detection, ID is released and can be reused
    - This prevents ID accumulation and ensures fresh IDs for new persons
    
    Validates: Requirements 2.3 (Person ID persistence with 5-second timeout)
    """
    def __init__(self, model_path='models/yolov8n.pt', confidence_threshold=0.6, fps=30):
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.model = YOLO(model_path).to(self.device)
        self.confidence_threshold = confidence_threshold
        self.fps = fps
        
        # Calculate max_age for 5-second timeout
        # At 30 FPS, 5 seconds = 150 frames
        # This ensures person IDs are reset when person leaves frame for >5 seconds
        self.max_age_frames = int(5 * fps)  # 5 seconds * fps = frames
        
        # DeepSort parameters for IoU-based tracking with 5-second timeout
        # Validates: Requirements 2.3
        self.tracker = DeepSort(
            max_age=self.max_age_frames,  # Keep tracks for 5 seconds without detection (150 frames at 30 FPS)
            n_init=3,                     # Require 3 consecutive detections to confirm track
            nms_max_overlap=0.7,          # Reduced from 1.0 - more aggressive NMS to prevent duplicates
            max_cosine_distance=0.2,      # Reduced from 0.3 - stricter appearance matching
            nn_budget=100,                # Limit appearance feature budget
            max_iou_distance=0.7          # IoU threshold for matching (default, explicit for clarity)
        )

    def get_tracks(self, frame):
        """
        Detect and track persons in a frame.
        
        This method performs the following steps:
        1. Run YOLO detection to find all persons in the current frame
        2. Filter detections by confidence and area ratio to remove false positives
        3. Pass detections to DeepSort tracker for IoU-based matching
        4. Match current detections with previous tracks using IoU
        5. Assign consistent IDs to matched persons
        6. Create new IDs for unmatched detections
        7. Remove tracks that haven't been detected for >5 seconds
        
        IoU Matching Process:
        - For each detection, compute IoU with all active tracks
        - If IoU > threshold (0.3), match detection to existing track
        - If no match found, create new track with new ID
        - Tracks without matches for >5 seconds are removed
        
        Args:
            frame: Input video frame (numpy array in BGR format)
            
        Returns:
            List of dictionaries, each containing:
                - 'id': Persistent person ID (int)
                - 'bbox': Bounding box [x1, y1, x2, y2]
                - 'roi': Region of interest (cropped frame)
                
        Validates: Requirements 2.3 (IoU-based ID persistence)
        """
        # Run YOLO detection with IOU threshold for NMS
        results = self.model(
            frame, 
            conf=self.confidence_threshold, 
            iou=0.5,  # NMS IoU threshold - prevents overlapping boxes
            device=self.device, 
            verbose=False,
            classes=[0]  # Only detect person class (class 0)
        )[0]
        
        deepsort_detections = []
        
        if results.boxes is not None:
            for box in results.boxes:
                if int(box.cls) == 0: # Person class
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    w, h = x2 - x1, y2 - y1
                    
                    # Filter out very small or very large boxes (likely false positives)
                    box_area = w * h
                    frame_area = frame.shape[0] * frame.shape[1]
                    area_ratio = box_area / frame_area
                    
                    # Only keep boxes that are 2% to 80% of frame area
                    if 0.02 < area_ratio < 0.8:
                        confidence = box.conf.cpu().numpy()[0]
                        deepsort_detections.append(([x1, y1, w, h], confidence, 'person'))

        tracks = self.tracker.update_tracks(deepsort_detections, frame=frame)
        active_students = []
        
        for track in tracks:
            # Only use confirmed tracks (reduces false positives)
            if not track.is_confirmed(): 
                continue
            
            track_id = track.track_id
            ltrb = track.to_ltrb()
            x1, y1, x2, y2 = map(int, ltrb)
            
            # Validate bounding box
            if x2 <= x1 or y2 <= y1:
                continue
            
            # --- Minimal margin for stability (height only) ---
            h_margin = int((y2 - y1) * 0.05)  # Only 5% height margin
            y1 = max(0, y1 - h_margin)
            y2 = min(frame.shape[0], y2 + h_margin)
            # NO width margin - keep bbox tight horizontally
            
            roi = frame[y1:y2, x1:x2]
            if roi.size > 0:
                active_students.append({'id': track_id, 'bbox': [x1, y1, x2, y2], 'roi': roi})
        
        return active_students
    
    def get_tracking_timeout(self) -> float:
        """
        Get the tracking timeout in seconds.
        
        Returns the duration for which person IDs persist after a person
        leaves the frame. After this timeout, the ID is reset.
        
        Returns:
            Timeout duration in seconds (default: 5.0)
            
        Validates: Requirements 2.3
        """
        return self.max_age_frames / self.fps
    
    def reset_tracking(self) -> None:
        """
        Reset all tracking state.
        
        Clears all active tracks and resets the tracker to initial state.
        Useful for starting a new session or clearing stale tracks.
        """
        # Reinitialize the tracker to clear all state
        self.tracker = DeepSort(
            max_age=self.max_age_frames,
            n_init=3,
            nms_max_overlap=0.7,
            max_cosine_distance=0.2,
            nn_budget=100,
            max_iou_distance=0.7
        )