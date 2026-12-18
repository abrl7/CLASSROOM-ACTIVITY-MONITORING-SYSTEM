# System Architecture Diagram

## High-Level System Architecture

```mermaid
graph TB
    subgraph "Client Layer"
        WB[Web Browser]
        WC[Webcam/IP Camera]
    end
    
    subgraph "Presentation Layer"
        FL[Flask Web Server]
        WS[WebSocket/SocketIO]
        RT[Real-time Video Stream]
    end
    
    subgraph "Application Layer"
        AUTH[Authentication Module]
        SM[Session Manager]
        CM[Classroom Manager]
        AM[Analytics Manager]
    end
    
    subgraph "AI/ML Layer"
        BD[Behavior Detector<br/>3D CNN]
        YT[YOLO Tracker<br/>Person Detection]
        PE[MediaPipe Pose<br/>Estimation]
        OD[Object Detector<br/>Phone/Book]
        FR[Face Recognition<br/>HOG Features]
    end
    
    subgraph "Data Layer"
        DB[(SQLite Database)]
        FS[File Storage<br/>Images/Videos]
    end
    
    WB -->|HTTP/WebSocket| FL
    WC -->|Video Stream| RT
    
    FL --> AUTH
    FL --> SM
    FL --> CM
    FL --> AM
    FL --> WS
    
    SM --> BD
    SM --> YT
    SM --> FR
    
    BD --> PE
    BD --> OD
    BD --> YT
    
    AUTH --> DB
    SM --> DB
    CM --> DB
    AM --> DB
    FR --> DB
    FR --> FS
    
    DB -.->|Analytics| WB
    WS -.->|Real-time Updates| WB
```

## Component Architecture

```mermaid
graph LR
    subgraph "Frontend Components"
        A1[Admin Dashboard]
        A2[Student Dashboard]
        A3[Live Feed UI]
        A4[Analytics UI]
        A5[Classroom UI]
    end
    
    subgraph "Backend Services"
        B1[User Service]
        B2[Session Service]
        B3[Detection Service]
        B4[Analytics Service]
        B5[Attendance Service]
    end
    
    subgraph "AI Models"
        C1[3D CNN Model<br/>Behavior Classification]
        C2[YOLO v8<br/>Person Detection]
        C3[MediaPipe<br/>Pose Estimation]
        C4[ResNet-10 SSD<br/>Face Detection]
    end
    
    A1 --> B1
    A1 --> B2
    A1 --> B3
    A2 --> B1
    A2 --> B4
    A3 --> B3
    A4 --> B4
    A5 --> B5
    
    B3 --> C1
    B3 --> C2
    B3 --> C3
    B5 --> C4
```

## Technology Stack

```mermaid
mindmap
  root((CAM System))
    Backend
      Flask
      Flask-SocketIO
      Python 3.8+
      SQLite
    Frontend
      HTML5/CSS3
      JavaScript
      Chart.js
      WebSocket
    AI/ML
      PyTorch
      OpenCV
      MediaPipe
      Ultralytics YOLO
      NumPy
    Computer Vision
      3D CNN R2Plus1D
      YOLO v8
      HOG Features
      ResNet-10 SSD
```
