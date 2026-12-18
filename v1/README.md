# Classroom Activity Monitoring (CAM) System — Version 1

A comprehensive AI-powered system for monitoring classroom activities, tracking student behavior, and managing attendance through real-time video analysis.

---

## 🎯 Overview

The Classroom Activity Monitoring System is an intelligent solution designed to help educators monitor classroom dynamics, track student engagement, and automate attendance management. The system uses computer vision and deep learning to analyze student behaviors in real-time, providing valuable insights into classroom activities.

### Key Features

- **Real-Time Behavior Detection** - Identifies 7 different student behaviors (hand raising, writing, reading, sitting, using phone, eating, arguing)
- **Face Recognition Attendance** - Automated attendance marking using facial recognition
- **Live Video Monitoring** - Real-time classroom monitoring with multiple video sources
- **Comprehensive Analytics** - Detailed behavior analytics and session reports
- **Classroom Management** - Organize students into classrooms with secure access codes
- **Multi-User System** - Separate interfaces for administrators and students
- **Session Recording** - Save and review past classroom sessions

---

## 🏗️ System Architecture

### Core Components

1. **Behavior Detection Engine**
   - 3D CNN model for temporal behavior recognition
   - YOLO-based person tracking
   - Pose estimation for enhanced accuracy
   - Object detection for context-aware analysis

2. **Face Recognition System**
   - OpenCV-based face detection (ResNet-10 SSD)
   - HOG feature extraction
   - Cosine similarity matching
   - Automated attendance marking

3. **Web Interface**
   - Flask-based backend
   - Real-time video streaming
   - Interactive dashboards
   - Session management

4. **Database System**
   - SQLite database
   - Student and classroom management
   - Session and analytics storage
   - Attendance records

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.11** (newer versions are not supported by the pinned torch/mediapipe)
- Webcam or video input device
- 4GB RAM minimum (8GB recommended)
- Windows/Linux/macOS

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/abrl7/CLASSROOM-ACTIVITY-MONITORING-SYSTEM.git
cd CLASSROOM-ACTIVITY-MONITORING-SYSTEM/v1
```

2. **Create virtual environment**
```bash
python3.11 -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Download the trained model** (376 MB, too large for git)

Download `best_behavior_model.pth` from the [v1.0 release](https://github.com/abrl7/CLASSROOM-ACTIVITY-MONITORING-SYSTEM/releases/tag/v1.0) and put it in `models/trained_models/`:
```bash
curl -L -o models/trained_models/best_behavior_model.pth https://github.com/abrl7/CLASSROOM-ACTIVITY-MONITORING-SYSTEM/releases/download/v1.0/best_behavior_model.pth
```
The YOLOv8 and face-detection weights are already in `models/`.

5. **Run the application**
```bash
python app.py        # Windows / Linux
./run_mac.sh         # macOS (see notes below)
```
The SQLite database (`database/database.db`) is created automatically on first run.

6. **Access the system**
- Open `http://localhost:5000` (`http://localhost:5001` on macOS)
- Register as admin or student
- Create a classroom, add students with a photo, and start monitoring!

### What is not in this repository

To keep the repo small and to protect personal data, these are **not** committed:

| Item | How to get it |
|---|---|
| Trained model `models/trained_models/best_behavior_model.pth` | GitHub Release (step 4 above) |
| Preprocessed training data `data/processed/` (1.5 GB) | Regenerate with `src/data_preprocessor.ipynb` from the dataset |
| Test videos `data/test_samples/` | Add your own `.mp4` classroom clips here for the **Pre-recorded** source |
| Face photos, uploaded student photos, database | Personal data; created locally when you use the app |

### Configuration via environment

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | 5000 (5001 on macOS) | Web server port |
| `SECRET_KEY` | random, saved to `.secret_key` | Signs login sessions; set your own in production |

### macOS notes

- Use **Python 3.11** (`brew install python@3.11`, then `python3.11 -m venv venv`). Newer Pythons are not supported by the pinned torch/mediapipe.
- The app runs on **http://localhost:5001** on macOS, because port 5000 is used by AirPlay Receiver. Set `PORT` to override.
- Start it from **Terminal** with `./run_mac.sh`. It first runs `check_camera.py`, which makes macOS ask "Terminal would like to access the camera". Click **OK**.
- The **Webcam / Camera** live feed is captured by the Python server, not the browser. If it says camera access is blocked, enable your terminal app under **System Settings → Privacy & Security → Camera**, quit and reopen the terminal app, then run `./run_mac.sh` again.
- An iPhone can be used as a camera through Continuity Camera: choose **Camera → USB** and pick the extra camera listed.

### Live feed sources

| Source | Engine | Use it for |
|---|---|---|
| **Webcam** | 3D CNN + pose + objects (slowest, ~2–3 FPS on CPU) | Built-in camera, full model |
| **Camera → USB** | Pose + object rules (~15 FPS) | Built-in, USB, or iPhone (Continuity) camera; pick it from the list |
| **Camera → WiFi** | Pose + object rules | Phone camera app or IP camera on the same WiFi |
| **Pre-recorded** | 3D CNN | Videos in `data/test_samples/` |

**WiFi camera:** install a camera-streaming app on the phone (e.g. *IP Webcam* on Android, *IP Camera Lite* on iPhone), connect it to the same WiFi as the computer, start the server in the app, and paste the URL it shows (e.g. `http://192.168.1.5:8080/video`) into **Camera → WiFi Streaming**. `IP:port` or just the IP also work; the app tries the common stream paths.

**No phone?** Run `python wifi_camera_simulator.py` to stream a test video as a WiFi camera, then enter the URL it prints.

---

## 📊 Features in Detail

### 1. Behavior Detection

The system can identify and track the following student behaviors:

| Behavior | Icon | Description |
|----------|------|-------------|
| Hand Raising | 🙋 | Student raising hand to ask question |
| Writing | ✍️ | Student writing or taking notes |
| Reading | 📖 | Student reading from book or screen |
| Sitting | 🪑 | Student sitting attentively |
| Using Phone | 📱 | Student using mobile device |
| Eating | 🍔 | Student eating in class |
| Arguing | 💢 | Student in heated discussion |

**Technology Stack:**
- 3D Convolutional Neural Network (CNN)
- YOLO v8 for person detection and tracking
- MediaPipe for pose estimation
- Temporal smoothing for stable predictions

### 2. Face Recognition Attendance

**Features:**
- Automatic face detection in video frames
- Student registration with photo upload
- Real-time attendance marking
- Confidence scoring for each recognition
- Duplicate prevention (one attendance per session)

**How it works:**
1. Admin registers students with photos
2. System extracts facial features (HOG descriptors)
3. During session, faces are detected and matched
4. Attendance is automatically marked with timestamp
5. Reports available for each session

### 3. Classroom Management

**Admin Capabilities:**
- Create and manage multiple classrooms
- Add students to classrooms
- Generate shareable classroom codes
- View classroom statistics
- Delete classrooms and students

**Student Access:**
- Join classrooms using access codes
- View personal attendance records
- Access session analytics
- Track participation history

### 4. Live Monitoring

**Video Sources:**
- Webcam (built-in or external)
- IP Camera
- Pre-recorded videos (for testing)

**Real-Time Features:**
- Live video feed with behavior overlays
- Person tracking with unique IDs
- Behavior labels and confidence scores
- FPS and performance metrics
- Session recording

### 5. Analytics Dashboard

**Session Analytics:**
- Behavior distribution charts
- Detection counts and percentages
- Confidence scores
- Session duration and FPS
- Attendance lists

**Classroom Analytics:**
- Total sessions conducted
- Student participation rates
- Behavior trends over time
- Attendance statistics

---

## 👥 User Roles

### Administrator

**Access:**
- Full system control
- Classroom and student management
- Live monitoring and detection
- Analytics and reports
- System configuration

**Dashboard Features:**
- Overview statistics (classrooms, students, sessions)
- System status monitoring
- Quick action buttons
- Recent activity feed

### Student

**Access:**
- Personal dashboard
- Attendance records
- Session analytics (via classroom code)
- Profile information

**Features:**
- View attendance history
- Access classroom analytics with code
- Track personal participation
- Review session details

---

## 🗂️ Project Structure

```
classroom-monitoring-system/
├── app.py                          # Main Flask application
├── requirements.txt                # Python dependencies
├── README.md                       # This file
│
├── models/                         # AI models and weights
│   ├── trained_models/            # Trained behavior detection models
│   ├── yolov8n.pt                 # YOLO person detection
│   ├── deploy.prototxt            # Face detection config
│   ├── res10_300x300_ssd_iter_140000.caffemodel  # Face detection weights
│   └── pose_object_detector.py    # Pose-based behavior detector
│
├── src/                           # Source code
│   ├── inference.py               # Unified behavior detector
│   ├── simple_face_attendance.py  # Face recognition system
│   ├── live_inference_engine.py   # Live video processing
│   ├── camera_inference_engine.py # Camera-specific processing
│   └── config.yaml                # Configuration file
│
├── utils/                         # Utility modules
│   ├── database.py                # Database operations
│   ├── db_integrity.py            # Database integrity checks
│   ├── analytics_engine.py        # Analytics processing
│   └── enhanced_database.py       # Enhanced database features
│
├── templates/                     # HTML templates
│   ├── index.html                 # Landing page
│   ├── login.html                 # Login page
│   ├── register.html              # Registration page
│   ├── admin.html                 # Admin dashboard
│   ├── student.html               # Student dashboard
│   ├── classroom.html             # Classroom management
│   ├── livefeed.html              # Live monitoring
│   ├── analytics.html             # Analytics page
│   ├── records.html               # Student records
│   └── aboutus.html               # About page
│
├── static/                        # Static assets
│   ├── css/                       # Stylesheets
│   ├── js/                        # JavaScript files
│   └── img/                       # Images
│
├── database/                      # Database storage
│   └── database.db                # SQLite database
│
├── data/                          # Data files
│   ├── test_samples/              # Test videos
│   ├── face_samples/              # Face recognition samples
│   └── processed/                 # Processed data
│
└── docs/                          # Documentation
    └── face_recognition_system.md # Face recognition docs
```

---

## 🔧 Configuration

### System Settings

Edit `src/config.yaml` to configure:

```yaml
# Model paths
model_path: "models/trained_models/best_behavior_model.pth"
yolo_model: "models/yolov8n.pt"

# Detection settings
confidence_threshold: 0.5
sequence_length: 16
target_size: [224, 224]

# Behavior classes
classes:
  - arguing
  - eating
  - hand_raising
  - using_phone
  - reading
  - sitting
  - writing
```

### Database Configuration

Database location: `database/database.db`

To reset database:
```python
from utils.database import reset_database
reset_database()
```

---

## 📈 Performance

### System Requirements

**Minimum:**
- CPU: Intel i5 or equivalent
- RAM: 4GB
- Storage: 2GB free space
- Camera: 720p webcam

**Recommended:**
- CPU: Intel i7 or equivalent
- RAM: 8GB
- GPU: NVIDIA GPU with CUDA support (optional)
- Storage: 5GB free space
- Camera: 1080p webcam

### Performance Metrics

**Behavior Detection:**
- Processing speed: 15-30 FPS (CPU)
- Processing speed: 30-60 FPS (GPU)
- Accuracy: ~85-90% (good conditions)

**Face Recognition:**
- Detection speed: 30-50ms per frame
- Recognition speed: 50-100ms per face
- Accuracy: 85-90% (good lighting)

---

## 🛠️ Technologies Used

### Backend
- **Flask** - Web framework
- **Flask-SocketIO** - Real-time communication
- **SQLite** - Database
- **OpenCV** - Computer vision
- **PyTorch** - Deep learning framework
- **Ultralytics YOLO** - Object detection
- **MediaPipe** - Pose estimation

### Frontend
- **HTML5/CSS3** - Structure and styling
- **JavaScript** - Interactivity
- **Chart.js** - Data visualization
- **WebSocket** - Real-time updates

### AI/ML Models
- **3D CNN** - Behavior classification
- **YOLO v8** - Person detection
- **ResNet-10 SSD** - Face detection
- **HOG** - Face feature extraction
- **MediaPipe Pose** - Pose estimation

---

## 📝 Usage Guide

### For Administrators

1. **Register as Admin**
   - Go to registration page
   - Select "Admin" role
   - Complete registration

2. **Create Classroom**
   - Navigate to Classroom page
   - Click "Add Classroom"
   - Enter classroom details
   - Generate share code

3. **Register Students**
   - Open classroom
   - Click "Add Student"
   - Upload student photo
   - Enter student details

4. **Start Monitoring**
   - Go to Live Feed page
   - Select classroom
   - Choose video source
   - Click "Start Detection"

5. **Mark Attendance**
   - During live session
   - Click "Mark Attendance"
   - System recognizes faces
   - Attendance recorded automatically

6. **View Analytics**
   - Go to Analytics page
   - Select session
   - View behavior charts
   - Check attendance records

### For Students

1. **Register as Student**
   - Go to registration page
   - Select "Student" role
   - Complete registration

2. **Access Records**
   - Navigate to Records page
   - Enter classroom code (from instructor)
   - View session list

3. **View Analytics**
   - Select a session
   - View behavior analytics
   - Check attendance status
   - Review session details

---

## 🔒 Security Features

- Password hashing for user accounts
- Session-based authentication
- Role-based access control
- Unique classroom access codes
- Database integrity checks
- SQL injection prevention

---

## 🐛 Troubleshooting

### Common Issues

**Issue: No faces detected**
- Solution: Improve lighting, adjust camera angle

**Issue: Behavior detection not working**
- Solution: Ensure model files are present in `models/trained_models/`

**Issue: Database locked error**
- Solution: Close other connections, restart application

**Issue: Low FPS during detection**
- Solution: Reduce video resolution, close other applications

**Issue: Models not downloading**
- Solution: Check internet connection, download manually

For detailed troubleshooting, see `docs/face_recognition_system.md`

---

## 📚 Documentation

- **Face Recognition System**: `docs/face_recognition_system.md`
- **API Documentation**: See inline code comments
- **Database Schema**: `utils/database.py`

---

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

---

## 📄 License

This project is developed for educational purposes as part of a classroom monitoring system.

---

## 👨‍💻 Development Team

- **Aayush Sigdel** - Frontend Developer
- **Aakash Thapa** - Backend Developer
- **Saugat Baral** - Project Manager
- **Abiral Shrestha** - Investor

---

## 📞 Support

For questions or issues:
- Check the documentation in `docs/`
- Review troubleshooting section
- Examine source code comments
- Contact development team

---

## 🎓 Acknowledgments

- OpenCV community for computer vision tools
- Ultralytics for YOLO implementation
- MediaPipe for pose estimation
- Flask community for web framework

---

## 🔄 Version History

**Version 1.0** (February 2026)
- Initial release
- Behavior detection with 7 classes
- Face recognition attendance
- Classroom management
- Analytics dashboard
- Multi-user support

---

## 🚀 Future Enhancements

- [ ] Mobile application
- [ ] Cloud deployment
- [ ] Advanced analytics with ML insights
- [ ] Multi-camera support
- [ ] Real-time alerts and notifications
- [ ] Integration with LMS platforms
- [ ] Enhanced reporting features
- [ ] Video recording and playback

---

**Built with ❤️ for better classroom management**

For more information, visit the documentation or contact the development team.
