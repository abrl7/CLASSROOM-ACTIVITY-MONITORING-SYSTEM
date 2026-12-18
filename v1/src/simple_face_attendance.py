"""
Simple Face Recognition Attendance System using OpenCV
No external dependencies needed (dlib-free)
Uses OpenCV's DNN face detection + simple feature matching
"""

import cv2
import numpy as np
import pickle
import os
from datetime import datetime
import sqlite3
from utils.database import DB_PATH


class SimpleFaceAttendance:
    """Simple face recognition using OpenCV only"""
    
    def __init__(self):
        """Initialize face recognition system"""
        # Load OpenCV DNN face detector
        model_file = "models/res10_300x300_ssd_iter_140000.caffemodel"
        config_file = "models/deploy.prototxt"
        
        # Download models if not exist
        if not os.path.exists(model_file):
            self._download_face_models()
        
        self.face_net = cv2.dnn.readNetFromCaffe(config_file, model_file)
        
        # Storage for known faces
        self.known_face_features = []
        self.known_face_names = []
        self.known_face_ids = []
        self.known_face_rolls = []
        
        # Load known faces
        self.load_known_faces()
        
        print(f"[INFO] Simple Face Recognition initialized with {len(self.known_face_names)} registered students")
    
    def _download_face_models(self):
        """Download OpenCV face detection models"""
        import urllib.request
        
        os.makedirs("models", exist_ok=True)
        
        print("[INFO] Downloading face detection models...")
        
        # Download prototxt
        prototxt_url = "https://raw.githubusercontent.com/opencv/opencv/master/samples/dnn/face_detector/deploy.prototxt"
        urllib.request.urlretrieve(prototxt_url, "models/deploy.prototxt")
        
        # Download caffemodel
        model_url = "https://github.com/opencv/opencv_3rdparty/raw/dnn_samples_face_detector_20170830/res10_300x300_ssd_iter_140000.caffemodel"
        urllib.request.urlretrieve(model_url, "models/res10_300x300_ssd_iter_140000.caffemodel")
        
        print("[INFO] Models downloaded successfully")
    
    def extract_face_features(self, face_img):
        """Extract simple features from face image"""
        # Resize to standard size
        face_resized = cv2.resize(face_img, (128, 128))
        
        # Convert to grayscale
        gray = cv2.cvtColor(face_resized, cv2.COLOR_BGR2GRAY)
        
        # Apply histogram equalization
        gray = cv2.equalizeHist(gray)
        
        # Extract HOG features (simple but effective)
        win_size = (128, 128)
        block_size = (16, 16)
        block_stride = (8, 8)
        cell_size = (8, 8)
        nbins = 9
        
        hog = cv2.HOGDescriptor(win_size, block_size, block_stride, cell_size, nbins)
        features = hog.compute(gray)
        
        return features.flatten()
    
    def detect_faces(self, image):
        """Detect faces in image using OpenCV DNN"""
        try:
            # Validate input image
            if image is None or image.size == 0:
                print("[WARNING] detect_faces: Empty or None image provided")
                return []
            
            # Check image dimensions
            if len(image.shape) < 2:
                print("[WARNING] detect_faces: Invalid image shape")
                return []
            
            h, w = image.shape[:2]
            
            # Check for minimum dimensions
            if h < 10 or w < 10:
                print(f"[WARNING] detect_faces: Image too small ({w}x{h})")
                return []
            
            # Prepare image for DNN
            try:
                resized_image = cv2.resize(image, (300, 300))
                blob = cv2.dnn.blobFromImage(
                    resized_image, 
                    1.0, 
                    (300, 300), 
                    (104.0, 177.0, 123.0)
                )
            except cv2.error as e:
                print(f"[ERROR] detect_faces: OpenCV error during image preprocessing: {e}")
                return []
            
            self.face_net.setInput(blob)
            detections = self.face_net.forward()
            
            faces = []
            for i in range(detections.shape[2]):
                confidence = detections[0, 0, i, 2]
                
                if confidence > 0.5:
                    box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                    (x1, y1, x2, y2) = box.astype("int")
                    
                    # Ensure coordinates are within image bounds
                    x1 = max(0, x1)
                    y1 = max(0, y1)
                    x2 = min(w, x2)
                    y2 = min(h, y2)
                    
                    if x2 > x1 and y2 > y1:
                        faces.append({
                            'bbox': (x1, y1, x2, y2),
                            'confidence': float(confidence)
                        })
            
            return faces
            
        except Exception as e:
            print(f"[ERROR] detect_faces: Unexpected error: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def load_known_faces(self):
        """Load all registered student faces from database"""
        try:
            from utils.database import get_all_face_encodings
            
            students = get_all_face_encodings()
            
            self.known_face_features = []
            self.known_face_names = []
            self.known_face_ids = []
            self.known_face_rolls = []
            
            for student in students:
                student_id = student['id']
                name = student['student_name']
                roll = student['roll_number']
                encoding_blob = student['face_encoding']
                
                features = pickle.loads(encoding_blob)
                
                self.known_face_features.append(features)
                self.known_face_names.append(name)
                self.known_face_ids.append(student_id)
                self.known_face_rolls.append(roll)
            
            print(f"[INFO] Loaded {len(self.known_face_names)} student faces")
            
        except Exception as e:
            print(f"[ERROR] Failed to load known faces: {e}")
    
    def get_student_encoding(self, student_id):
        """Get face encoding for a specific student"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT face_encoding FROM face_students WHERE id = ?
            ''', (student_id,))
            
            result = cursor.fetchone()
            conn.close()
            
            if result and result[0]:
                return pickle.loads(result[0])
            return None
        except Exception as e:
            print(f"Error getting student encoding: {e}")
            return None
    
    def register_face(self, student_name, roll_number, image, photo_path=None):
        """Register a student's face"""
        try:
            from utils.database import add_face_student
            
            # Detect faces
            faces = self.detect_faces(image)
            
            if len(faces) == 0:
                return False, "No face detected in image"
            
            if len(faces) > 1:
                return False, "Multiple faces detected. Please provide image with single face"
            
            # Extract face region
            x1, y1, x2, y2 = faces[0]['bbox']
            face_img = image[y1:y2, x1:x2]
            
            if face_img.size == 0:
                return False, "Could not extract face"
            
            # Extract features
            features = self.extract_face_features(face_img)
            
            # Serialize for database
            encoding_blob = pickle.dumps(features)
            
            # Save to database
            success, result = add_face_student(student_name, roll_number, encoding_blob, photo_path)
            
            if not success:
                return False, result
            
            # Reload known faces
            self.load_known_faces()
            
            return True, "Face registered successfully"
            
        except Exception as e:
            return False, f"Error registering face: {str(e)}"
    
    def recognize_faces(self, frame):
        """Recognize all faces in a frame with STRICT unknown detection"""
        if len(self.known_face_features) == 0:
            return []
        
        try:
            # Detect faces
            faces = self.detect_faces(frame)
            
            recognized_students = []
            
            for face in faces:
                x1, y1, x2, y2 = face['bbox']
                
                # Extract face region
                face_img = frame[y1:y2, x1:x2]
                
                if face_img.size == 0:
                    continue
                
                # Extract features
                try:
                    features = self.extract_face_features(face_img)
                    
                    # Compare with known faces using cosine similarity
                    best_match_idx = -1
                    best_similarity = -1
                    
                    for idx, known_features in enumerate(self.known_face_features):
                        # Cosine similarity
                        similarity = np.dot(features, known_features) / (
                            np.linalg.norm(features) * np.linalg.norm(known_features)
                        )
                        
                        if similarity > best_similarity:
                            best_similarity = similarity
                            best_match_idx = idx
                    
                    # VERY STRICT threshold for match (0.80 = 80% similarity)
                    # This prevents false positives where unknown persons are identified as students
                    # Only accept matches with high confidence
                    if best_match_idx >= 0 and best_similarity > 0.80:
                        student_id = self.known_face_ids[best_match_idx]
                        name = self.known_face_names[best_match_idx]
                        roll = self.known_face_rolls[best_match_idx]
                        confidence = float(best_similarity)  # Convert to Python float for JSON serialization
                        
                        print(f"[INFO] Recognized: {name} (similarity: {best_similarity:.4f})")
                        
                        recognized_students.append({
                            'student_id': int(student_id),  # Convert to Python int
                            'name': name,
                            'roll_number': roll,
                            'confidence': confidence,
                            'location': (int(y1), int(x2), int(y2), int(x1))  # Convert to Python ints
                        })
                    else:
                        # Unknown person detected - log for debugging
                        if best_match_idx >= 0:
                            closest_name = self.known_face_names[best_match_idx]
                            print(f"[INFO] Unknown person detected (closest match: {closest_name}, similarity: {best_similarity:.4f}, threshold: 0.80)")
                        else:
                            print(f"[INFO] Unknown person detected (no matches found)")
                
                except Exception as e:
                    print(f"Error processing face: {e}")
                    continue
            
            return recognized_students
            
        except Exception as e:
            print(f"[ERROR] Face recognition failed: {e}")
            return []
    
    def mark_attendance(self, session_id, frame):
        """Mark attendance for all recognized students in frame"""
        try:
            print(f"[DEBUG] mark_attendance called - session: {session_id}, frame shape: {frame.shape}")
            
            # Enhanced error handling for face recognition
            try:
                recognized_students = self.recognize_faces(frame)
            except Exception as face_error:
                error_msg = f"Face recognition error: {str(face_error)}"
                print(f"[ERROR] {error_msg}")
                import traceback
                traceback.print_exc()
                return False, [], error_msg
            
            print(f"[DEBUG] Recognized {len(recognized_students)} students")
            
            if len(recognized_students) == 0:
                return False, [], "No registered students detected in frame"
            
            # Save attendance records
            try:
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
            except Exception as db_error:
                error_msg = f"Database connection error: {str(db_error)}"
                print(f"[ERROR] {error_msg}")
                return False, [], error_msg
            
            marked_count = 0
            failed_students = []
            
            for student in recognized_students:
                try:
                    print(f"[DEBUG] Marking attendance for: {student['name']} (Roll: {student['roll_number']})")
                    cursor.execute('''
                        INSERT INTO attendance_records 
                        (session_id, student_id, student_name, roll_number, confidence)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (session_id, student['student_id'], student['name'], student['roll_number'], student['confidence']))
                    marked_count += 1
                except sqlite3.IntegrityError as e:
                    # Student already marked - this is expected, not an error
                    print(f"[DEBUG] Student already marked: {student['name']} - {e}")
                    pass
                except sqlite3.Error as e:
                    # Other database errors (foreign key violations, etc.)
                    error_msg = f"Database error for student {student['name']}: {str(e)}"
                    print(f"[ERROR] {error_msg}")
                    failed_students.append(student['name'])
                    # Continue processing other students
                    continue
            
            try:
                conn.commit()
                conn.close()
            except Exception as commit_error:
                error_msg = f"Database commit error: {str(commit_error)}"
                print(f"[ERROR] {error_msg}")
                try:
                    conn.close()
                except:
                    pass
                return False, [], error_msg
            
            message = f"Attendance marked for {marked_count} student(s)"
            if failed_students:
                message += f" ({len(failed_students)} failed: {', '.join(failed_students)})"
            
            print(f"[DEBUG] {message}")
            return True, recognized_students, message
            
        except Exception as e:
            error_msg = f"Unexpected error in mark_attendance: {str(e)}"
            print(f"[ERROR] {error_msg}")
            import traceback
            traceback.print_exc()
            return False, [], error_msg
    
    def get_session_attendance(self, session_id):
        """Get attendance records for a session"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT student_id, student_name, roll_number, confidence, timestamp
                FROM attendance_records
                WHERE session_id = ?
                ORDER BY timestamp ASC
            ''', (session_id,))
            
            records = cursor.fetchall()
            conn.close()
            
            return [
                {
                    'student_id': r[0],
                    'student_name': r[1],
                    'roll_number': r[2],
                    'confidence': r[3],
                    'timestamp': r[4]
                }
                for r in records
            ]
            
        except Exception as e:
            print(f"[ERROR] Failed to get attendance: {e}")
            return []
    
    def draw_recognized_faces(self, frame, recognized_students):
        """Draw bounding boxes and labels for recognized faces"""
        display_frame = frame.copy()
        
        for student in recognized_students:
            top, right, bottom, left = student['location']
            name = student['name']
            confidence = student['confidence']
            
            # Draw green box
            cv2.rectangle(display_frame, (left, top), (right, bottom), (0, 255, 0), 2)
            
            # Draw label background
            cv2.rectangle(display_frame, (left, bottom - 35), (right, bottom), (0, 255, 0), cv2.FILLED)
            
            # Draw name and confidence
            label = f"{name} ({confidence:.0%})"
            cv2.putText(display_frame, label, (left + 6, bottom - 6),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
        
        return display_frame
    
    def get_all_registered_students(self):
        """Get list of all students with registered faces"""
        try:
            from utils.database import get_all_face_students
            return get_all_face_students()
        except Exception as e:
            print(f"[ERROR] Failed to get registered students: {e}")
            return []
    
    def delete_face_encoding(self, student_id):
        """Remove face encoding for a student"""
        try:
            from utils.database import delete_face_student
            
            success = delete_face_student(student_id)
            
            if success:
                # Reload known faces
                self.load_known_faces()
                return True, "Student removed successfully"
            else:
                return False, "Failed to remove student"
            
        except Exception as e:
            return False, f"Error removing student: {str(e)}"


# Global instance
face_recognition_system = None

def get_face_recognition_system():
    """Get or create global face recognition system instance"""
    global face_recognition_system
    
    if face_recognition_system is None:
        face_recognition_system = SimpleFaceAttendance()
    
    return face_recognition_system
