# Sequence Diagrams

## 1. User Authentication Sequence

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant Flask
    participant Auth
    participant Database
    
    User->>Browser: Enter credentials
    Browser->>Flask: POST /login
    Flask->>Auth: login_user(username, password, role)
    Auth->>Database: SELECT from students/admins
    Database-->>Auth: User record
    Auth->>Auth: check_password_hash()
    
    alt Valid credentials
        Auth-->>Flask: Success + user_data
        Flask->>Flask: Create session
        Flask-->>Browser: JSON {success: true, redirect}
        Browser->>Flask: GET /admin or /student
        Flask-->>Browser: Dashboard HTML
        Browser-->>User: Show dashboard
    else Invalid credentials
        Auth-->>Flask: Failure + error message
        Flask-->>Browser: JSON {success: false, message}
        Browser-->>User: Show error
    end
```

## 2. Live Monitoring Session Sequence

```mermaid
sequenceDiagram
    actor Admin
    participant UI
    participant Flask
    participant SessionMgr
    participant VideoThread
    participant YOLO
    participant CNN
    participant MediaPipe
    participant Database
    participant WebSocket
    
    Admin->>UI: Start monitoring
    UI->>Flask: POST /start_monitoring
    Flask->>SessionMgr: create_session()
    SessionMgr->>Database: INSERT into sessions
    Database-->>SessionMgr: session_id
    
    SessionMgr->>VideoThread: Start processing thread
    activate VideoThread
    
    VideoThread->>VideoThread: Open video source
    
    loop Every frame
        VideoThread->>VideoThread: Read frame
        VideoThread->>YOLO: detect_persons(frame)
        YOLO-->>VideoThread: person_bboxes[]
        
        loop For each person
            VideoThread->>VideoThread: Extract ROI
            VideoThread->>VideoThread: Add to buffer
            
            alt Buffer full (16 frames)
                VideoThread->>CNN: predict_behavior(frames)
                CNN-->>VideoThread: behavior, confidence
                
                VideoThread->>MediaPipe: detect_pose(frame, bbox)
                MediaPipe-->>VideoThread: pose_behavior
                
                VideoThread->>VideoThread: combine_predictions()
                VideoThread->>VideoThread: temporal_smoothing()
            end
        end
        
        VideoThread->>VideoThread: Draw annotations
        VideoThread->>WebSocket: emit('video_frame', frame)
        WebSocket-->>UI: Display frame
        
        alt Every 1 second
            VideoThread->>VideoThread: generate_analytics()
            VideoThread->>WebSocket: emit('analytics_update')
            WebSocket-->>UI: Update charts
        end
        
        alt Every 5 seconds
            VideoThread->>Database: INSERT analytics_snapshot
            VideoThread->>Database: INSERT frame_data
        end
    end
    
    Admin->>UI: Stop monitoring
    UI->>Flask: POST /stop_monitoring
    Flask->>SessionMgr: stop_session()
    SessionMgr->>VideoThread: Set active=False
    deactivate VideoThread
    SessionMgr->>Database: UPDATE sessions SET end_time
    Flask-->>UI: Success
```

## 3. Face Recognition Attendance Sequence

```mermaid
sequenceDiagram
    actor Admin
    participant UI
    participant Flask
    participant FaceSystem
    participant Database
    participant OpenCV
    
    Admin->>UI: Click "Mark Attendance"
    UI->>Flask: POST /api/mark_attendance
    Flask->>Flask: Check session & classroom
    
    Flask->>FaceSystem: get_face_recognition_system()
    FaceSystem->>Database: Load known faces
    Database-->>FaceSystem: face_encodings[]
    
    Flask->>Flask: Get current frame
    Flask->>FaceSystem: detect_faces(frame)
    
    FaceSystem->>OpenCV: DNN face detection
    OpenCV-->>FaceSystem: face_bboxes[]
    
    loop For each detected face
        FaceSystem->>FaceSystem: Extract face ROI
        FaceSystem->>FaceSystem: extract_features(face_img)
        
        loop For each classroom student
            FaceSystem->>Database: Get student encoding
            Database-->>FaceSystem: student_encoding
            
            FaceSystem->>FaceSystem: Calculate cosine similarity
            FaceSystem->>FaceSystem: distance = 1 - similarity
            
            alt distance < 0.20 (80% similarity)
                FaceSystem->>FaceSystem: Update best_match
            end
        end
        
        alt Best match found
            FaceSystem->>FaceSystem: Add to recognized_students[]
            FaceSystem->>Database: INSERT into session_attendance
            Database-->>FaceSystem: Success
        else No match
            FaceSystem->>FaceSystem: Add to unknown_faces[]
            FaceSystem->>FaceSystem: Encode face as base64
        end
    end
    
    FaceSystem-->>Flask: {recognized[], unknown[]}
    Flask-->>UI: JSON response
    UI-->>Admin: Display attendance results
```

## 4. Student Face Registration Sequence

```mermaid
sequenceDiagram
    actor Admin
    participant UI
    participant Flask
    participant FaceSystem
    participant OpenCV
    participant Database
    participant FileSystem
    
    Admin->>UI: Open registration form
    Admin->>UI: Enter name & roll number
    Admin->>UI: Upload photo
    
    UI->>Flask: POST /api/register_face
    Flask->>Flask: Validate input
    Flask->>Flask: Read image file
    
    Flask->>OpenCV: imdecode(file_bytes)
    OpenCV-->>Flask: image
    
    Flask->>FaceSystem: register_face(name, roll, image)
    
    FaceSystem->>OpenCV: Detect face in image
    OpenCV-->>FaceSystem: face_bbox
    
    alt No face detected
        FaceSystem-->>Flask: {success: false, message}
        Flask-->>UI: Error message
        UI-->>Admin: Show error
    else Face detected
        FaceSystem->>FaceSystem: Extract face ROI
        FaceSystem->>FaceSystem: extract_face_features()
        FaceSystem->>FaceSystem: Encode features as BLOB
        
        FaceSystem->>FileSystem: Save photo
        FileSystem-->>FaceSystem: photo_path
        
        FaceSystem->>Database: INSERT into face_students
        Database-->>FaceSystem: student_id
        
        FaceSystem-->>Flask: {success: true, message}
        Flask-->>UI: Success response
        UI-->>Admin: Show success message
    end
```

## 5. Analytics Retrieval Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI
    participant Flask
    participant Database
    participant Analytics
    
    User->>UI: Request analytics
    UI->>Flask: GET /api/get_analytics?session_id=X
    
    Flask->>Flask: Check session type
    
    alt Active session
        Flask->>Flask: Get from monitoring_sessions
        Flask->>Analytics: generate_analytics(detections)
        
        Analytics->>Analytics: Count behaviors
        Analytics->>Analytics: Calculate attention %
        Analytics->>Analytics: Calculate confidence
        
        Analytics-->>Flask: analytics_data
        Flask-->>UI: JSON {analytics, is_active: true}
        
    else Historical session
        Flask->>Database: SELECT from analytics_snapshots
        Database-->>Flask: snapshot_records[]
        
        Flask->>Database: SELECT from behavior_analytics
        Database-->>Flask: behavior_records[]
        
        Flask->>Database: SELECT from attendance_records
        Database-->>Flask: attendance_records[]
        
        Flask->>Analytics: aggregate_data()
        Analytics-->>Flask: aggregated_analytics
        
        Flask-->>UI: JSON {analytics, is_active: false}
    end
    
    UI->>UI: Render charts (Chart.js)
    UI->>UI: Display metrics
    UI-->>User: Show analytics dashboard
```

## 6. Behavior Detection Pipeline Sequence

```mermaid
sequenceDiagram
    participant VideoThread
    participant YOLO
    participant Preprocessor
    participant FrameBuffer
    participant CNN
    participant MediaPipe
    participant ObjectDetector
    participant Combiner
    participant Smoother
    
    VideoThread->>YOLO: get_tracks(frame)
    YOLO->>YOLO: Detect persons
    YOLO->>YOLO: Track with DeepSORT
    YOLO-->>VideoThread: tracked_persons[]
    
    loop For each person
        VideoThread->>Preprocessor: Extract ROI
        Preprocessor->>Preprocessor: Center crop to square
        Preprocessor->>Preprocessor: Resize to 224x224
        Preprocessor->>Preprocessor: Normalize (ImageNet)
        Preprocessor-->>VideoThread: preprocessed_frame
        
        VideoThread->>FrameBuffer: Add frame
        FrameBuffer-->>VideoThread: buffer_size
        
        alt buffer_size >= 16
            VideoThread->>CNN: predict_behavior(frames)
            CNN->>CNN: Extract clip (uniform sampling)
            CNN->>CNN: 3D CNN inference
            CNN->>CNN: Softmax probabilities
            CNN-->>VideoThread: cnn_behavior, cnn_confidence
            
            par Parallel Processing
                VideoThread->>MediaPipe: detect_pose(frame, bbox)
                MediaPipe->>MediaPipe: Extract landmarks
                MediaPipe->>MediaPipe: Analyze pose angles
                MediaPipe-->>VideoThread: pose_behavior, pose_confidence
            and
                VideoThread->>ObjectDetector: detect_objects(frame, wrists)
                ObjectDetector->>ObjectDetector: YOLO object detection
                ObjectDetector->>ObjectDetector: Filter by proximity
                ObjectDetector-->>VideoThread: detected_objects
            end
            
            VideoThread->>Combiner: combine_predictions()
            Combiner->>Combiner: Weight CNN (0.6) + Pose (0.4)
            Combiner->>Combiner: Apply object rules
            Combiner-->>VideoThread: combined_behavior, confidence
            
            VideoThread->>Smoother: temporal_smoothing()
            Smoother->>Smoother: Add to history (20 frames)
            Smoother->>Smoother: Majority voting
            Smoother-->>VideoThread: final_behavior, final_confidence
        else
            VideoThread->>VideoThread: behavior = "Analyzing..."
        end
    end
```

## 7. Classroom Management Sequence

```mermaid
sequenceDiagram
    actor Admin
    participant UI
    participant Flask
    participant Database
    
    Admin->>UI: Create classroom
    UI->>Flask: POST /api/create_classroom
    Flask->>Flask: Validate input
    Flask->>Flask: Generate share code
    Flask->>Database: INSERT into classrooms
    Database-->>Flask: classroom_id
    Flask-->>UI: {success: true, share_code}
    UI-->>Admin: Display share code
    
    Admin->>UI: Add student to classroom
    UI->>Flask: POST /api/add_student_to_classroom
    Flask->>Database: Check if student exists
    Database-->>Flask: student_record
    
    Flask->>Database: Check if already in classroom
    Database-->>Flask: existing_link
    
    alt Already in classroom
        Flask-->>UI: {success: false, message}
        UI-->>Admin: Show error
    else Not in classroom
        Flask->>Database: INSERT into classroom_students
        Database-->>Flask: Success
        Flask-->>UI: {success: true}
        UI-->>Admin: Show success
    end
    
    Admin->>UI: View classroom analytics
    UI->>Flask: GET /api/classroom_analytics?id=X
    Flask->>Database: SELECT sessions WHERE classroom_id=X
    Database-->>Flask: sessions[]
    
    Flask->>Database: SELECT analytics for sessions
    Database-->>Flask: analytics_data[]
    
    Flask->>Flask: Aggregate statistics
    Flask-->>UI: JSON {total_sessions, avg_attention, etc}
    UI-->>Admin: Display statistics
```
