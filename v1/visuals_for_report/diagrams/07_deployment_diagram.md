# Deployment Diagram

## System Deployment Architecture

```mermaid
graph TB
    subgraph "Client Devices"
        subgraph "Admin Workstation"
            Browser1[Web Browser<br/>Chrome/Firefox/Edge]
            Webcam1[USB Webcam<br/>or IP Camera]
        end
        
        subgraph "Student Device"
            Browser2[Web Browser<br/>Chrome/Firefox/Edge]
        end
    end
    
    subgraph "Server Infrastructure"
        subgraph "Application Server"
            subgraph "Flask Application"
                WebServer[Flask Web Server<br/>Port: 5000]
                SocketIO[SocketIO Server<br/>WebSocket]
                Routes[Route Handlers<br/>REST API]
            end
            
            subgraph "Application Layer"
                AuthModule[Authentication Module]
                SessionMgr[Session Manager]
                ClassroomMgr[Classroom Manager]
                AnalyticsMgr[Analytics Manager]
            end
            
            subgraph "AI/ML Services"
                BehaviorDetector[Behavior Detector<br/>3D CNN Model]
                YOLOTracker[YOLO Tracker<br/>Person Detection]
                PoseEstimator[MediaPipe Pose<br/>Estimation]
                FaceRecognition[Face Recognition<br/>HOG + SSD]
            end
        end
        
        subgraph "Data Storage"
            Database[(SQLite Database<br/>database.db)]
            FileStorage[File System<br/>Photos & Videos]
        end
        
        subgraph "Model Storage"
            CNNModel[3D CNN Model<br/>best_behavior_model.pth]
            YOLOModel[YOLO Model<br/>yolov8n.pt]
            FaceModel[Face Detection Model<br/>res10_300x300_ssd.caffemodel]
        end
    end
    
    Browser1 -->|HTTPS/WSS| WebServer
    Browser2 -->|HTTPS/WSS| WebServer
    Webcam1 -->|Video Stream| Browser1
    
    WebServer --> SocketIO
    WebServer --> Routes
    
    Routes --> AuthModule
    Routes --> SessionMgr
    Routes --> ClassroomMgr
    Routes --> AnalyticsMgr
    
    SessionMgr --> BehaviorDetector
    SessionMgr --> YOLOTracker
    SessionMgr --> FaceRecognition
    
    BehaviorDetector --> PoseEstimator
    BehaviorDetector --> CNNModel
    YOLOTracker --> YOLOModel
    FaceRecognition --> FaceModel
    
    AuthModule --> Database
    SessionMgr --> Database
    ClassroomMgr --> Database
    AnalyticsMgr --> Database
    FaceRecognition --> FileStorage
    
    SocketIO -.->|Real-time Updates| Browser1
    SocketIO -.->|Real-time Updates| Browser2
```

## Physical Deployment View

```mermaid
graph TB
    subgraph "Physical Infrastructure"
        subgraph "Client Layer"
            PC1[Admin PC<br/>Windows/Mac/Linux<br/>4GB RAM, i5 CPU]
            PC2[Student PC<br/>Windows/Mac/Linux<br/>2GB RAM, i3 CPU]
            Camera[USB Webcam<br/>1080p, 30fps]
            IPCam[IP Camera<br/>RTSP Stream]
        end
        
        subgraph "Server Layer"
            Server[Application Server<br/>Windows/Linux<br/>8GB RAM, i7/Ryzen<br/>GPU: RTX 4060 Optional]
        end
        
        subgraph "Storage Layer"
            Disk[Local Storage<br/>SSD 100GB+<br/>Database & Models]
        end
        
        subgraph "Network Layer"
            Router[Network Router<br/>LAN/WiFi]
            Switch[Network Switch<br/>Gigabit Ethernet]
        end
    end
    
    PC1 --> Router
    PC2 --> Router
    Camera --> PC1
    IPCam --> Switch
    
    Router --> Switch
    Switch --> Server
    Server --> Disk
```

## Software Stack Deployment

```mermaid
graph LR
    subgraph "Operating System Layer"
        OS[Windows 10/11<br/>or<br/>Linux Ubuntu 20.04+<br/>or<br/>macOS 10.15+]
    end
    
    subgraph "Runtime Environment"
        Python[Python 3.8+<br/>Virtual Environment]
    end
    
    subgraph "Web Framework"
        Flask[Flask 2.x<br/>Flask-SocketIO]
    end
    
    subgraph "AI/ML Libraries"
        PyTorch[PyTorch 1.x<br/>CUDA Support]
        OpenCV[OpenCV 4.x<br/>Computer Vision]
        MediaPipe[MediaPipe 0.10.x<br/>Pose Estimation]
        Ultralytics[Ultralytics YOLO<br/>Object Detection]
    end
    
    subgraph "Database"
        SQLite[SQLite 3.x<br/>Embedded Database]
    end
    
    subgraph "Frontend"
        HTML[HTML5/CSS3]
        JS[JavaScript ES6+<br/>Chart.js]
    end
    
    OS --> Python
    Python --> Flask
    Python --> PyTorch
    Python --> OpenCV
    Python --> MediaPipe
    Python --> Ultralytics
    Python --> SQLite
    
    Flask --> HTML
    Flask --> JS
```

## Network Topology

```mermaid
graph TB
    subgraph "Internet"
        Internet((Internet))
    end
    
    subgraph "Local Network - 192.168.1.0/24"
        Router[Router/Gateway<br/>192.168.1.1]
        
        subgraph "Admin Subnet"
            AdminPC[Admin PC<br/>192.168.1.10]
            IPCamera[IP Camera<br/>192.168.1.20]
        end
        
        subgraph "Server Subnet"
            AppServer[Application Server<br/>192.168.1.100<br/>Port: 5000]
        end
        
        subgraph "Student Subnet"
            Student1[Student PC 1<br/>192.168.1.201]
            Student2[Student PC 2<br/>192.168.1.202]
            StudentN[Student PC N<br/>192.168.1.2xx]
        end
    end
    
    Internet --> Router
    Router --> AdminPC
    Router --> IPCamera
    Router --> AppServer
    Router --> Student1
    Router --> Student2
    Router --> StudentN
    
    AdminPC -->|HTTP/WS<br/>Port 5000| AppServer
    Student1 -->|HTTP/WS<br/>Port 5000| AppServer
    Student2 -->|HTTP/WS<br/>Port 5000| AppServer
    StudentN -->|HTTP/WS<br/>Port 5000| AppServer
    IPCamera -->|RTSP Stream| AppServer
```

## Container Deployment (Docker - Optional)

```mermaid
graph TB
    subgraph "Docker Host"
        subgraph "Application Container"
            AppImage[Python:3.8-slim<br/>+ Application Code<br/>+ Dependencies]
            FlaskApp[Flask Application<br/>Port: 5000]
            AIModels[AI Models<br/>Mounted Volume]
        end
        
        subgraph "Database Container"
            DBImage[SQLite<br/>Persistent Volume]
        end
        
        subgraph "Volumes"
            ModelVol[/models<br/>Model Files]
            DataVol[/database<br/>Database Files]
            StaticVol[/static<br/>Static Assets]
        end
    end
    
    AppImage --> FlaskApp
    FlaskApp --> ModelVol
    FlaskApp --> DataVol
    FlaskApp --> StaticVol
    DBImage --> DataVol
```

## Deployment Process Flow

```mermaid
flowchart TD
    Start([Start Deployment]) --> CheckReq[Check System Requirements]
    CheckReq --> InstallPython[Install Python 3.8+]
    InstallPython --> CloneRepo[Clone Repository]
    CloneRepo --> CreateVenv[Create Virtual Environment]
    CreateVenv --> ActivateVenv[Activate Virtual Environment]
    ActivateVenv --> InstallDeps[Install Dependencies<br/>pip install -r requirements.txt]
    
    InstallDeps --> DownloadModels[Download AI Models]
    DownloadModels --> CheckModels{Models<br/>Present?}
    
    CheckModels -->|No| ErrorModels[Error: Missing Models]
    ErrorModels --> End([End])
    
    CheckModels -->|Yes| InitDB[Initialize Database<br/>python -c "from utils.database import init_db; init_db()"]
    
    InitDB --> ConfigureSettings[Configure Settings<br/>src/config.yaml]
    ConfigureSettings --> TestImports[Test Imports<br/>python -c "import torch; import cv2"]
    
    TestImports --> ImportSuccess{Success?}
    
    ImportSuccess -->|No| ErrorImports[Error: Missing Dependencies]
    ErrorImports --> End
    
    ImportSuccess -->|Yes| StartApp[Start Application<br/>python app.py]
    
    StartApp --> ServerRunning{Server<br/>Running?}
    
    ServerRunning -->|No| ErrorServer[Error: Server Failed]
    ErrorServer --> End
    
    ServerRunning -->|Yes| OpenBrowser[Open Browser<br/>http://localhost:5000]
    OpenBrowser --> TestLogin[Test Login]
    TestLogin --> Success[Deployment Successful]
    Success --> End
```

## Scalability Architecture (Future)

```mermaid
graph TB
    subgraph "Load Balancer"
        LB[Nginx Load Balancer<br/>Port: 80/443]
    end
    
    subgraph "Application Tier"
        App1[Flask Instance 1<br/>Port: 5001]
        App2[Flask Instance 2<br/>Port: 5002]
        AppN[Flask Instance N<br/>Port: 500N]
    end
    
    subgraph "AI Processing Tier"
        GPU1[GPU Server 1<br/>Behavior Detection]
        GPU2[GPU Server 2<br/>Face Recognition]
    end
    
    subgraph "Database Tier"
        DBMaster[(PostgreSQL Master<br/>Read/Write)]
        DBReplica1[(PostgreSQL Replica 1<br/>Read Only)]
        DBReplica2[(PostgreSQL Replica 2<br/>Read Only)]
    end
    
    subgraph "Cache Layer"
        Redis[Redis Cache<br/>Session & Analytics]
    end
    
    subgraph "Storage"
        S3[Object Storage<br/>S3/MinIO<br/>Videos & Images]
    end
    
    LB --> App1
    LB --> App2
    LB --> AppN
    
    App1 --> Redis
    App2 --> Redis
    AppN --> Redis
    
    App1 --> GPU1
    App1 --> GPU2
    App2 --> GPU1
    App2 --> GPU2
    
    App1 --> DBMaster
    App2 --> DBReplica1
    AppN --> DBReplica2
    
    DBMaster --> DBReplica1
    DBMaster --> DBReplica2
    
    App1 --> S3
    App2 --> S3
    AppN --> S3
```

## Security Deployment

```mermaid
graph TB
    subgraph "Security Layers"
        subgraph "Network Security"
            Firewall[Firewall<br/>Port Filtering]
            SSL[SSL/TLS<br/>HTTPS Encryption]
        end
        
        subgraph "Application Security"
            Auth[Authentication<br/>Password Hashing]
            Session[Session Management<br/>Secure Cookies]
            RBAC[Role-Based Access<br/>Admin/Student]
        end
        
        subgraph "Data Security"
            DBEncrypt[Database Encryption<br/>At Rest]
            Backup[Automated Backups<br/>Daily]
        end
    end
    
    Internet[Internet] --> Firewall
    Firewall --> SSL
    SSL --> Auth
    Auth --> Session
    Session --> RBAC
    RBAC --> DBEncrypt
    DBEncrypt --> Backup
```
