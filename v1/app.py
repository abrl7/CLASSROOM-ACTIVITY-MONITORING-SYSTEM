from flask import Flask, render_template, Response, jsonify, request, session, redirect, url_for
from flask_socketio import SocketIO, emit
from functools import wraps
import cv2
import json
import threading
import time
from datetime import datetime, timedelta
import os
import numpy as np
from collections import deque
import sqlite3
import base64
import logging

from models.behavior_detector import BehaviorDetector3D as BehaviorDetector
from models.yolo_tracker import YOLOTracker
from src.live_inference_engine import LiveInferenceEngine
from src.camera_inference_engine import CameraInferenceEngine
from src.inference import UnifiedBehaviorDetector
from src.simple_face_attendance import get_face_recognition_system
from utils.camera_utils import open_local_camera, IS_MAC, MAC_CAMERA_HINT
from utils.database import init_db, register_user, login_user, get_user_by_id, save_analytics, get_student_analytics, get_behavior_summary, create_session, end_session, add_frame_data, add_analytics_snapshot, get_session_analytics, get_recent_sessions, get_total_sessions, reset_database, save_live_session, save_live_detection, get_live_sessions, get_live_session_analytics, DB_PATH, get_attendance_by_session, get_student_attendance_history, get_face_student_by_id, get_dashboard_statistics, generate_classroom_share_code, get_classroom_by_share_code, get_classroom_share_code

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Wrapper class to adapt UnifiedBehaviorDetector to LiveInferenceEngine interface
class EnhancedInferenceAdapter:
    """
    Adapter to make UnifiedBehaviorDetector compatible with LiveInferenceEngine interface
    Adds pose estimation and object detection for webcam sources
    """
    def __init__(self, mode='test_samples'):
        self.mode = mode
        self.detector = UnifiedBehaviorDetector()
        
        # Initialize tracking variables
        self.frame_count = 0
        self.person_predictions = {}
        self.latest_frame = None
        self.start_time = datetime.now()
        
        # Analytics tracking
        self.behavior_counts = {}
        self.behavior_confidences = {}
        
        print(f"[INFO] EnhancedInferenceAdapter initialized with pose + object detection")
    
    def process_frame(self, frame):
        """Process frame and return predictions (compatible with LiveInferenceEngine)"""
        self.frame_count += 1
        
        # Detect students in frame
        active_students = self.detector.yolo_tracker.get_tracks(frame)
        
        # Deduplicate detections
        active_students = self.detector.deduplicate_detections(active_students)
        
        # Process each student
        self.person_predictions = {}
        
        for student in active_students:
            sid = str(student['id'])
            bbox = student['bbox']
            x1, y1, x2, y2 = bbox
            
            # Initialize frame buffer for this student if needed
            if sid not in self.detector.frame_buffers:
                self.detector.frame_buffers[sid] = []
            
            # Extract and preprocess student region
            student_region = frame[y1:y2, x1:x2]
            h, w = student_region.shape[:2]
            
            # Match training preprocessing
            min_dim = min(h, w)
            start_x = (w - min_dim) // 2
            start_y = (h - min_dim) // 2
            student_region = student_region[start_y:start_y + min_dim, start_x:start_x + min_dim]
            
            student_region = cv2.resize(student_region, tuple(self.detector.config['augmentation']['target_size']))
            student_region = cv2.cvtColor(student_region, cv2.COLOR_BGR2RGB)
            student_region = student_region.astype(np.uint8)
            
            # Add to frame buffer
            self.detector.frame_buffers[sid].append(student_region)
            
            # Predict behavior using CNN
            cnn_behavior = "sitting"
            cnn_confidence = 0.0
            
            if len(self.detector.frame_buffers[sid]) >= self.detector.seq_len:
                cnn_behavior, cnn_confidence = self.detector.predict_behavior(list(self.detector.frame_buffers[sid]))
            
            # Detect pose-based behavior
            pose_behavior = "sitting"
            pose_confidence = 0.0
            wrist_positions = []
            
            if self.detector.use_pose_estimation:
                pose_behavior, pose_confidence, pose_landmarks = self.detector.detect_pose_behavior(frame, bbox)
                if pose_behavior is None:
                    pose_behavior = "sitting"
                    pose_confidence = 0.0
                
                # Extract wrist positions for object detection
                if pose_landmarks:
                    landmarks = pose_landmarks.landmark
                    left_wrist = landmarks[self.detector.mp_pose.PoseLandmark.LEFT_WRIST]
                    right_wrist = landmarks[self.detector.mp_pose.PoseLandmark.RIGHT_WRIST]
                    if left_wrist.visibility > 0.5:
                        wrist_positions.append((left_wrist.x, left_wrist.y))
                    if right_wrist.visibility > 0.5:
                        wrist_positions.append((right_wrist.x, right_wrist.y))
            
            # Detect objects in hand
            detected_objects = {}
            smoothed_objects = {}
            
            if self.detector.use_object_detection and len(wrist_positions) > 0:
                detected_objects = self.detector.detect_objects_in_hand(frame, bbox, wrist_positions)
                smoothed_objects = self.detector.get_smoothed_objects(sid, detected_objects)
            
            # Combine predictions
            if self.detector.use_pose_estimation and pose_behavior is not None:
                final_behavior, final_confidence = self.detector.combine_predictions(
                    cnn_behavior, cnn_confidence,
                    pose_behavior, pose_confidence,
                    smoothed_objects
                )
            else:
                final_behavior = cnn_behavior
                final_confidence = cnn_confidence
            
            # Apply temporal smoothing
            smoothed_behavior, smoothed_confidence = self.detector.get_smoothed_prediction(
                sid, final_behavior, final_confidence
            )
            
            # Store prediction
            self.person_predictions[int(sid)] = (smoothed_behavior, smoothed_confidence, bbox)
            
            # Track analytics
            self.behavior_counts[smoothed_behavior] = self.behavior_counts.get(smoothed_behavior, 0) + 1
            if smoothed_behavior not in self.behavior_confidences:
                self.behavior_confidences[smoothed_behavior] = []
            self.behavior_confidences[smoothed_behavior].append(smoothed_confidence)
        
        return self.person_predictions
    
    def draw_predictions(self, frame, person_predictions):
        """Draw predictions on frame (compatible with LiveInferenceEngine)"""
        display_frame = frame.copy()
        
        if person_predictions:
            for person_id, (behavior, confidence, (x1, y1, x2, y2)) in person_predictions.items():
                color = self.detector.color_map.get(behavior, (0, 255, 0))
                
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
        """Convert frame to base64 (compatible with LiveInferenceEngine)"""
        _, buffer = cv2.imencode('.jpg', frame)
        return base64.b64encode(buffer).decode('utf-8')
    
    def get_analytics(self):
        """Get analytics (compatible with LiveInferenceEngine)"""
        total_detections = sum(self.behavior_counts.values())
        
        analytics = {}
        for behavior in self.detector.class_names:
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


app = Flask(__name__)
def _load_secret_key():
    """Signs login sessions. Never hardcode it in a public repo.

    Uses the SECRET_KEY environment variable if set; otherwise generates a
    random key once and keeps it in .secret_key (git-ignored) so logins
    survive server restarts.
    """
    key = os.environ.get('SECRET_KEY')
    if key:
        return key
    key_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.secret_key')
    if os.path.exists(key_file):
        with open(key_file) as f:
            return f.read().strip()
    import secrets
    key = secrets.token_hex(32)
    with open(key_file, 'w') as f:
        f.write(key)
    return key

app.config['SECRET_KEY'] = _load_secret_key()
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Initialize database
init_db()

# Migrate face_students table to remove UNIQUE constraint from roll_number
from utils.database import migrate_face_students_table, migrate_students_table, migrate_classrooms_table
migrate_face_students_table()
migrate_students_table()
migrate_classrooms_table()

# Check and fix database integrity
from utils.db_integrity import check_and_fix_integrity
check_and_fix_integrity()

# Initialize components
print("Initializing Behavior Detector...")
behavior_detector = BehaviorDetector()
print("Initializing YOLO Tracker...")
yolo_tracker = YOLOTracker(confidence_threshold=0.5)

# Global variables for session management
monitoring_sessions = {}
current_session_id = None
behavior_history = {}

# Live feed sessions
live_feed_sessions = {}  # session_id -> {'engine': engine, 'cap': video_capture, 'thread': thread}

# Model preloading
models_preloaded = False
preload_lock = threading.Lock()

# Authentication decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def log_authorization_failure(action: str, required_role: str, user_role: str = None, user_id: str = None):
    """
    Log authorization failure with context.
    
    Args:
        action: The action that was attempted (e.g., 'delete_student', 'access_admin_dashboard')
        required_role: The role required for the action
        user_role: The role of the user attempting the action (if available)
        user_id: The ID of the user attempting the action (if available)
    
    Validates: Requirements 13.2, 13.3, 13.4
    """
    logger.warning(
        f"Authorization failure: User attempted '{action}' which requires '{required_role}' role",
        extra={
            'action': action,
            'required_role': required_role,
            'user_role': user_role or session.get('role', 'unknown'),
            'user_id': user_id or session.get('user_id', 'unknown'),
            'username': session.get('username', 'unknown'),
            'endpoint': request.endpoint,
            'remote_addr': request.remote_addr,
            'timestamp': datetime.utcnow().isoformat()
        }
    )

# ==================== FRONTEND ROUTES ====================

@app.route('/')
def index():
    """Main landing page"""
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if request.method == 'GET':
        return render_template('register.html')
    
    if request.method == 'POST':
        try:
            data = request.get_json()
            username = data.get('username')
            email = data.get('email')
            password = data.get('password')
            full_name = data.get('full_name')
            role = data.get('role', 'student')
            
            # Validate input
            if not all([username, email, password, full_name]):
                return jsonify({'success': False, 'message': 'Missing required fields'}), 400
            
            # Validate email format
            if '@' not in email or '.' not in email:
                return jsonify({'success': False, 'message': 'Invalid email format'}), 400
            
            # Validate password strength
            if len(password) < 6:
                return jsonify({'success': False, 'message': 'Password must be at least 6 characters'}), 400
            
            # Register user in database (separate tables for admin and student)
            success, message = register_user(full_name, email, username, password, role)
            
            if success:
                return jsonify({
                    'success': True,
                    'message': 'Registration successful',
                    'redirect': '/login'
                })
            else:
                return jsonify({'success': False, 'message': message}), 400
                
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'GET':
        return render_template('login.html')
    
    if request.method == 'POST':
        try:
            data = request.get_json()
            username = data.get('username')
            password = data.get('password')
            role = data.get('role', 'student')
            
            # Validate input
            if not username or not password:
                return jsonify({'success': False, 'message': 'Username and password required'}), 400
            
            # Authenticate user from database
            success, user_data = login_user(username, password, role)
            
            if success:
                # Set session
                session['user_id'] = user_data['id']
                session['username'] = user_data['username']
                session['role'] = user_data['role']
                session['full_name'] = user_data['full_name']
                session['email'] = user_data['email']
                
                # Redirect based on role
                redirect_url = '/admin' if role == 'admin' else '/student'
                
                return jsonify({
                    'success': True,
                    'message': 'Login successful',
                    'redirect': redirect_url
                })
            else:
                return jsonify({'success': False, 'message': user_data}), 401
                
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/logout')
def logout():
    """User logout"""
    session.clear()
    return redirect(url_for('index'))

@app.route('/admin')
@login_required
def admin_dashboard():
    """Admin dashboard"""
    if session.get('role') != 'admin':
        return redirect(url_for('index'))
    return render_template('admin.html')

@app.route('/student')
@login_required
def student_dashboard():
    """Student dashboard"""
    if session.get('role') != 'student':
        return redirect(url_for('index'))
    return render_template('student.html')

@app.route('/records')
@login_required
def student_records():
    """Student records page"""
    if session.get('role') != 'student':
        return redirect(url_for('index'))
    return render_template('records.html')

@app.route('/livefeed')
@login_required
def livefeed():
    """Live feed page"""
    if session.get('role') != 'admin':
        return redirect(url_for('index'))
    return render_template('livefeed.html')

@app.route('/analytics')
@login_required
def analytics():
    """Analytics page"""
    if session.get('role') != 'admin':
        return redirect(url_for('index'))
    return render_template('analytics.html')

@app.route('/face_recognition')
@login_required
def face_recognition():
    """Redirect to classroom page (face_recognition is now classroom)"""
    return redirect(url_for('classroom'))

@app.route('/aboutus')
def about_us():
    """About us page"""
    return render_template('aboutus.html')

# ==================== API ROUTES ====================

@app.route('/api/user')
@login_required
def get_user():
    """Get current user info"""
    user_id = session.get('user_id')
    role = session.get('role')
    
    user = get_user_by_id(user_id, role)
    if user:
        return jsonify({
            'user': {
                'id': user['id'],
                'username': user['username'],
                'email': user['email'],
                'full_name': user['full_name'],
                'role': role
            }
        })
    
    return jsonify({'error': 'User not found'}), 404

@app.route('/api/dashboard_stats')
@login_required
def get_dashboard_stats():
    """Get dashboard statistics (admin only)"""
    if session.get('role') != 'admin':
        log_authorization_failure('get_dashboard_stats', 'admin')
        return jsonify({'error': 'Unauthorized'}), 403
    
    try:
        stats = get_dashboard_statistics()
        return jsonify({'success': True, 'stats': stats})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/preload_models', methods=['POST'])
@login_required
def preload_models():
    """Preload models for faster detection startup"""
    global models_preloaded
    
    if session.get('role') != 'admin':
        log_authorization_failure('preload_models', 'admin')
        return jsonify({'status': 'error', 'message': 'Only admins can preload models'}), 403
    
    try:
        with preload_lock:
            if models_preloaded:
                return jsonify({'status': 'success', 'message': 'Models already preloaded'})
            
            print("Preloading models in background...")
            
            def preload_in_background():
                global models_preloaded
                try:
                    print("Creating LiveInferenceEngine for preloading...")
                    
                    # Check if required model files exist
                    model_paths = [
                        "models/trained_models/best_behavior_model.pth",
                        "models/yolov8n.pt"
                    ]
                    
                    missing_models = []
                    for model_path in model_paths:
                        if not os.path.exists(model_path):
                            missing_models.append(model_path)
                    
                    if missing_models:
                        error_msg = f"Missing model files: {', '.join(missing_models)}"
                        app.logger.error(f"Model preload failed: {error_msg}")
                        print(f"[ERROR] {error_msg}")
                        models_preloaded = False
                        return
                    
                    # Create a temporary engine to preload models
                    temp_engine = LiveInferenceEngine(mode='test_samples')
                    print("Models preloaded successfully")
                    app.logger.info("Models preloaded successfully")
                    models_preloaded = True
                    
                except FileNotFoundError as e:
                    error_msg = f"Model file not found: {str(e)}"
                    app.logger.error(f"Model preload failed: {error_msg}", exc_info=True)
                    print(f"[ERROR] {error_msg}")
                    models_preloaded = False
                    
                except RuntimeError as e:
                    # Handle CUDA/device errors
                    if "CUDA" in str(e) or "device" in str(e).lower():
                        error_msg = f"GPU/CUDA error, attempting CPU fallback: {str(e)}"
                        app.logger.warning(error_msg)
                        print(f"[WARNING] {error_msg}")
                        try:
                            # Try CPU fallback
                            torch.cuda.is_available = lambda: False
                            temp_engine = LiveInferenceEngine(mode='test_samples')
                            print("Models preloaded successfully on CPU")
                            app.logger.info("Models preloaded successfully on CPU (GPU fallback)")
                            models_preloaded = True
                        except Exception as cpu_error:
                            error_msg = f"CPU fallback also failed: {str(cpu_error)}"
                            app.logger.error(error_msg, exc_info=True)
                            print(f"[ERROR] {error_msg}")
                            models_preloaded = False
                    else:
                        error_msg = f"Runtime error during model loading: {str(e)}"
                        app.logger.error(error_msg, exc_info=True)
                        print(f"[ERROR] {error_msg}")
                        models_preloaded = False
                        
                except Exception as e:
                    error_msg = f"Unexpected error preloading models: {str(e)}"
                    app.logger.error(error_msg, exc_info=True)
                    print(f"[ERROR] {error_msg}")
                    models_preloaded = False
            
            # Start preloading in background thread
            preload_thread = threading.Thread(target=preload_in_background, daemon=True)
            preload_thread.start()
            
            return jsonify({'status': 'success', 'message': 'Model preloading started in background'})
    
    except Exception as e:
        error_msg = f"Failed to start model preloading: {str(e)}"
        app.logger.error(error_msg, exc_info=True)
        return jsonify({'status': 'error', 'message': error_msg}), 500

@app.route('/get_student_analytics/<int:student_id>')
@login_required
def get_student_analytics_route(student_id):
    """Get analytics for a specific student"""
    try:
        # Get student info
        student = get_user_by_id(student_id, 'student')
        if not student:
            return jsonify({'error': 'Student not found'}), 404
        
        # Get analytics from database
        analytics = get_student_analytics(student_id)
        summary = get_behavior_summary(student_id)
        
        return jsonify({
            'student_id': student_id,
            'student_name': student['full_name'],
            'analytics': analytics or [],
            'summary': summary or [],
            'behavior': summary[0]['behavior'] if summary else 'Analyzing...',
            'time': datetime.now().strftime('%H:%M:%S')
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/upload_scan', methods=['POST'])
@login_required
def upload_scan():
    """Upload and process video for detection"""
    try:
        if 'video' not in request.files:
            return jsonify({'error': 'No video file provided'}), 400
        
        video_file = request.files['video']
        if video_file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Save temporary file
        temp_path = f'/tmp/{video_file.filename}'
        video_file.save(temp_path)
        
        # Process video
        activities = process_uploaded_video(temp_path)
        
        # Clean up
        if os.path.exists(temp_path):
            os.remove(temp_path)
        
        return jsonify({
            'success': True,
            'activities': activities,
            'message': 'Video processed successfully'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def process_uploaded_video(video_path):
    """Process uploaded video and return detected activities"""
    global behavior_detector
    
    activities = []
    
    # Add error handling for video capture initialization
    try:
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            app.logger.error(f"Failed to open video file: {video_path}")
            return activities
        
        # Get video FPS for accurate timestamp calculation
        video_fps = cap.get(cv2.CAP_PROP_FPS)
        if video_fps == 0:
            video_fps = 30.0  # Fallback to 30 FPS if unable to detect
            app.logger.warning(f"Unable to detect video FPS, using default: {video_fps}")
        
        # Verify behavior detector is initialized
        if behavior_detector is None:
            app.logger.error("Behavior detector is not initialized")
            cap.release()
            return activities
        
        frame_count = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            
            # Process every 5th frame for efficiency
            if frame_count % 5 == 0:
                try:
                    # Get tracked students with ROIs and bboxes
                    active_students = yolo_tracker.get_tracks(frame)
                    
                    if len(active_students) > 0:
                        # Process batch through behavior detector
                        behavior_results = behavior_detector.process_batch(active_students)
                        
                        # Collect activity data for each student
                        for student in active_students:
                            sid = str(student['id'])
                            behavior = behavior_results.get(sid, "Analyzing...")
                            
                            # Only add activities with actual behavior predictions
                            if behavior != "Analyzing...":
                                # Calculate timestamp from frame number and FPS
                                timestamp = frame_count / video_fps
                                
                                # Get bbox coordinates
                                bbox = student['bbox']  # [x1, y1, x2, y2]
                                
                                # Note: BehaviorDetector3D doesn't return confidence per prediction
                                # It uses temporal smoothing and returns the behavior label only
                                # We'll use a placeholder confidence for now
                                # In a real implementation, we'd need to modify BehaviorDetector3D
                                # to return confidence scores along with predictions
                                confidence = 0.85  # Placeholder - would need model modification
                                
                                activities.append({
                                    'student_id': sid,
                                    'behavior': behavior,
                                    'timestamp': timestamp,
                                    'confidence': confidence,
                                    'frame_number': frame_count,
                                    'bbox': bbox
                                })
                
                except Exception as e:
                    app.logger.error(f"Error processing frame {frame_count}: {e}", exc_info=True)
                    continue
        
        cap.release()
        app.logger.info(f"Video processing complete. Detected {len(activities)} activities.")
        
    except Exception as e:
        app.logger.error(f"Error in video processing: {e}", exc_info=True)
        if 'cap' in locals():
            cap.release()
    
    return activities

@app.route('/start_monitoring', methods=['POST'])
def start_monitoring():
    """Start monitoring from video source"""
    global current_session_id
    
    try:
        # Get request data - try JSON first, then form data
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form
        
        source_type = data.get('source_type', 'webcam')
        source_value = data.get('source_value', '0')
        classroom_name = data.get('classroom_name', 'Unknown')
        instructor_name = data.get('instructor_name', 'Unknown')
        
        # Generate unique session ID
        session_id = f"session_{int(time.time())}"
        current_session_id = session_id
        
        # Create database session
        db_session_id = create_session(
            session_id=session_id,
            classroom_name=classroom_name,
            instructor_name=instructor_name
        )
        
        # Initialize session data
        monitoring_sessions[session_id] = {
            'active': True,
            'source_type': source_type,
            'source_value': source_value,
            'tracker': yolo_tracker,
            'behavior_detector': behavior_detector,
            'detections': [],
            'start_time': datetime.now(),
            'frame_count': 0,
            'last_analytics_emit': 0,
            'last_analytics_snapshot': 0,
            'db_session_id': db_session_id,
            'analytics_history': [],
        }
        
        # Start processing in a separate thread
        processing_thread = threading.Thread(
            target=process_video_stream,
            args=(session_id, source_type, source_value),
            name=f"video_processor_{session_id}"
        )
        processing_thread.daemon = True
        processing_thread.start()
        
        print(f"Monitoring started for session {session_id} (DB Session: {db_session_id})")
        return jsonify({
            'status': 'started', 
            'message': 'Monitoring started',
            'session_id': session_id,
            'db_session_id': db_session_id
        })
        
    except Exception as e:
        print(f"Error starting monitoring: {e}")
        return jsonify({
            'status': 'error', 
            'message': f'Failed to start monitoring: {str(e)}'
        }), 500

@app.route('/stop_monitoring', methods=['POST'])
def stop_monitoring():
    """Stop monitoring"""
    global current_session_id
    
    try:
        session_id = None
        try:
            if request.is_json:
                data = request.get_json()
                session_id = data.get('session_id') if data else None
        except:
            pass
        
        if not session_id:
            session_id = request.form.get('session_id')
        
        if not session_id:
            session_id = current_session_id
        
        if session_id and session_id in monitoring_sessions:
            monitoring_sessions[session_id]['active'] = False
            db_session_id = monitoring_sessions[session_id].get('db_session_id')
            
            def cleanup_session():
                time.sleep(2)  # Wait for threads to finish
                if db_session_id:
                    end_session(db_session_id)
                if session_id in monitoring_sessions:
                    del monitoring_sessions[session_id]
            
            cleanup_thread = threading.Thread(target=cleanup_session)
            cleanup_thread.daemon = True
            cleanup_thread.start()
            
            current_session_id = None
            return jsonify({
                'status': 'stopped', 
                'message': 'Monitoring stopped',
                'session_id': session_id,
                'db_session_id': db_session_id
            })
        else:
            return jsonify({'status': 'error', 'message': 'No active session found'}), 400
            
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

def process_video_stream(session_id, source_type, source_value):
    """Process video stream in a separate thread"""
    if session_id not in monitoring_sessions: return
    
    # Enhanced error handling for VideoCapture initialization
    try:
        if source_type == 'webcam':
            cap = cv2.VideoCapture(int(source_value) if source_value.isdigit() else 0)
        elif source_type == 'video_file' or source_type == 'ip_camera':
            cap = cv2.VideoCapture(source_value)
        else:
            cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            error_msg = f"Failed to open video source: {source_type}={source_value}"
            app.logger.error(f"[Session {session_id}] {error_msg}")
            if session_id in monitoring_sessions:
                monitoring_sessions[session_id]['error'] = error_msg
            return
    except Exception as e:
        error_msg = f"VideoCapture initialization error: {str(e)}"
        app.logger.error(f"[Session {session_id}] {error_msg}", exc_info=True)
        if session_id in monitoring_sessions:
            monitoring_sessions[session_id]['error'] = error_msg
        return
    
    # RTX 4060 can handle higher FPS, but we set 15 for stability
    cap.set(cv2.CAP_PROP_FPS, 15) 
    session = monitoring_sessions[session_id]
    db_session_id = session.get('db_session_id')
    
    frame_read_failures = 0
    max_frame_read_failures = 3
    
    while session['active'] and cap.isOpened():
        try:
            ret, frame = cap.read()
            if not ret:
                frame_read_failures += 1
                app.logger.warning(f"[Session {session_id}] Frame read failure {frame_read_failures}/{max_frame_read_failures}")
                
                if frame_read_failures >= max_frame_read_failures:
                    error_msg = f"Max frame read failures reached ({max_frame_read_failures})"
                    app.logger.error(f"[Session {session_id}] {error_msg}")
                    session['error'] = error_msg
                    break
                
                time.sleep(0.1)  # Brief pause before retry
                continue
            
            # Reset failure counter on successful read
            frame_read_failures = 0
            session['frame_count'] += 1
        except Exception as e:
            app.logger.error(f"[Session {session_id}] Frame read exception: {str(e)}", exc_info=True)
            frame_read_failures += 1
            if frame_read_failures >= max_frame_read_failures:
                session['error'] = f"Frame read exception: {str(e)}"
                break
            time.sleep(0.1)
            continue
        
        # Process every 2nd frame for optimal real-time GPU usage
        if session['frame_count'] % 2 == 0:
            try:
                processed_frame, detections = process_frame(frame, session_id)
                session['detections'] = detections
                
                _, buffer = cv2.imencode('.jpg', processed_frame)
                frame_bytes = buffer.tobytes()
                
                socketio.emit('video_frame', {
                    'frame': frame_bytes.hex(),
                    'session_id': session_id,
                    'timestamp': datetime.now().isoformat()
                })
                
                current_time = time.time()
                analytics_data = generate_analytics(detections)
                
                session['analytics_history'].append({
                    'timestamp': datetime.now().isoformat(),
                    'data': analytics_data
                })
                
                if current_time - session['last_analytics_emit'] > 1:
                    socketio.emit('analytics_update', {
                        'session_id': session_id,
                        'analytics': analytics_data,
                        'detection_count': len(detections),
                        'timestamp': datetime.now().isoformat()
                    })
                    session['last_analytics_emit'] = current_time
                
                if current_time - session['last_analytics_snapshot'] > 5:
                    if db_session_id:
                        try:
                            add_analytics_snapshot(db_session_id, analytics_data['total_students'], analytics_data['attentive_count'], analytics_data['distracted_count'], analytics_data['using_phone_count'], analytics_data['attention_percentage'])
                            if detections:
                                for det in detections:
                                    add_frame_data(db_session_id, det['student_id'], det['behaviors'][0], det['confidence'])
                        except Exception as db_error:
                            app.logger.error(f"[Session {session_id}] Database error in analytics snapshot: {str(db_error)}", exc_info=True)
                            # Continue processing even if database write fails
                    session['last_analytics_snapshot'] = current_time
                    
            except Exception as e:
                app.logger.error(f"[Session {session_id}] Frame processing error at frame {session['frame_count']}: {str(e)}", exc_info=True)
                # Graceful degradation - continue processing next frame
                # Don't break the loop, just log and continue
                continue
        
        time.sleep(0.01)
    
    # Cleanup
    try:
        cap.release()
        app.logger.info(f"[Session {session_id}] Video stream processing ended. Total frames: {session.get('frame_count', 0)}")
    except Exception as e:
        app.logger.error(f"[Session {session_id}] Error during cleanup: {str(e)}", exc_info=True)

def process_frame(frame, session_id):
    if session_id not in monitoring_sessions:
        return frame, []
    
    session = monitoring_sessions[session_id]
    tracker = session['tracker']
    detector = session['behavior_detector']
    
    active_students = tracker.get_tracks(frame)
    behavior_results = detector.process_batch(active_students)
    
    processed_detections = []
    display_frame = frame.copy()
    
    color_map = {
        'writing': (0, 255, 0), 'sitting': (200, 200, 200), 'reading': (255, 255, 0),
        'using_phone': (0, 0, 255), 'hand_raising': (0, 165, 255), 'eating': (255, 0, 255),
        'disruptive': (0, 0, 139), 'Analyzing...': (128, 128, 128)
    }

    for student in active_students:
        sid = str(student['id'])
        raw_behavior = behavior_results.get(sid, "Analyzing...")
        
        if sid not in behavior_history:
            behavior_history[sid] = deque(maxlen=20) 

        if raw_behavior != "Analyzing...":
            behavior_history[sid].append(raw_behavior)
        
        # --- ROBUST VOTING ---
        if len(behavior_history[sid]) >= 10:
            # Get counts of all behaviors in window
            counts = {b: list(behavior_history[sid]).count(b) for b in set(behavior_history[sid])}
            stable_behavior = max(counts, key=counts.get)
            
            # Confidence requirement: Behavior must represent 70% of the window
            confidence_score = counts[stable_behavior] / len(behavior_history[sid])
            if confidence_score > 0.7:
                behavior = stable_behavior
                confidence = confidence_score
            else:
                behavior = "sitting" # Default to neutral if uncertain
                confidence = 0.5
        else:
            behavior = "Analyzing..."
            confidence = 0.0

        processed_detections.append({
            'student_id': sid,
            'bbox': student['bbox'],
            'behaviors': [behavior],
            'confidence': confidence
        })
        
        x1, y1, x2, y2 = student['bbox']
        color = color_map.get(behavior, (0, 255, 0))
        cv2.rectangle(display_frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(display_frame, f"ID:{sid} {behavior}", (x1, y1 - 10), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                    
    return display_frame, processed_detections

def generate_analytics(detections):
    """Generate analytics from current detections"""
    if not detections:
        return {
            'total_students': 0, 'attentive_count': 0, 'distracted_count': 0,
            'sleeping_count': 0, 'using_phone_count': 0, 'attention_percentage': 0,
            'timestamp': datetime.now().isoformat()
        }
    
    counts = {'attentive': 0, 'distracted': 0, 'sleeping': 0, 'using_phone': 0}
    
    for det in detections:
        primary_behavior = det['behaviors'][0]
        # Engagement logic: categorize your 7 classes into dashboard metrics
        if primary_behavior in ['writing', 'reading', 'sitting', 'hand_raising']:
            counts['attentive'] += 1
        elif primary_behavior in ['talking', 'eating']:
            counts['distracted'] += 1
        elif primary_behavior == 'using_phone':
            counts['using_phone'] += 1
        else:
            counts['attentive'] += 1
            
    total = len(detections)
    attn_pct = (counts['attentive'] / total * 100) if total > 0 else 0
    
    return {
        'total_students': total,
        'attentive_count': counts['attentive'],
        'distracted_count': counts['distracted'],
        'sleeping_count': counts['sleeping'],
        'using_phone_count': counts['using_phone'],
        'attention_percentage': round(attn_pct, 2),
        'timestamp': datetime.now().isoformat()
    }

@app.route('/get_analytics', methods=['GET'])
def get_analytics():
    session_id = request.args.get('session_id')
    db_session_id = request.args.get('db_session_id')
    
    if session_id and session_id in monitoring_sessions:
        detections = monitoring_sessions[session_id].get('detections', [])
        return jsonify({
            'status': 'success',
            'session_id': session_id,
            'analytics': generate_analytics(detections),
            'is_active': monitoring_sessions[session_id]['active'],
            'source': 'live'
        })
    
    if db_session_id:
        try:
            from utils.database import get_session_behavior_analytics
            analytics_data = get_session_behavior_analytics(db_session_id)
            if analytics_data:
                return jsonify({
                    'status': 'success',
                    'db_session_id': db_session_id,
                    'analytics': analytics_data,
                    'is_active': False,
                    'source': 'historical'
                })
        except Exception as e:
            print(f"[ERROR] Failed to get analytics for session {db_session_id}: {e}")
            import traceback
            traceback.print_exc()
    
    return jsonify({
        'status': 'success',
        'total_sessions': get_total_sessions(),
        'recent_sessions': get_recent_sessions(5)
    })

@app.route('/get_session_status', methods=['GET'])
def get_session_status():
    global current_session_id
    if current_session_id and current_session_id in monitoring_sessions:
        session = monitoring_sessions[current_session_id]
        return jsonify({
            'status': 'active',
            'session_id': current_session_id,
            'db_session_id': session.get('db_session_id'),
            'frame_count': session['frame_count'],
            'is_active': session['active']
        })
    return jsonify({'status': 'inactive'})

@app.route('/get_session_details', methods=['GET'])
def get_session_details():
    db_session_id = request.args.get('db_session_id')
    if db_session_id:
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Check if db_session_id is a database ID (integer) or UUID (string)
            try:
                session_db_id = int(db_session_id)
                # It's a database ID, query by id column
                cursor.execute('''
                    SELECT session_id, session_name, classroom_name, video_source,
                           start_time, end_time, status, average_fps, total_frames
                    FROM sessions
                    WHERE id = ?
                ''', (session_db_id,))
                print(f"[DEBUG] Querying session by database ID: {session_db_id}")
            except (ValueError, TypeError):
                # It's a UUID, query by session_id column
                cursor.execute('''
                    SELECT session_id, session_name, classroom_name, video_source,
                           start_time, end_time, status, average_fps, total_frames
                    FROM sessions
                    WHERE session_id = ?
                ''', (db_session_id,))
                print(f"[DEBUG] Querying session by UUID: {db_session_id}")
            
            result = cursor.fetchone()
            conn.close()
            
            if result:
                session_details = {
                    'session_id': result[0],
                    'session_name': result[1],
                    'classroom_name': result[2],
                    'video_source': result[3],
                    'start_time': result[4],
                    'end_time': result[5],
                    'status': result[6],
                    'average_fps': result[7],
                    'total_frames': result[8]
                }
                return jsonify({'status': 'success', 'session_details': session_details})
        except Exception as e:
            print(f"[ERROR] Failed to get session details: {e}")
            import traceback
            traceback.print_exc()
    
    return jsonify({'status': 'error', 'message': 'Session not found'}), 404

@app.route('/get_recent_sessions', methods=['GET'])
def get_recent_sessions_route():
    try:
        limit = request.args.get('limit', 10, type=int)
        sessions = get_recent_sessions(limit)
        return jsonify({'status': 'success', 'sessions': sessions})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/reset_database', methods=['POST'])
def reset_database_endpoint():
    try:
        if not app.debug: return jsonify({'status': 'error'}), 403
        reset_database()
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ==================== LIVE FEED ROUTES ====================

@app.route('/api/test_videos')
def get_test_videos():
    """Get list of test videos"""
    try:
        test_folder = 'data/test_samples'
        if not os.path.exists(test_folder):
            return jsonify({'videos': []})
        
        videos = sorted([
            f for f in os.listdir(test_folder)
            if f.endswith(('.mp4', '.avi', '.mov', '.mkv'))
        ])
        
        return jsonify({'videos': videos})
    except Exception as e:
        return jsonify({'videos': [], 'error': str(e)})

@app.route('/api/get_available_cameras', methods=['GET'])
def get_available_cameras():
    """Get list of available camera devices"""
    try:
        available_cameras = []
        
        # Try to open cameras from 0 to 10
        for camera_id in range(10):
            try:
                cap = cv2.VideoCapture(camera_id)
                if cap.isOpened():
                    # Get camera properties
                    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    fps = int(cap.get(cv2.CAP_PROP_FPS))
                    
                    camera_info = {
                        'id': camera_id,
                        'name': f'Camera {camera_id}',
                        'resolution': f'{width}x{height}',
                        'fps': fps if fps > 0 else 'Unknown'
                    }
                    available_cameras.append(camera_info)
                    cap.release()
            except Exception as e:
                print(f"Error checking camera {camera_id}: {e}")
                continue
        
        if not available_cameras:
            return jsonify({
                'success': False,
                'message': f'No cameras found. {MAC_CAMERA_HINT}' if IS_MAC else 'No cameras found',
                'cameras': []
            })
        
        return jsonify({
            'success': True,
            'message': f'Found {len(available_cameras)} camera(s)',
            'cameras': available_cameras
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error detecting cameras: {str(e)}',
            'cameras': []
        })

@app.route('/api/verify_camera', methods=['POST'])
def verify_camera():
    """Verify camera connection"""
    try:
        data = request.get_json()
        connection_type = data.get('connection_type', 'usb')
        camera_id = data.get('camera_id', 0)
        camera_ip = data.get('camera_ip')
        
        print(f"Verifying camera {connection_type} connection...")
        
        try:
            engine = CameraInferenceEngine(
                connection_type=connection_type,
                camera_id=camera_id,
                camera_ip=camera_ip
            )
            
            if not engine.is_initialized:
                return jsonify({
                    'success': False,
                    'message': f'Engine initialization failed: {engine.initialization_error}'
                })
            
            success, message = engine.connect()
            
            if success:
                engine.disconnect()
                return jsonify({
                    'success': True,
                    'message': message
                })
            else:
                return jsonify({
                    'success': False,
                    'message': message
                })
        except Exception as e:
            return jsonify({
                'success': False,
                'message': f'Camera verification error: {str(e)}'
            })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Server error: {str(e)}'
        })

# ==================== FACE RECOGNITION & ATTENDANCE ROUTES ====================

@app.route('/api/register_face', methods=['POST'])
@login_required
def register_face():
    """Register a student's face for attendance"""
    if session.get('role') != 'admin':
        log_authorization_failure('register_face', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can register faces'}), 403
    
    try:
        student_name = request.form.get('student_name')
        roll_number = request.form.get('roll_number')
        
        if not student_name or not roll_number:
            return jsonify({'success': False, 'message': 'Student name and roll number required'}), 400
        
        if 'face_image' not in request.files:
            return jsonify({'success': False, 'message': 'No image provided'}), 400
        
        file = request.files['face_image']
        
        if file.filename == '':
            return jsonify({'success': False, 'message': 'No file selected'}), 400
        
        # Read image
        file_bytes = np.frombuffer(file.read(), np.uint8)
        image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        
        if image is None:
            return jsonify({'success': False, 'message': 'Invalid image file'}), 400
        
        # Register face
        face_system = get_face_recognition_system()
        success, message = face_system.register_face(student_name, roll_number, image)
        
        return jsonify({'success': success, 'message': message})
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/mark_attendance', methods=['POST'])
@login_required
def mark_attendance():
    """Mark attendance for current frame with unknown face detection"""
    if session.get('role') != 'admin':
        log_authorization_failure('mark_attendance', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can mark attendance'}), 403
    
    try:
        data = request.get_json()
        session_id = data.get('session_id')
        classroom_id = data.get('classroom_id')
        
        print(f"[DEBUG] Attendance request for session: {session_id}, classroom: {classroom_id}")
        
        if not session_id or session_id not in live_feed_sessions:
            return jsonify({'success': False, 'message': 'Invalid or inactive session'}), 400
        
        if not classroom_id:
            return jsonify({'success': False, 'message': 'Classroom ID required'}), 400
        
        # Get current frame from session
        live_session = live_feed_sessions[session_id]
        engine = live_session['engine']
        
        if not hasattr(engine, 'latest_frame') or engine.latest_frame is None:
            return jsonify({'success': False, 'message': 'No frame available. Please wait for video to start.'}), 400
        
        # Get the frame
        frame = engine.latest_frame
        
        # Initialize face recognition system
        face_system = get_face_recognition_system()
        
        # Ensure known faces are loaded
        face_system.load_known_faces()
        
        print(f"[DEBUG] Face system has {len(face_system.known_face_features)} known faces loaded")
        
        # Get classroom students
        from utils.database import get_classroom_students
        classroom_students = get_classroom_students(classroom_id)
        
        if not classroom_students:
            return jsonify({'success': False, 'message': 'No students in classroom'}), 400
        
        print(f"[DEBUG] Classroom has {len(classroom_students)} students")
        
        # Detect all faces in frame
        faces = face_system.detect_faces(frame)
        
        print(f"[DEBUG] Detected {len(faces)} faces in frame")
        
        recognized_students = []
        unknown_faces = []
        
        for face in faces:
            x1, y1, x2, y2 = face['bbox']
            face_img = frame[y1:y2, x1:x2]
            
            # Validate face image
            if face_img.size == 0:
                print("[WARNING] Empty face image, skipping")
                continue
            
            # Extract features
            features = face_system.extract_face_features(face_img)
            
            # Try to match with classroom students
            best_match = None
            best_distance = float('inf')
            
            for student in classroom_students:
                # Get student's face encoding
                student_id = student['id']
                student_encoding = face_system.get_student_encoding(student_id)
                
                if student_encoding is not None:
                    # Calculate cosine similarity (better for HOG features)
                    # Normalize features
                    features_norm = features / (np.linalg.norm(features) + 1e-6)
                    encoding_norm = student_encoding / (np.linalg.norm(student_encoding) + 1e-6)
                    
                    # Cosine similarity
                    similarity = np.dot(features_norm, encoding_norm)
                    distance = 1.0 - similarity
                    
                    print(f"[DEBUG] Student {student['student_name']}: distance={distance:.4f}, similarity={similarity:.4f}")
                    
                    # VERY STRICT threshold for better accuracy (0.20 distance = 80% similarity)
                    # This prevents false positives where unknown persons are identified as students
                    # Only accept matches with high confidence
                    if distance < best_distance and distance < 0.20:
                        best_distance = distance
                        best_match = student
            
            if best_match:
                # Recognized student
                confidence = float(1.0 - (best_distance / 0.20))
                print(f"[INFO] Recognized: {best_match['student_name']} with confidence {confidence:.2f} (distance: {best_distance:.4f})")
                recognized_students.append({
                    'id': int(best_match['id']),
                    'name': best_match['student_name'],
                    'roll_number': best_match['roll_number'],
                    'confidence': confidence
                })
                
                # Mark as present in database
                from utils.database import mark_student_present
                mark_student_present(session_id, best_match['id'], confidence)
            else:
                # Unknown face - crop and encode as base64
                print(f"[INFO] Unknown face detected (best distance: {best_distance:.4f})")
                face_crop = frame[y1:y2, x1:x2]
                _, buffer = cv2.imencode('.jpg', face_crop)
                face_base64 = base64.b64encode(buffer).decode('utf-8')
                
                unknown_faces.append({
                    'image': face_base64,
                    'bbox': [int(x1), int(y1), int(x2), int(y2)]
                })
        
        return jsonify({
            'success': True,
            'message': f'Attendance marked. Recognized {len(recognized_students)} student(s).',
            'recognized_students': recognized_students,
            'unknown_faces': unknown_faces
        })
        
    except Exception as e:
        print(f"[ERROR] Error in mark_attendance endpoint: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/session_attendance/<session_id>')
@login_required
def get_session_attendance(session_id):
    """Get attendance records for a session"""
    try:
        attendance = get_attendance_by_session(session_id)
        return jsonify({'success': True, 'attendance': attendance})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/student_attendance/<int:student_id>')
@login_required
def get_student_attendance(student_id):
    """Get attendance history for a student"""
    try:
        attendance = get_student_attendance_history(student_id)
        return jsonify({'success': True, 'attendance': attendance})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ==================== STUDENT API ROUTES ====================

@app.route('/api/student/attendance_history/<int:student_id>')
@login_required
def get_student_attendance_history_route(student_id):
    """
    Get attendance history for a specific student.
    Students can only access their own data, admins can access all.
    """
    try:
        # Authorization check: verify student is accessing their own data or user is admin
        user_role = session.get('role')
        
        if user_role == 'admin':
            # Admins can access any student's data
            pass
        elif user_role == 'student':
            # Students can only access their own data
            # For students, we need to verify the student_id matches their account
            # Since face_students.id may not directly map to students.id,
            # we'll check if the student_name or roll_number matches
            face_student = get_face_student_by_id(student_id)
            if not face_student:
                log_authorization_failure('get_student_attendance_history', 'student_owner', user_role, session.get('user_id'))
                return jsonify({'error': 'Forbidden - Access denied'}), 403
            
            # For now, allow access if logged in as student
            # A more robust implementation would link face_students to students table
        else:
            log_authorization_failure('get_student_attendance_history', 'admin_or_student', user_role, session.get('user_id'))
            return jsonify({'error': 'Forbidden - Access denied'}), 403
        
        # Get attendance history from database
        attendance = get_student_attendance_history(student_id)
        
        # Return JSON response with attendance history
        return jsonify(attendance if attendance else []), 200
        
    except Exception as e:
        app.logger.error(f"Error getting attendance history for student {student_id}: {str(e)}")
        return jsonify({'error': 'Failed to retrieve attendance history', 'message': str(e)}), 500

@app.route('/api/student/behavior_analytics/<int:student_id>')
@login_required
def get_student_behavior_analytics_route(student_id):
    """
    Get behavior analytics for a specific student.
    Students can only access their own data, admins can access all.
    """
    try:
        # Authorization check: verify student is accessing their own data or user is admin
        user_role = session.get('role')
        
        if user_role == 'admin':
            # Admins can access any student's data
            pass
        elif user_role == 'student':
            # Students can only access their own data
            face_student = get_face_student_by_id(student_id)
            if not face_student:
                log_authorization_failure('get_student_behavior_analytics', 'student_owner', user_role, session.get('user_id'))
                return jsonify({'error': 'Forbidden - Access denied'}), 403
        else:
            log_authorization_failure('get_student_behavior_analytics', 'admin_or_student', user_role, session.get('user_id'))
            return jsonify({'error': 'Forbidden - Access denied'}), 403
        
        # Get behavior analytics from database
        analytics = get_student_analytics(student_id)
        summary = get_behavior_summary(student_id)
        
        # Calculate behavior summary statistics
        behavior_counts = {}
        total_detections = 0
        total_confidence = 0.0
        
        if analytics:
            for record in analytics:
                behavior = record.get('behavior', 'Unknown')
                confidence = record.get('confidence', 0.0)
                
                if behavior not in behavior_counts:
                    behavior_counts[behavior] = 0
                behavior_counts[behavior] += 1
                total_detections += 1
                total_confidence += confidence
        
        avg_confidence = total_confidence / total_detections if total_detections > 0 else 0.0
        
        # Get total sessions (count unique sessions from analytics)
        sessions = set()
        if analytics:
            for record in analytics:
                if 'session_id' in record:
                    sessions.add(record['session_id'])
        
        # Return JSON response with behavior analytics
        return jsonify({
            'student_id': student_id,
            'total_sessions': len(sessions),
            'total_detections': total_detections,
            'behaviors': behavior_counts,
            'avg_confidence': round(avg_confidence, 2),
            'analytics': analytics if analytics else [],
            'summary': summary if summary else []
        }), 200
        
    except Exception as e:
        app.logger.error(f"Error getting behavior analytics for student {student_id}: {str(e)}")
        return jsonify({'error': 'Failed to retrieve behavior analytics', 'message': str(e)}), 500

@app.route('/api/student/profile/<int:student_id>')
@login_required
def get_student_profile_route(student_id):
    """
    Get profile information for a specific student.
    Students can only access their own data, admins can access all.
    """
    try:
        # Authorization check: verify student is accessing their own data or user is admin
        user_role = session.get('role')
        
        if user_role == 'admin':
            # Admins can access any student's data
            pass
        elif user_role == 'student':
            # Students can only access their own data
            face_student = get_face_student_by_id(student_id)
            if not face_student:
                return jsonify({'error': 'Forbidden - Access denied'}), 403
        else:
            return jsonify({'error': 'Forbidden - Access denied'}), 403
        
        # Get student information from face_students table
        face_student = get_face_student_by_id(student_id)
        
        if not face_student:
            return jsonify({'error': 'Student not found'}), 404
        
        # Get additional information from students table if available
        # Note: face_students and students tables may not be directly linked
        # We'll return the face_student data as the profile
        
        profile_data = {
            'id': face_student.get('id'),
            'name': face_student.get('student_name'),
            'roll_number': face_student.get('roll_number'),
            'face_registered': True,  # If we found the face_student, face is registered
            'photo_path': face_student.get('photo_path')
        }
        
        # Return JSON response with profile data
        return jsonify(profile_data), 200
        
    except Exception as e:
        app.logger.error(f"Error getting profile for student {student_id}: {str(e)}")
        return jsonify({'error': 'Failed to retrieve profile', 'message': str(e)}), 500

@app.route('/api/registered_faces')
@login_required
def get_registered_faces():
    """Get list of students with registered faces"""
    try:
        face_system = get_face_recognition_system()
        students = face_system.get_all_registered_students()
        return jsonify({'success': True, 'students': students})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/delete_face/<int:student_id>', methods=['POST'])
@login_required
def delete_face(student_id):
    """Delete face encoding for a student"""
    if session.get('role') != 'admin':
        log_authorization_failure('delete_face', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can delete faces'}), 403
    
    try:
        face_system = get_face_recognition_system()
        success, message = face_system.delete_face_encoding(student_id)
        return jsonify({'success': success, 'message': message})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/update_face_student/<int:student_id>', methods=['POST'])
@login_required
def update_face_student(student_id):
    """Update face student information"""
    if session.get('role') != 'admin':
        log_authorization_failure('update_face_student', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can update students'}), 403
    
    try:
        from utils.database import update_face_student as db_update_face_student
        
        student_name = request.form.get('student_name')
        roll_number = request.form.get('roll_number')
        
        if not student_name or not roll_number:
            return jsonify({'success': False, 'message': 'Student name and roll number required'}), 400
        
        # Check if new image provided
        face_encoding_blob = None
        if 'face_image' in request.files and request.files['face_image'].filename != '':
            file = request.files['face_image']
            file_bytes = np.frombuffer(file.read(), np.uint8)
            image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
            
            if image is None:
                return jsonify({'success': False, 'message': 'Invalid image file'}), 400
            
            # Extract face features
            face_system = get_face_recognition_system()
            faces = face_system.detect_faces(image)
            
            if len(faces) == 0:
                return jsonify({'success': False, 'message': 'No face detected in image'}), 400
            
            if len(faces) > 1:
                return jsonify({'success': False, 'message': 'Multiple faces detected'}), 400
            
            x1, y1, x2, y2 = faces[0]['bbox']
            face_img = image[y1:y2, x1:x2]
            features = face_system.extract_face_features(face_img)
            
            import pickle
            face_encoding_blob = pickle.dumps(features)
        
        success, message = db_update_face_student(student_id, student_name, roll_number, face_encoding_blob)
        
        if success:
            # Reload face system
            face_system = get_face_recognition_system()
            face_system.load_known_faces()
        
        return jsonify({'success': success, 'message': message})
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/get_face_student/<int:student_id>')
@login_required
def get_face_student(student_id):
    """Get face student details"""
    try:
        from utils.database import get_face_student_by_id
        student = get_face_student_by_id(student_id)
        
        if student:
            return jsonify({'success': True, 'student': student})
        else:
            return jsonify({'success': False, 'message': 'Student not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/classroom')
@login_required
def classroom():
    """Classroom management page"""
    if session.get('role') != 'admin':
        return redirect(url_for('index'))
    return render_template('classroom.html')

@app.route('/api/classrooms', methods=['GET', 'POST'])
@login_required
def manage_classrooms():
    """Get all classrooms or create a new one"""
    if session.get('role') != 'admin':
        log_authorization_failure('manage_classrooms', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can manage classrooms'}), 403
    
    if request.method == 'GET':
        try:
            from utils.database import get_all_classrooms
            classrooms = get_all_classrooms()
            return jsonify({'success': True, 'classrooms': classrooms})
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500
    
    elif request.method == 'POST':
        try:
            from utils.database import create_classroom
            
            data = request.get_json()
            classroom_name = data.get('classroom_name')
            description = data.get('description')
            
            if not classroom_name:
                return jsonify({'success': False, 'message': 'Classroom name is required'}), 400
            
            success, classroom_id, message = create_classroom(classroom_name, description)
            
            if success:
                return jsonify({'success': True, 'classroom_id': classroom_id, 'message': message})
            else:
                return jsonify({'success': False, 'message': message}), 400
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/classrooms/<int:classroom_id>', methods=['GET', 'PUT', 'DELETE'])
@login_required
def manage_classroom(classroom_id):
    """Get, update, or delete a specific classroom"""
    if session.get('role') != 'admin':
        log_authorization_failure('manage_classroom', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can manage classrooms'}), 403
    
    if request.method == 'GET':
        try:
            from utils.database import get_classroom_by_id
            classroom = get_classroom_by_id(classroom_id)
            
            if classroom:
                return jsonify({'success': True, 'classroom': classroom})
            else:
                return jsonify({'success': False, 'message': 'Classroom not found'}), 404
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500
    
    elif request.method == 'PUT':
        try:
            from utils.database import update_classroom
            
            data = request.get_json()
            classroom_name = data.get('classroom_name')
            description = data.get('description')
            
            if not classroom_name:
                return jsonify({'success': False, 'message': 'Classroom name is required'}), 400
            
            success, message = update_classroom(classroom_id, classroom_name, description)
            
            if success:
                return jsonify({'success': True, 'message': message})
            else:
                return jsonify({'success': False, 'message': message}), 400
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500
    
    elif request.method == 'DELETE':
        try:
            from utils.database import delete_classroom
            
            success, message = delete_classroom(classroom_id)
            
            if success:
                return jsonify({'success': True, 'message': message})
            else:
                return jsonify({'success': False, 'message': message}), 500
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/classrooms/<int:classroom_id>/students', methods=['GET'])
@login_required
def get_classroom_students_route(classroom_id):
    """Get all students in a classroom"""
    if session.get('role') != 'admin':
        log_authorization_failure('get_classroom_students', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can view classroom students'}), 403
    
    try:
        from utils.database import get_classroom_students
        students = get_classroom_students(classroom_id)
        return jsonify({'success': True, 'students': students})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/classrooms/<int:classroom_id>/share', methods=['POST'])
@login_required
def generate_share_code(classroom_id):
    """Generate or get share code for a classroom (admin only)"""
    if session.get('role') != 'admin':
        log_authorization_failure('generate_share_code', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can generate share codes'}), 403
    
    try:
        # Check if share code already exists
        existing_code = get_classroom_share_code(classroom_id)
        if existing_code:
            return jsonify({'success': True, 'share_code': existing_code, 'message': 'Share code already exists'})
        
        # Generate new share code
        success, code = generate_classroom_share_code(classroom_id)
        if success:
            return jsonify({'success': True, 'share_code': code, 'message': 'Share code generated successfully'})
        else:
            return jsonify({'success': False, 'message': 'Failed to generate share code'}), 500
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/classrooms/find-by-code', methods=['POST'])
@login_required
def find_classroom_by_code():
    """Find classroom by share code (student access)"""
    try:
        data = request.get_json()
        share_code = data.get('share_code', '').strip().upper()
        
        if not share_code:
            return jsonify({'success': False, 'message': 'Share code is required'}), 400
        
        classroom = get_classroom_by_share_code(share_code)
        
        if classroom:
            return jsonify({'success': True, 'classroom': classroom})
        else:
            return jsonify({'success': False, 'message': 'Classroom not found. Please check the code and try again.'}), 404
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/classroom_students', methods=['POST'])
@login_required
def add_classroom_student():
    """Add a new student to a classroom"""
    if session.get('role') != 'admin':
        log_authorization_failure('add_classroom_student', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can add students'}), 403
    
    try:
        from utils.database import add_face_student, add_student_to_classroom, check_roll_number_in_classroom
        import os
        from werkzeug.utils import secure_filename
        
        classroom_id = request.form.get('classroom_id')
        student_name = request.form.get('student_name')
        roll_number = request.form.get('roll_number')
        
        if not all([classroom_id, student_name, roll_number]):
            return jsonify({'success': False, 'message': 'Missing required fields'}), 400
        
        # Check if roll number already exists in this classroom
        if check_roll_number_in_classroom(int(classroom_id), roll_number):
            return jsonify({'success': False, 'message': 'Roll number already exists in this classroom'}), 400
        
        if 'face_image' not in request.files:
            return jsonify({'success': False, 'message': 'No image provided'}), 400
        
        file = request.files['face_image']
        
        if file.filename == '':
            return jsonify({'success': False, 'message': 'No file selected'}), 400
        
        # Read image
        file_bytes = np.frombuffer(file.read(), np.uint8)
        image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        
        if image is None:
            return jsonify({'success': False, 'message': 'Invalid image file'}), 400
        
        # Save photo to disk
        upload_folder = 'static/uploads/students'
        os.makedirs(upload_folder, exist_ok=True)
        
        # Create unique filename
        filename = secure_filename(f"{roll_number}_{student_name.replace(' ', '_')}.jpg")
        photo_path = os.path.join(upload_folder, filename)
        
        # Save image
        cv2.imwrite(photo_path, image)
        
        # Make path relative for web access
        web_photo_path = f"/{photo_path.replace(os.sep, '/')}"
        
        # Detect faces and extract features
        face_system = get_face_recognition_system()
        faces = face_system.detect_faces(image)
        
        if len(faces) == 0:
            # Clean up saved photo
            if os.path.exists(photo_path):
                os.remove(photo_path)
            return jsonify({'success': False, 'message': 'No face detected in image'}), 400
        
        if len(faces) > 1:
            # Clean up saved photo
            if os.path.exists(photo_path):
                os.remove(photo_path)
            return jsonify({'success': False, 'message': 'Multiple faces detected. Please provide image with single face'}), 400
        
        # Extract face region and features
        x1, y1, x2, y2 = faces[0]['bbox']
        face_img = image[y1:y2, x1:x2]
        
        if face_img.size == 0:
            # Clean up saved photo
            if os.path.exists(photo_path):
                os.remove(photo_path)
            return jsonify({'success': False, 'message': 'Could not extract face'}), 400
        
        # Extract features
        features = face_system.extract_face_features(face_img)
        
        # Serialize for database
        import pickle
        encoding_blob = pickle.dumps(features)
        
        # Save to database with photo path
        success, result = add_face_student(student_name, roll_number, encoding_blob, web_photo_path)
        
        if not success:
            # Clean up saved photo
            if os.path.exists(photo_path):
                os.remove(photo_path)
            return jsonify({'success': False, 'message': result}), 400
        
        student_id = result
        
        # Reload known faces
        face_system.load_known_faces()
        
        # Add student to classroom
        success, message = add_student_to_classroom(int(classroom_id), student_id)
        
        if success:
            return jsonify({'success': True, 'message': 'Student added to classroom successfully', 'student_id': student_id})
        else:
            return jsonify({'success': False, 'message': message}), 400
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500
        
        if success:
            return jsonify({'success': True, 'message': 'Student added to classroom successfully', 'student_id': student_id})
        else:
            return jsonify({'success': False, 'message': message}), 400
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/classroom_students/<int:classroom_id>/<int:student_id>', methods=['DELETE'])
@login_required
def remove_classroom_student(classroom_id, student_id):
    """Remove a student from a classroom and delete their facial features"""
    if session.get('role') != 'admin':
        log_authorization_failure('remove_classroom_student', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can remove students'}), 403
    
    try:
        from utils.database import remove_student_from_classroom, delete_face_student
        
        # First remove student from classroom
        success, message = remove_student_from_classroom(classroom_id, student_id)
        
        if not success:
            return jsonify({'success': False, 'message': message}), 500
        
        # Then delete the student's facial features and record from face_students table
        delete_success = delete_face_student(student_id)
        
        if delete_success:
            # Reload face recognition system to update known faces
            face_system = get_face_recognition_system()
            face_system.load_known_faces()
            
            return jsonify({'success': True, 'message': 'Student and facial features deleted successfully'})
        else:
            return jsonify({'success': True, 'message': 'Student removed from classroom but facial features deletion failed'})
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/classrooms/<int:classroom_id>/sessions', methods=['GET'])
@login_required
def get_classroom_sessions_route(classroom_id):
    """Get all sessions for a classroom (accessible by both admin and student)"""
    try:
        from utils.database import get_classroom_sessions
        sessions = get_classroom_sessions(classroom_id)
        return jsonify({'success': True, 'sessions': sessions})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    """Delete a session and all associated data"""
    if session.get('role') != 'admin':
        log_authorization_failure('delete_session', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can delete sessions'}), 403
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Delete analytics snapshots
        cursor.execute('DELETE FROM analytics_snapshots WHERE session_id IN (SELECT id FROM sessions WHERE session_id = ?)', (session_id,))
        
        # Delete frame data
        cursor.execute('DELETE FROM frame_data WHERE session_id IN (SELECT id FROM sessions WHERE session_id = ?)', (session_id,))
        
        # Delete session attendance
        cursor.execute('DELETE FROM session_attendance WHERE session_id = ?', (session_id,))
        
        # Delete session
        cursor.execute('DELETE FROM sessions WHERE session_id = ?', (session_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Session deleted successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/sessions/<session_id>/attendance', methods=['GET'])
@login_required
def get_session_attendance_route(session_id):
    """Get attendance list for a session"""
    try:
        from utils.database import get_session_attendance_list
        attendance = get_session_attendance_list(session_id)
        
        # If None, attendance was not taken
        if attendance is None:
            return jsonify({
                'success': True, 
                'attendance': None,
                'message': 'Attendance was not marked for this session'
            })
        
        return jsonify({'success': True, 'attendance': attendance})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/delete_session/<session_id>', methods=['DELETE'])
@login_required
def delete_session_route(session_id):
    """Delete a session and all associated data"""
    if session.get('role') != 'admin':
        log_authorization_failure('delete_session', 'admin')
        return jsonify({'success': False, 'message': 'Only admins can delete sessions'}), 403
    
    try:
        from utils.database import delete_session
        success, message = delete_session(session_id)
        
        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'message': message}), 404
    except Exception as e:
        print(f"[ERROR] Error in delete_session_route: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

# ==================== LIVE DETECTION ROUTES ====================

@app.route('/start_live_detection', methods=['POST'])
def start_live_detection():
    """Start live behavior detection"""
    try:
        data = request.get_json()
        mode = data.get('mode', 'test_samples')
        source = data.get('source', 'webcam')
        video_path = data.get('video_path')
        connection_type = data.get('connection_type')
        camera_id = data.get('camera_id', 0)
        camera_ip = data.get('camera_ip')
        session_name = data.get('session_name', 'Live Session')
        classroom_id = data.get('classroom_id')
        video_source = source
        
        print(f"Starting live detection: mode={mode}, source={source}, classroom_id={classroom_id}")
        
        # Generate session ID
        session_id = f"live_{int(time.time())}"
        
        # Initialize inference engine based on source
        print(f"Initializing inference engine for source={source}")
        try:
            if source == 'webcam':
                print(f"Using EnhancedInferenceAdapter (CNN + Pose + Objects)")
                engine = EnhancedInferenceAdapter(mode=mode)
                cap, cam_error = open_local_camera(0)
                if cap is None:
                    print(f"Webcam error: {cam_error}")
                    return jsonify({'status': 'error', 'message': cam_error}), 400
            elif source == 'camera':
                print(f"Using CameraInferenceEngine for {connection_type} connection")
                engine = CameraInferenceEngine(
                    connection_type=connection_type,
                    camera_id=camera_id,
                    camera_ip=camera_ip
                )
                success, message = engine.connect()
                if not success:
                    return jsonify({'status': 'error', 'message': message}), 400
                cap = engine.cap
            else:
                print(f"Using LiveInferenceEngine (CNN only)")
                engine = LiveInferenceEngine(mode=mode)
                cap = None
            
            print(f"Engine initialized successfully")
        except Exception as e:
            print(f"Error initializing engine: {e}")
            import traceback
            traceback.print_exc()
            return jsonify({'status': 'error', 'message': f'Failed to initialize engine: {str(e)}'}), 500
        
        # Open video source if not already opened
        if cap is None:
            if source == 'test_sample' and video_path:
                video_full_path = os.path.join('data/test_samples', video_path)
                print(f"Opening test video: {video_full_path}")
                if not os.path.exists(video_full_path):
                    return jsonify({'status': 'error', 'message': f'Video file not found: {video_full_path}'}), 400
                cap = cv2.VideoCapture(video_full_path)
            else:
                return jsonify({'status': 'error', 'message': 'Invalid video source'}), 400
        
        if not cap.isOpened():
            return jsonify({'status': 'error', 'message': 'Failed to open video source'}), 400
        
        print(f"Video source opened successfully")
        
        # Store session
        live_feed_sessions[session_id] = {
            'engine': engine,
            'cap': cap,
            'mode': mode,
            'source': source,
            'connection_type': connection_type,
            'camera_id': camera_id,
            'camera_ip': camera_ip,
            'session_name': session_name,
            'classroom_id': classroom_id,
            'active': True,
            'frame_count': 0,
            'start_time': datetime.now(),
            'video_ended': False,
            'engine_type': 'enhanced' if source == 'webcam' else ('camera' if source == 'camera' else 'standard')
        }
        
        # Initialize attendance for the session if classroom is selected
        if classroom_id:
            from utils.database import initialize_session_attendance
            initialize_session_attendance(session_id, classroom_id)
            print(f"Initialized attendance for classroom {classroom_id}")
        
        # Start processing thread
        print(f"Starting processing thread for session {session_id}")
        processing_thread = threading.Thread(
            target=process_live_feed,
            args=(session_id,),
            name=f"live_feed_{session_id}"
        )
        processing_thread.daemon = True
        processing_thread.start()
        
        live_feed_sessions[session_id]['thread'] = processing_thread
        
        if source == 'webcam':
            engine_type_msg = "Enhanced (Pose + Objects)"
        elif source == 'camera':
            engine_type_msg = f"Camera ({connection_type.upper()})"
        else:
            engine_type_msg = "Standard (CNN)"
        
        print(f"Live detection started successfully for session {session_id} using {engine_type_msg}")
        
        return jsonify({
            'status': 'started',
            'session_id': session_id,
            'message': f'Live detection started with {engine_type_msg}',
            'engine_type': 'enhanced' if source == 'webcam' else ('camera' if source == 'camera' else 'standard')
        })
    
    except Exception as e:
        print(f"Error in start_live_detection: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/stop_live_detection', methods=['POST'])
def stop_live_detection():
    """Stop live behavior detection"""
    try:
        data = request.get_json()
        session_id = data.get('session_id')
        
        if session_id not in live_feed_sessions:
            return jsonify({'status': 'error', 'message': 'Session not found'}), 404
        
        session_data = live_feed_sessions[session_id]
        session_data['active'] = False
        
        # Save analytics to database
        engine = session_data['engine']
        analytics = engine.get_analytics()
        
        # Get session details
        classroom_id = session_data.get('classroom_id')
        session_name = session_data.get('session_name', 'Unnamed Session')
        start_time = session_data.get('start_time')
        end_time = datetime.now()
        video_source = session_data.get('source', 'unknown')
        
        # Calculate session duration and average FPS
        duration = (end_time - start_time).total_seconds() if start_time else 0
        avg_fps = analytics.get('fps', 0)
        total_frames = engine.frame_count
        
        print(f"Saving analytics for session {session_id}: {analytics}")
        
        # Save to sessions table (for analytics page)
        if classroom_id:
            from utils.database import save_session_to_db
            save_session_to_db(
                session_id=session_id,
                session_name=session_name,
                classroom_id=classroom_id,
                start_time=start_time,
                end_time=end_time,
                video_source=video_source,
                status='completed',
                average_fps=avg_fps,
                total_frames=total_frames
            )
            
            # Save behavior analytics
            from utils.database import save_behavior_analytics
            from utils.analytics_engine import AnalyticsEngine
            from models.data_models import BehaviorSession, BehaviorResult, PersonBoundingBox
            
            print(f"[DEBUG] Analytics data to save: {analytics['analytics']}")
            
            # Save to behavior_analytics table (for backward compatibility)
            for behavior, behavior_data in analytics['analytics'].items():
                print(f"[DEBUG] Saving {behavior}: count={behavior_data['count']}, confidence={behavior_data['avg_confidence']}")
                result = save_behavior_analytics(
                    session_id=session_id,
                    behavior=behavior,
                    count=behavior_data['count'],
                    avg_confidence=behavior_data['avg_confidence']
                )
                print(f"[DEBUG] Save result for {behavior}: {result}")
            
            # NOTE: Analytics engine storage disabled - behavior_sessions table not initialized
            # The behavior_analytics table is sufficient for storing and retrieving analytics
            # If you need the analytics engine, initialize its database schema first
            
            print(f"Session {session_id} saved to database successfully")
            
            # Mark analytics as saved to prevent duplicate saves
            session_data['analytics_saved'] = True
        
        # Cleanup
        def cleanup():
            time.sleep(1)
            if session_id in live_feed_sessions:
                session_info = live_feed_sessions[session_id]
                
                # Disconnect based on source type
                if session_info['source'] == 'camera':
                    try:
                        engine.disconnect()
                        print(f"Camera disconnected")
                    except Exception as e:
                        print(f"Error disconnecting camera: {e}")
                else:
                    # Release video capture for other sources
                    if 'cap' in session_info and session_info['cap'] is not None:
                        session_info['cap'].release()
                
                del live_feed_sessions[session_id]
                print(f"Session {session_id} cleaned up")
        
        cleanup_thread = threading.Thread(target=cleanup)
        cleanup_thread.daemon = True
        cleanup_thread.start()
        
        return jsonify({
            'status': 'stopped',
            'session_id': session_id,
            'message': 'Live detection stopped and analytics saved'
        })
    
    except Exception as e:
        print(f"Error stopping live detection: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/get_live_frame')
def get_live_frame():
    """Get current frame from live detection"""
    try:
        session_id = request.args.get('session_id')
        
        if session_id not in live_feed_sessions:
            return jsonify({'error': 'Session not found'}), 404
        
        session = live_feed_sessions[session_id]
        engine = session['engine']
        
        # Check if video has ended
        video_ended = session.get('video_ended', False)
        
        # If video ended, don't return any frame
        if video_ended:
            return jsonify({
                'frame': None,
                'total_people': 0,
                'frame_count': engine.frame_count,
                'avg_confidence': 0,
                'fps': 0,
                'video_ended': True
            })
        
        # Get latest frame and predictions
        if hasattr(engine, 'latest_display_frame') and engine.latest_display_frame is not None:
            try:
                frame_b64 = engine.get_frame_as_base64(engine.latest_display_frame)
            except Exception as e:
                print(f"Error encoding frame: {e}")
                frame_b64 = None
            
            if frame_b64:
                analytics = engine.get_analytics()
                
                return jsonify({
                    'frame': frame_b64,
                    'total_people': len(engine.person_predictions),
                    'frame_count': engine.frame_count,
                    'avg_confidence': analytics['avg_confidence'],
                    'fps': analytics['fps'],
                    'video_ended': video_ended
                })
        
        # Return a placeholder frame while waiting for first frame
        placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(placeholder, "Initializing...", (150, 240),
                   cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 2)
        frame_b64 = engine.get_frame_as_base64(placeholder)
        
        return jsonify({
            'frame': frame_b64,
            'total_people': 0,
            'frame_count': engine.frame_count,
            'avg_confidence': 0,
            'fps': 0,
            'video_ended': video_ended
        })
    
    except Exception as e:
        print(f"Error in get_live_frame: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/get_live_analytics')
def get_live_analytics():
    """Get analytics from live detection"""
    try:
        session_id = request.args.get('session_id')
        
        if session_id not in live_feed_sessions:
            return jsonify({'error': 'Session not found'}), 404
        
        session = live_feed_sessions[session_id]
        engine = session['engine']
        
        analytics_data = engine.get_analytics()
        
        return jsonify({
            'analytics': analytics_data['analytics'],
            'total_people': analytics_data['total_people'],
            'frame_count': analytics_data['frame_count'],
            'fps': analytics_data['fps']
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def process_live_feed(session_id):
    """Process live feed in background thread"""
    if session_id not in live_feed_sessions:
        print(f"Session {session_id} not found in live_feed_sessions")
        return
    
    session = live_feed_sessions[session_id]
    engine = session['engine']
    cap = session['cap']
    
    print(f"Starting process_live_feed for session {session_id}")
    
    try:
        frame_count = 0
        while session['active'] and cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                # Video ended
                print(f"Video ended for session {session_id}")
                session['video_ended'] = True
                session['active'] = False
                break
            
            frame_count += 1
            
            try:
                # Process frame
                predictions = engine.process_frame(frame)
                
                # Draw predictions
                display_frame = engine.draw_predictions(frame, predictions)
                
                # Store both original and display frames
                engine.latest_frame = frame.copy()  # Store original frame for face recognition
                engine.latest_display_frame = display_frame
                
                session['frame_count'] = frame_count
                
                if frame_count % 30 == 0:
                    print(f"Session {session_id}: Processed {frame_count} frames")
                
            except Exception as e:
                print(f"Error processing frame in session {session_id}: {e}")
                import traceback
                traceback.print_exc()
                continue
            
            # Small delay to prevent CPU overload
            time.sleep(0.01)
    
    except Exception as e:
        print(f"Error in process_live_feed for session {session_id}: {e}")
        import traceback
        traceback.print_exc()
        session['active'] = False
    
    finally:
        # Save analytics to database when video ends (only if not already saved by stop button)
        try:
            if session_id in live_feed_sessions:
                session = live_feed_sessions[session_id]
                
                # Check if analytics were already saved (by stop button)
                if session.get('analytics_saved', False):
                    print(f"Analytics already saved for session {session_id}, skipping")
                    cap.release()
                    print(f"process_live_feed ended for session {session_id}")
                    return
                
                engine = session['engine']
                analytics = engine.get_analytics()
                
                print(f"Video ended - Saving analytics for session {session_id}: {analytics}")
                
                # Get session details
                classroom_id = session.get('classroom_id')
                session_name = session.get('session_name', 'Unnamed Session')
                start_time = session.get('start_time')
                end_time = datetime.now()
                video_source = session.get('source', 'unknown')
                
                # Calculate session duration and average FPS
                avg_fps = analytics.get('fps', 0)
                total_frames = engine.frame_count
                
                # Save to sessions table (for analytics page) if classroom is selected
                if classroom_id:
                    from utils.database import save_session_to_db, save_behavior_analytics
                    
                    print(f"Saving session {session_id} to database")
                    save_session_to_db(
                        session_id=session_id,
                        session_name=session_name,
                        classroom_id=classroom_id,
                        start_time=start_time,
                        end_time=end_time,
                        video_source=video_source,
                        status='completed',
                        average_fps=avg_fps,
                        total_frames=total_frames
                    )
                    
                    # Save behavior analytics to behavior_analytics table
                    print(f"Saving behavior analytics for session {session_id}")
                    print(f"[DEBUG] Analytics data: {analytics['analytics']}")
                    for behavior, behavior_data in analytics['analytics'].items():
                        print(f"[DEBUG] Saving {behavior}: count={behavior_data['count']}, confidence={behavior_data['avg_confidence']}")
                        result = save_behavior_analytics(
                            session_id=session_id,
                            behavior=behavior,
                            count=behavior_data['count'],
                            avg_confidence=behavior_data['avg_confidence']
                        )
                        print(f"[DEBUG] Save result for {behavior}: {result}")
                    
                    print(f"Session {session_id} saved to database successfully")
                    
                    # Mark as saved
                    session['analytics_saved'] = True
                
                # Also save to live_detections table for live feed history
                for behavior, data in analytics['analytics'].items():
                    if data['count'] > 0:
                        save_live_detection(
                            session_id=session_id,
                            behavior=behavior,
                            count=data['count'],
                            avg_confidence=data['avg_confidence']
                        )
        except Exception as e:
            print(f"Error saving analytics for session {session_id}: {e}")
            import traceback
            traceback.print_exc()
        
        cap.release()
        print(f"process_live_feed ended for session {session_id}")

@app.route('/api/live_sessions')
@login_required
def api_live_sessions():
    """Get all live detection sessions"""
    try:
        limit = request.args.get('limit', 10, type=int)
        sessions = get_live_sessions(limit)
        return jsonify({'status': 'success', 'sessions': sessions})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/check_live_session/<session_id>')
def api_check_live_session(session_id):
    """Check if a live session exists and its status"""
    try:
        if session_id in live_feed_sessions:
            session = live_feed_sessions[session_id]
            engine = session['engine']
            return jsonify({
                'status': 'success',
                'session_exists': True,
                'active': session['active'],
                'frame_count': session['frame_count'],
                'has_latest_frame': engine.latest_frame is not None,
                'engine_frame_count': engine.frame_count,
                'person_predictions': len(engine.person_predictions)
            })
        else:
            return jsonify({
                'status': 'success',
                'session_exists': False
            })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/live_session_analytics/<session_id>')
@login_required
def api_live_session_analytics(session_id):
    """Get analytics for a live session"""
    try:
        analytics = get_live_session_analytics(session_id)
        return jsonify({'status': 'success', 'analytics': analytics})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/delete_live_session/<session_id>', methods=['POST'])
@login_required
def api_delete_live_session(session_id):
    """Delete a live detection session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Delete detections first (foreign key constraint)
        cursor.execute('DELETE FROM live_detections WHERE session_id = ?', (session_id,))
        
        # Delete session
        cursor.execute('DELETE FROM live_sessions WHERE session_id = ?', (session_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'status': 'success', 'message': 'Session deleted'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@socketio.on('connect')
def handle_connect():
    print(f"Client connected: {request.sid}")

@socketio.on('request_analytics')
def handle_analytics_request(data):
    session_id = data.get('session_id')
    if session_id in monitoring_sessions:
        detections = monitoring_sessions[session_id].get('detections', [])
        emit('analytics_update', {
            'session_id': session_id,
            'analytics': generate_analytics(detections)
        })

@socketio.on('get_session_history')
def handle_session_history_request(data):
    session_id = data.get('session_id')
    if session_id in monitoring_sessions:
        history = monitoring_sessions[session_id].get('analytics_history', [])
        emit('session_history', {
            'session_id': session_id,
            'history': history[-50:],
            'count': len(history)
        })

# ==================== BEHAVIOR ANALYTICS API ROUTES ====================
# NOTE: These endpoints are disabled because they require behavior_sessions table
# which is not initialized. Use the analytics page with behavior_analytics table instead.

@app.route('/api/behavior_sessions', methods=['GET'])
@login_required
def get_behavior_sessions():
    """Get all behavior detection sessions with optional filters - DISABLED"""
    if session.get('role') != 'admin':
        log_authorization_failure('get_behavior_sessions', 'admin')
        return jsonify({'error': 'Only admins can access behavior analytics'}), 403
    
    # Return message indicating this endpoint is disabled
    return jsonify({
        'status': 'disabled',
        'message': 'This endpoint requires behavior_sessions table which is not initialized. Please use the analytics page to view session data.',
        'sessions': [],
        'count': 0
    }), 200

@app.route('/api/behavior_sessions/<session_id>', methods=['GET'])
@login_required
def get_behavior_session_details(session_id):
    """Get detailed information for a specific behavior session - DISABLED"""
    if session.get('role') != 'admin':
        log_authorization_failure('get_behavior_session_details', 'admin')
        return jsonify({'error': 'Only admins can access behavior analytics'}), 403

    # Return message indicating this endpoint is disabled
    return jsonify({
        'status': 'disabled',
        'message': 'This endpoint requires behavior_sessions table which is not initialized. Please use the analytics page to view session details.',
        'session': None
    }), 200


@app.route('/api/behavior_sessions/<session_id>', methods=['DELETE'])
@login_required
def delete_behavior_session(session_id):
    """Delete a specific behavior session"""
    if session.get('role') != 'admin':
        log_authorization_failure('delete_behavior_session', 'admin')
        return jsonify({'error': 'Only admins can delete behavior sessions'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        
        engine = AnalyticsEngine()
        deleted_count = engine.delete_behavior_records(record_ids=[session_id])
        
        if deleted_count > 0:
            return jsonify({
                'status': 'success',
                'message': 'Session deleted successfully'
            })
        else:
            return jsonify({'error': 'Session not found or already deleted'}), 404
            
    except Exception as e:
        app.logger.error(f"Error deleting behavior session: {e}", exc_info=True)
        return jsonify({'error': 'Failed to delete session', 'message': str(e)}), 500

@app.route('/api/behavior_sessions/batch_delete', methods=['POST'])
@login_required
def batch_delete_behavior_sessions():
    """Delete multiple behavior sessions"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can delete behavior sessions'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        from datetime import datetime
        
        data = request.get_json()
        session_ids = data.get('session_ids', [])
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        
        engine = AnalyticsEngine()
        
        if session_ids:
            # Delete specific sessions
            deleted_count = engine.delete_behavior_records(record_ids=session_ids)
        elif start_date and end_date:
            # Delete by date range
            start = datetime.fromisoformat(start_date)
            end = datetime.fromisoformat(end_date)
            deleted_count = engine.delete_behavior_records(date_range=(start, end))
        else:
            return jsonify({'error': 'Must provide either session_ids or date range'}), 400
        
        if deleted_count > 0:
            return jsonify({
                'status': 'success',
                'message': f'{deleted_count} session(s) deleted successfully',
                'deleted_count': deleted_count
            })
        else:
            return jsonify({'error': 'No sessions found to delete'}), 404
            
    except Exception as e:
        app.logger.error(f"Error batch deleting behavior sessions: {e}", exc_info=True)
        return jsonify({'error': 'Failed to delete sessions', 'message': str(e)}), 500

# ==================== ATTENDANCE ANALYTICS API ROUTES ====================

@app.route('/api/attendance_records', methods=['GET'])
@login_required
def get_attendance_records():
    """Get all attendance records with optional filters"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can access attendance analytics'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        from models.data_models import AnalyticsFilter
        from datetime import datetime
        
        # Get filter parameters from query string
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        student_ids = request.args.getlist('student_id')  # Can have multiple
        min_confidence = request.args.get('min_confidence')
        
        # Build filter
        filters = AnalyticsFilter()
        
        if start_date:
            filters.start_date = datetime.fromisoformat(start_date)
        if end_date:
            filters.end_date = datetime.fromisoformat(end_date)
        if student_ids:
            filters.student_ids = student_ids
        if min_confidence:
            filters.min_confidence = float(min_confidence)
        
        # Get analytics
        engine = AnalyticsEngine()
        records = engine.get_attendance_analytics(filters)
        
        # Convert to JSON-serializable format
        records_data = []
        for r in records:
            # Convert frame capture to base64 if present
            frame_b64 = None
            if r.frame_capture:
                import base64
                frame_b64 = base64.b64encode(r.frame_capture).decode('utf-8')
            
            records_data.append({
                'record_id': r.record_id,
                'student_id': r.student_id,
                'timestamp': r.timestamp.isoformat(),
                'confidence_score': r.confidence_score,
                'frame_capture': frame_b64,
                'session_id': r.session_id
            })
        
        return jsonify({
            'status': 'success',
            'records': records_data,
            'count': len(records_data)
        })
        
    except Exception as e:
        app.logger.error(f"Error retrieving attendance records: {e}", exc_info=True)
        return jsonify({'error': 'Failed to retrieve attendance records', 'message': str(e)}), 500

@app.route('/api/attendance_records/<record_id>', methods=['GET'])
@login_required
def get_attendance_record_details(record_id):
    """Get detailed information for a specific attendance record"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can access attendance analytics'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        from models.data_models import AnalyticsFilter
        
        # Get record by ID
        engine = AnalyticsEngine()
        filters = AnalyticsFilter()
        records = engine.get_attendance_analytics(filters)
        
        # Find the specific record
        target_record = None
        for r in records:
            if r.record_id == record_id:
                target_record = r
                break
        
        if not target_record:
            return jsonify({'error': 'Record not found'}), 404
        
        # Convert frame capture to base64 if present
        frame_b64 = None
        if target_record.frame_capture:
            import base64
            frame_b64 = base64.b64encode(target_record.frame_capture).decode('utf-8')
        
        # Convert to JSON-serializable format
        record_data = {
            'record_id': target_record.record_id,
            'student_id': target_record.student_id,
            'timestamp': target_record.timestamp.isoformat(),
            'confidence_score': target_record.confidence_score,
            'frame_capture': frame_b64,
            'session_id': target_record.session_id
        }
        
        return jsonify({
            'status': 'success',
            'record': record_data
        })
        
    except Exception as e:
        app.logger.error(f"Error retrieving attendance record details: {e}", exc_info=True)
        return jsonify({'error': 'Failed to retrieve record details', 'message': str(e)}), 500

@app.route('/api/attendance_records/<record_id>', methods=['DELETE'])
@login_required
def delete_attendance_record(record_id):
    """Delete a specific attendance record"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can delete attendance records'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        
        engine = AnalyticsEngine()
        deleted_count = engine.delete_attendance_records(record_ids=[record_id])
        
        if deleted_count > 0:
            return jsonify({
                'status': 'success',
                'message': 'Record deleted successfully'
            })
        else:
            return jsonify({'error': 'Record not found or already deleted'}), 404
            
    except Exception as e:
        app.logger.error(f"Error deleting attendance record: {e}", exc_info=True)
        return jsonify({'error': 'Failed to delete record', 'message': str(e)}), 500

@app.route('/api/attendance_records/batch_delete', methods=['POST'])
@login_required
def batch_delete_attendance_records():
    """Delete multiple attendance records"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can delete attendance records'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        from datetime import datetime
        
        data = request.get_json()
        record_ids = data.get('record_ids', [])
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        student_id = data.get('student_id')
        
        engine = AnalyticsEngine()
        
        if record_ids:
            # Delete specific records
            deleted_count = engine.delete_attendance_records(record_ids=record_ids)
        elif start_date and end_date:
            # Delete by date range
            start = datetime.fromisoformat(start_date)
            end = datetime.fromisoformat(end_date)
            deleted_count = engine.delete_attendance_records(date_range=(start, end))
        elif student_id:
            # Delete by student
            deleted_count = engine.delete_attendance_records(student_id=student_id)
        else:
            return jsonify({'error': 'Must provide record_ids, date range, or student_id'}), 400
        
        if deleted_count > 0:
            return jsonify({
                'status': 'success',
                'message': f'{deleted_count} record(s) deleted successfully',
                'deleted_count': deleted_count
            })
        else:
            return jsonify({'error': 'No records found to delete'}), 404
            
    except Exception as e:
        app.logger.error(f"Error batch deleting attendance records: {e}", exc_info=True)
        return jsonify({'error': 'Failed to delete records', 'message': str(e)}), 500

# ==================== UNKNOWN PERSON DETECTIONS API ====================

@app.route('/api/unknown_detections', methods=['GET'])
@login_required
def get_unknown_detections():
    """Get all unknown person detections with optional filters"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can access unknown person detections'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        from models.data_models import AnalyticsFilter
        from datetime import datetime
        
        # Get filter parameters from query string
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        # Build filter
        filters = AnalyticsFilter()
        
        if start_date:
            filters.start_date = datetime.fromisoformat(start_date)
        if end_date:
            filters.end_date = datetime.fromisoformat(end_date)
        
        # Get detections
        engine = AnalyticsEngine()
        detections = engine.get_unknown_detections(filters)
        
        # Convert to JSON-serializable format
        detections_data = []
        for d in detections:
            # Convert frame capture to base64 if present
            frame_b64 = None
            if d.frame_capture:
                import base64
                frame_b64 = base64.b64encode(d.frame_capture).decode('utf-8')
            
            detections_data.append({
                'detection_id': d.detection_id,
                'temporary_id': d.temporary_id,
                'timestamp': d.timestamp.isoformat(),
                'consecutive_frames': d.consecutive_frames,
                'frame_capture': frame_b64
            })
        
        return jsonify({
            'status': 'success',
            'detections': detections_data,
            'count': len(detections_data)
        })
        
    except Exception as e:
        app.logger.error(f"Error retrieving unknown detections: {e}", exc_info=True)
        return jsonify({'error': 'Failed to retrieve unknown detections', 'message': str(e)}), 500

@app.route('/api/unknown_detections/<detection_id>', methods=['GET'])
@login_required
def get_unknown_detection_details(detection_id):
    """Get detailed information for a specific unknown person detection"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can access unknown person detections'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        from models.data_models import AnalyticsFilter
        
        # Get detection by ID
        engine = AnalyticsEngine()
        filters = AnalyticsFilter()
        detections = engine.get_unknown_detections(filters)
        
        # Find the specific detection
        target_detection = None
        for d in detections:
            if d.detection_id == detection_id:
                target_detection = d
                break
        
        if not target_detection:
            return jsonify({'error': 'Detection not found'}), 404
        
        # Convert frame capture to base64 if present
        frame_b64 = None
        if target_detection.frame_capture:
            import base64
            frame_b64 = base64.b64encode(target_detection.frame_capture).decode('utf-8')
        
        # Convert to JSON-serializable format
        detection_data = {
            'detection_id': target_detection.detection_id,
            'temporary_id': target_detection.temporary_id,
            'timestamp': target_detection.timestamp.isoformat(),
            'consecutive_frames': target_detection.consecutive_frames,
            'frame_capture': frame_b64
        }
        
        return jsonify({
            'status': 'success',
            'detection': detection_data
        })
        
    except Exception as e:
        app.logger.error(f"Error retrieving unknown detection details: {e}", exc_info=True)
        return jsonify({'error': 'Failed to retrieve detection details', 'message': str(e)}), 500

# ==================== REPORT GENERATION API ====================

@app.route('/api/reports/generate', methods=['POST'])
@login_required
def generate_report():
    """Generate attendance report for specified date range"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can generate reports'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        from datetime import datetime
        
        data = request.get_json()
        start_date_str = data.get('start_date')
        end_date_str = data.get('end_date')
        
        if not start_date_str or not end_date_str:
            return jsonify({'error': 'Both start_date and end_date are required'}), 400
        
        # Parse dates
        start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
        end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
        
        # Validate date range
        if start_date > end_date:
            return jsonify({'error': 'Start date must be before end date'}), 400
        
        # Generate report
        engine = AnalyticsEngine()
        report = engine.generate_attendance_report(start_date, end_date)
        
        # Convert to JSON-serializable format
        report_data = {
            'report_id': report.report_id,
            'generation_timestamp': report.generation_timestamp.isoformat(),
            'date_range': [report.date_range[0].isoformat(), report.date_range[1].isoformat()],
            'student_summaries': [
                {
                    'student_id': s.student_id,
                    'student_name': s.student_name,
                    'total_sessions': s.total_sessions,
                    'session_timestamps': [ts.isoformat() for ts in s.session_timestamps],
                    'average_confidence': s.average_confidence
                }
                for s in report.student_summaries
            ]
        }
        
        return jsonify({
            'status': 'success',
            'message': 'Report generated successfully',
            'report': report_data
        })
        
    except Exception as e:
        app.logger.error(f"Error generating report: {e}", exc_info=True)
        return jsonify({'error': 'Failed to generate report', 'message': str(e)}), 500

@app.route('/api/reports/export/csv', methods=['POST'])
@login_required
def export_report_csv():
    """Export attendance report to CSV format"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can export reports'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        from models.data_models import AttendanceReport, StudentAttendanceSummary
        from datetime import datetime
        import tempfile
        import os
        
        data = request.get_json()
        report_data = data.get('report')
        
        if not report_data:
            return jsonify({'error': 'Report data is required'}), 400
        
        # Reconstruct report object from JSON
        student_summaries = [
            StudentAttendanceSummary(
                student_id=s['student_id'],
                student_name=s['student_name'],
                total_sessions=s['total_sessions'],
                session_timestamps=[datetime.fromisoformat(ts) for ts in s['session_timestamps']],
                average_confidence=s['average_confidence']
            )
            for s in report_data['student_summaries']
        ]
        
        report = AttendanceReport(
            report_id=report_data['report_id'],
            generation_timestamp=datetime.fromisoformat(report_data['generation_timestamp']),
            date_range=(
                datetime.fromisoformat(report_data['date_range'][0]),
                datetime.fromisoformat(report_data['date_range'][1])
            ),
            student_summaries=student_summaries
        )
        
        # Create temporary file for export
        temp_dir = tempfile.gettempdir()
        temp_file = os.path.join(temp_dir, f"attendance_report_{report.report_id}.csv")
        
        # Export to CSV
        engine = AnalyticsEngine()
        success = engine.export_to_csv(report, temp_file)
        
        if not success:
            return jsonify({'error': 'Failed to export report to CSV'}), 500
        
        # Send file
        from flask import send_file
        response = send_file(
            temp_file,
            mimetype='text/csv',
            as_attachment=True,
            download_name=f"attendance_report_{datetime.now().strftime('%Y%m%d')}.csv"
        )
        
        # Clean up temp file after sending
        @response.call_on_close
        def cleanup():
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                app.logger.error(f"Error cleaning up temp file: {e}")
        
        return response
        
    except Exception as e:
        app.logger.error(f"Error exporting report to CSV: {e}", exc_info=True)
        return jsonify({'error': 'Failed to export report', 'message': str(e)}), 500

@app.route('/api/reports/export/pdf', methods=['POST'])
@login_required
def export_report_pdf():
    """Export attendance report to PDF format"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can export reports'}), 403
    
    try:
        from utils.analytics_engine import AnalyticsEngine
        from models.data_models import AttendanceReport, StudentAttendanceSummary
        from datetime import datetime
        import tempfile
        import os
        
        data = request.get_json()
        report_data = data.get('report')
        
        if not report_data:
            return jsonify({'error': 'Report data is required'}), 400
        
        # Reconstruct report object from JSON
        student_summaries = [
            StudentAttendanceSummary(
                student_id=s['student_id'],
                student_name=s['student_name'],
                total_sessions=s['total_sessions'],
                session_timestamps=[datetime.fromisoformat(ts) for ts in s['session_timestamps']],
                average_confidence=s['average_confidence']
            )
            for s in report_data['student_summaries']
        ]
        
        report = AttendanceReport(
            report_id=report_data['report_id'],
            generation_timestamp=datetime.fromisoformat(report_data['generation_timestamp']),
            date_range=(
                datetime.fromisoformat(report_data['date_range'][0]),
                datetime.fromisoformat(report_data['date_range'][1])
            ),
            student_summaries=student_summaries
        )
        
        # Create temporary file for export
        temp_dir = tempfile.gettempdir()
        temp_file = os.path.join(temp_dir, f"attendance_report_{report.report_id}.pdf")
        
        # Export to PDF
        engine = AnalyticsEngine()
        success = engine.export_to_pdf(report, temp_file)
        
        if not success:
            return jsonify({'error': 'Failed to export report to PDF'}), 500
        
        # Send file
        from flask import send_file
        response = send_file(
            temp_file,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f"attendance_report_{datetime.now().strftime('%Y%m%d')}.pdf"
        )
        
        # Clean up temp file after sending
        @response.call_on_close
        def cleanup():
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                app.logger.error(f"Error cleaning up temp file: {e}")
        
        return response
        
    except Exception as e:
        app.logger.error(f"Error exporting report to PDF: {e}", exc_info=True)
        return jsonify({'error': 'Failed to export report', 'message': str(e)}), 500

# ==================== SYSTEM CONFIGURATION API ====================

@app.route('/api/config/confidence_threshold', methods=['GET'])
@login_required
def get_confidence_threshold():
    """Get current confidence threshold configuration"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can access system configuration'}), 403
    
    try:
        from utils.enhanced_database import get_config
        
        # Get threshold from database
        threshold_str = get_config('face_recognition_threshold')
        
        if threshold_str is None:
            # Return default if not found
            threshold = 0.75
        else:
            threshold = float(threshold_str)
        
        return jsonify({
            'status': 'success',
            'threshold': threshold,
            'message': 'Configuration retrieved successfully'
        })
        
    except Exception as e:
        app.logger.error(f"Error retrieving confidence threshold: {e}", exc_info=True)
        return jsonify({'error': 'Failed to retrieve configuration', 'message': str(e)}), 500

@app.route('/api/config/confidence_threshold', methods=['PUT'])
@login_required
def update_confidence_threshold():
    """Update confidence threshold configuration"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admins can modify system configuration'}), 403
    
    try:
        from utils.enhanced_database import set_config
        
        data = request.get_json()
        threshold = data.get('threshold')
        
        if threshold is None:
            return jsonify({'error': 'Threshold value is required'}), 400
        
        # Validate threshold
        try:
            threshold = float(threshold)
        except (ValueError, TypeError):
            return jsonify({'error': 'Threshold must be a valid number'}), 400
        
        # Validate range (0.5 to 0.95)
        if threshold < 0.5 or threshold > 0.95:
            return jsonify({
                'error': 'Threshold must be between 0.5 and 0.95',
                'message': 'Invalid threshold value'
            }), 400
        
        # Save to database
        success = set_config(
            'face_recognition_threshold',
            str(threshold),
            updated_by=session.get('username', 'admin')
        )
        
        if not success:
            return jsonify({'error': 'Failed to save configuration'}), 500
        
        app.logger.info(f"Confidence threshold updated to {threshold} by {session.get('username')}")
        
        return jsonify({
            'status': 'success',
            'threshold': threshold,
            'message': 'Configuration updated successfully'
        })
        
    except Exception as e:
        app.logger.error(f"Error updating confidence threshold: {e}", exc_info=True)
        return jsonify({'error': 'Failed to update configuration', 'message': str(e)}), 500

# Global Flask Error Handlers
@app.errorhandler(404)
def handle_not_found(error):
    """Handle 404 Not Found errors"""
    app.logger.warning(f"404 Not Found: {request.url}")
    
    if request.path.startswith('/api/'):
        return jsonify({
            'error': 'Not Found',
            'message': f'The requested resource was not found: {request.path}',
            'status': 404
        }), 404
    else:
        return render_template('404.html'), 404

@app.errorhandler(500)
def handle_internal_error(error):
    """Handle 500 Internal Server errors"""
    app.logger.error(f"500 Internal Server Error: {str(error)}", exc_info=True)
    
    if request.path.startswith('/api/'):
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'An unexpected error occurred. Please try again later.',
            'status': 500
        }), 500
    else:
        return render_template('500.html'), 500

@app.errorhandler(Exception)
def handle_exception(error):
    """Handle all uncaught exceptions"""
    app.logger.error(f"Uncaught exception: {str(error)}", exc_info=True)
    
    # Don't expose internal error details to users
    if request.path.startswith('/api/'):
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'An unexpected error occurred. Please try again later.',
            'status': 500
        }), 500
    else:
        return render_template('500.html'), 500

if __name__ == '__main__':
    # macOS uses port 5000 for AirPlay Receiver, so default to 5001 there.
    # Override with the PORT environment variable on any OS.
    import sys
    default_port = 5001 if sys.platform == 'darwin' else 5000
    port = int(os.environ.get('PORT', default_port))
    socketio.run(app, debug=True, host='0.0.0.0', port=port, allow_unsafe_werkzeug=True)