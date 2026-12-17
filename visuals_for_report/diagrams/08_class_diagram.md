# Class Diagram

## Core System Classes

```mermaid
classDiagram
    class FlaskApp {
        +Flask app
        +SocketIO socketio
        +dict monitoring_sessions
        +str current_session_id
        +dict behavior_history
        +dict live_feed_sessions
        +bool models_preloaded
        +start_server()
        +register_routes()
        +handle_request()
    }
    
    class User {
        <<abstract>>
        +int id
        +string full_name
        +string email
        +string username
        +string password_hash
        +datetime created_at
        +datetime updated_at
        +authenticate()
        +update_profile()
    }
    
    class Admin {
        +create_classroom()
        +manage_students()
        +start_monitoring()
        +mark_attendance()
        +view_analytics()
        +generate_reports()
    }
    
    class Student {
        +view_dashboard()
        +access_classroom()
        +view_attendance()
        +view_analytics()
    }
    
    class FaceStudent {
        +int id
        +string student_name
        +string roll_number
        +blob face_encoding
        +string photo_path
        +datetime created_at
        +datetime updated_at
        +extract_features()
        +match_face()
    }
    
    class Classroom {
        +int id
        +string classroom_name
        +string description
        +string share_code
        +datetime created_at
        +datetime updated_at
        +List~FaceStudent~ students
        +add_student()
        +remove_student()
        +generate_share_code()
        +get_statistics()
    }
    
    class Session {
        +int id
        +string session_id
        +string session_name
        +string classroom_name
        +string instructor_name
        +int classroom_id
        +string video_source
        +date date
        +datetime start_time
        +datetime end_time
        +string status
        +float average_fps
        +int total_frames
        +start()
        +stop()
        +get_analytics()
    }
    
    class UnifiedBehaviorDetector {
        +torch.device device
        +Model model
        +YOLOTracker yolo_tracker
        +MediaPipe pose
        +YOLO object_detector
        +dict frame_buffers
        +dict prediction_history
        +int seq_len
        +bool use_pose_estimation
        +bool use_object_detection
        +predict_behavior()
        +detect_pose_behavior()
        +detect_objects_in_hand()
        +combine_predictions()
        +get_smoothed_prediction()
    }
    
    class BehaviorDetector3D {
        +torch.device device
        +BehaviorR2Plus1D model
        +YOLOTracker yolo_tracker
        +int sequence_length
        +list behavior_names
        +float confidence_threshold
        +dict frame_buffers
        +dict prediction_history
        +process_batch()
        +detect_persons()
        +clear_stale_person_buffers()
    }
    
    class YOLOTracker {
        +YOLO model
        +DeepSort tracker
        +float confidence_threshold
        +float iou_threshold
        +get_tracks()
        +update_tracker()
        +deduplicate_detections()
    }
    
    class FaceRecognitionSystem {
        +cv2.dnn.Net face_detector
        +dict known_faces
        +string face_samples_dir
        +load_known_faces()
        +detect_faces()
        +extract_face_features()
        +register_face()
        +recognize_face()
        +calculate_similarity()
    }
    
    class LiveInferenceEngine {
        +string mode
        +UnifiedBehaviorDetector detector
        +VideoCapture cap
        +int frame_count
        +dict person_predictions
        +datetime start_time
        +process_frame()
        +draw_predictions()
        +get_analytics()
        +get_frame_as_base64()
    }
    
    class CameraInferenceEngine {
        +string connection_type
        +int camera_id
        +string camera_ip
        +VideoCapture cap
        +bool is_initialized
        +string initialization_error
        +connect()
        +disconnect()
        +get_frame()
    }
    
    class FrameData {
        +int id
        +int session_id
        +int student_id
        +string behavior
        +float confidence
        +datetime timestamp
        +save()
    }
    
    class AnalyticsSnapshot {
        +int id
        +int session_id
        +int total_students
        +int attentive_count
        +int distracted_count
        +int using_phone_count
        +float attention_percentage
        +datetime timestamp
        +calculate_metrics()
        +save()
    }
    
    class BehaviorAnalytics {
        +int id
        +int session_id
        +string behavior
        +int count
        +float percentage
        +float avg_confidence
        +datetime timestamp
        +aggregate_data()
        +save()
    }
    
    class AttendanceRecord {
        +int id
        +string session_id
        +int student_id
        +string student_name
        +string roll_number
        +float confidence
        +datetime timestamp
        +mark_present()
        +get_attendance_list()
    }
    
    class SessionAttendance {
        +int id
        +string session_id
        +int classroom_id
        +int student_id
        +string student_name
        +string roll_number
        +bool is_present
        +float confidence
        +datetime marked_at
        +mark_attendance()
        +get_attendance_report()
    }
    
    class Database {
        +string db_path
        +Connection conn
        +init_db()
        +execute_query()
        +fetch_results()
        +commit()
        +rollback()
        +close()
    }
    
    class AuthenticationModule {
        +hash_password()
        +check_password()
        +create_session()
        +validate_session()
        +logout()
    }
    
    class SessionManager {
        +dict active_sessions
        +create_session()
        +get_session()
        +update_session()
        +end_session()
        +cleanup_sessions()
    }
    
    class AnalyticsManager {
        +generate_analytics()
        +aggregate_data()
        +calculate_metrics()
        +export_report()
    }
    
    %% Relationships
    User <|-- Admin
    User <|-- Student
    
    FlaskApp --> AuthenticationModule
    FlaskApp --> SessionManager
    FlaskApp --> AnalyticsManager
    
    Admin --> Classroom : manages
    Admin --> Session : creates
    Admin --> FaceStudent : registers
    
    Classroom "1" --> "*" FaceStudent : contains
    Classroom "1" --> "*" Session : has
    
    Session "1" --> "*" FrameData : generates
    Session "1" --> "*" AnalyticsSnapshot : produces
    Session "1" --> "*" BehaviorAnalytics : creates
    Session "1" --> "*" SessionAttendance : tracks
    
    FaceStudent "1" --> "*" AttendanceRecord : has
    
    SessionManager --> Session
    SessionManager --> UnifiedBehaviorDetector
    SessionManager --> YOLOTracker
    SessionManager --> FaceRecognitionSystem
    
    UnifiedBehaviorDetector --> YOLOTracker
    UnifiedBehaviorDetector --> BehaviorDetector3D
    
    LiveInferenceEngine --> UnifiedBehaviorDetector
    CameraInferenceEngine --> LiveInferenceEngine
    
    FaceRecognitionSystem --> FaceStudent
    FaceRecognitionSystem --> AttendanceRecord
    
    AnalyticsManager --> AnalyticsSnapshot
    AnalyticsManager --> BehaviorAnalytics
    AnalyticsManager --> FrameData
    
    Database --> User
    Database --> Classroom
    Database --> Session
    Database --> FaceStudent
    Database --> FrameData
    Database --> AnalyticsSnapshot
    Database --> BehaviorAnalytics
    Database --> AttendanceRecord
    Database --> SessionAttendance
```

## AI/ML Model Classes

```mermaid
classDiagram
    class BehaviorR2Plus1D {
        +torch.nn.Module model
        +int num_classes
        +float dropout_rate
        +forward()
        +extract_features()
    }
    
    class TDCNN_Model {
        +torch.nn.Conv3d conv_layers
        +torch.nn.Linear fc_layers
        +torch.nn.Dropout dropout
        +forward()
        +_make_layer()
    }
    
    class MediaPipePose {
        +mp.solutions.pose Pose
        +float min_detection_confidence
        +float min_tracking_confidence
        +process()
        +extract_landmarks()
        +calculate_angles()
    }
    
    class YOLOv8 {
        +string model_path
        +float confidence_threshold
        +float iou_threshold
        +predict()
        +detect_objects()
        +filter_persons()
    }
    
    class DeepSort {
        +int max_age
        +int n_init
        +float max_iou_distance
        +update()
        +track_objects()
        +get_tracks()
    }
    
    class ResNet10_SSD {
        +cv2.dnn.Net net
        +float confidence_threshold
        +detect_faces()
        +get_bounding_boxes()
    }
    
    class HOGDescriptor {
        +cv2.HOGDescriptor hog
        +tuple win_size
        +tuple block_size
        +compute()
        +extract_features()
    }
    
    BehaviorR2Plus1D <|-- TDCNN_Model
    UnifiedBehaviorDetector --> BehaviorR2Plus1D
    UnifiedBehaviorDetector --> MediaPipePose
    UnifiedBehaviorDetector --> YOLOv8
    YOLOTracker --> YOLOv8
    YOLOTracker --> DeepSort
    FaceRecognitionSystem --> ResNet10_SSD
    FaceRecognitionSystem --> HOGDescriptor
```

## Data Models

```mermaid
classDiagram
    class PersonBoundingBox {
        +string person_id
        +int x
        +int y
        +int width
        +int height
        +float confidence
        +get_bbox()
        +get_center()
        +calculate_iou()
    }
    
    class BehaviorPrediction {
        +string person_id
        +string behavior
        +float confidence
        +datetime timestamp
        +dict metadata
        +is_valid()
        +to_dict()
    }
    
    class FaceEncoding {
        +int student_id
        +numpy.ndarray encoding
        +string encoding_method
        +datetime created_at
        +encode()
        +decode()
        +compare()
    }
    
    class VideoFrame {
        +int frame_number
        +numpy.ndarray image
        +datetime timestamp
        +dict metadata
        +resize()
        +to_base64()
        +from_base64()
    }
    
    class AnalyticsData {
        +int total_students
        +int attentive_count
        +int distracted_count
        +int using_phone_count
        +float attention_percentage
        +datetime timestamp
        +dict behavior_distribution
        +calculate_metrics()
        +to_json()
    }
    
    PersonBoundingBox --> VideoFrame
    BehaviorPrediction --> PersonBoundingBox
    FaceEncoding --> FaceStudent
    AnalyticsData --> BehaviorPrediction
```

## Utility Classes

```mermaid
classDiagram
    class DatabaseUtils {
        +init_db()
        +migrate_tables()
        +check_integrity()
        +backup_database()
        +restore_database()
    }
    
    class ImageProcessor {
        +resize_image()
        +crop_image()
        +normalize_image()
        +apply_augmentation()
        +convert_color_space()
    }
    
    class VideoProcessor {
        +open_video()
        +read_frame()
        +write_frame()
        +get_fps()
        +get_frame_count()
        +release()
    }
    
    class ConfigManager {
        +dict config
        +load_config()
        +save_config()
        +get_value()
        +set_value()
        +validate_config()
    }
    
    class Logger {
        +string log_file
        +string log_level
        +info()
        +warning()
        +error()
        +debug()
    }
    
    class ValidationUtils {
        +validate_email()
        +validate_password()
        +validate_image()
        +validate_video_source()
        +sanitize_input()
    }
    
    UnifiedBehaviorDetector --> ImageProcessor
    UnifiedBehaviorDetector --> ConfigManager
    LiveInferenceEngine --> VideoProcessor
    CameraInferenceEngine --> VideoProcessor
    FlaskApp --> Logger
    FlaskApp --> ValidationUtils
    Database --> DatabaseUtils
```
