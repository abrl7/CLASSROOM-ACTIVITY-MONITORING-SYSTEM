# Data Flow Diagram (DFD)

## Level 0 - Context Diagram

```mermaid
flowchart TB
    subgraph External_Entities
        Admin[Admin User]
        Student[Student User]
        Camera[Video Camera]
    end
    
    subgraph CAM_System
        System[Classroom Activity<br/>Monitoring System]
    end
    
    Admin -->|Login Credentials| System
    Admin -->|Video Source Config| System
    Admin -->|Student Registration| System
    Admin -->|Attendance Request| System
    
    Student -->|Login Credentials| System
    Student -->|Classroom Code| System
    
    Camera -->|Video Stream| System
    
    System -->|Dashboard Data| Admin
    System -->|Analytics Reports| Admin
    System -->|Attendance Records| Admin
    System -->|Real-time Alerts| Admin
    
    System -->|Personal Dashboard| Student
    System -->|Attendance Status| Student
    System -->|Session Analytics| Student
```

## Level 1 - Main System Processes

```mermaid
flowchart TB
    subgraph External
        Admin[Admin]
        Student[Student]
        Camera[Camera]
    end
    
    subgraph Processes
        P1[1.0<br/>User Authentication]
        P2[2.0<br/>Video Processing]
        P3[3.0<br/>Behavior Detection]
        P4[4.0<br/>Face Recognition]
        P5[5.0<br/>Analytics Generation]
        P6[6.0<br/>Classroom Management]
    end
    
    subgraph Data_Stores
        D1[(D1: Users DB)]
        D2[(D2: Sessions DB)]
        D3[(D3: Detections DB)]
        D4[(D4: Attendance DB)]
        D5[(D5: Classrooms DB)]
        D6[(D6: Face Encodings)]
    end
    
    Admin -->|Credentials| P1
    Student -->|Credentials| P1
    P1 -->|User Data| D1
    P1 -->|Auth Token| Admin
    P1 -->|Auth Token| Student
    
    Camera -->|Video Stream| P2
    P2 -->|Frames| P3
    P2 -->|Frames| P4
    P2 -->|Session Info| D2
    
    P3 -->|Behavior Data| D3
    P3 -->|Predictions| P5
    
    P4 -->|Face Matches| D4
    P4 <-->|Face Data| D6
    
    P5 <-->|Analytics Data| D3
    P5 <-->|Session Data| D2
    P5 -->|Reports| Admin
    P5 -->|Analytics| Student
    
    Admin -->|Classroom Data| P6
    P6 <-->|Classroom Info| D5
    P6 -->|Student Links| D5
    
    D2 -.->|Session ID| D3
    D2 -.->|Session ID| D4
    D5 -.->|Classroom ID| D2
```

## Level 2 - Behavior Detection Process (Process 3.0)

```mermaid
flowchart TB
    Input[Video Frames<br/>from Process 2.0]
    
    subgraph Detection_Process
        P31[3.1<br/>Person Detection<br/>YOLO]
        P32[3.2<br/>Person Tracking<br/>DeepSORT]
        P33[3.3<br/>Frame Buffering]
        P34[3.4<br/>CNN Classification]
        P35[3.5<br/>Pose Estimation]
        P36[3.6<br/>Object Detection]
        P37[3.7<br/>Prediction Fusion]
        P38[3.8<br/>Temporal Smoothing]
    end
    
    subgraph Data_Stores
        D31[(D3.1: Frame Buffers)]
        D32[(D3.2: Prediction History)]
        D33[(D3.3: Detections DB)]
    end
    
    Output[Behavior Predictions<br/>to Process 5.0]
    
    Input --> P31
    P31 -->|Bounding Boxes| P32
    P32 -->|Tracked Persons| P33
    P33 <-->|Frame Sequences| D31
    
    P33 -->|16-frame Clips| P34
    P33 -->|Current Frame| P35
    P33 -->|Current Frame| P36
    
    P34 -->|CNN Prediction| P37
    P35 -->|Pose Prediction| P37
    P36 -->|Object Detection| P37
    
    P37 -->|Combined Prediction| P38
    P38 <-->|History| D32
    P38 -->|Smoothed Behavior| D33
    P38 --> Output
```

## Level 2 - Face Recognition Process (Process 4.0)

```mermaid
flowchart TB
    Input1[Video Frame<br/>from Process 2.0]
    Input2[Attendance Request<br/>from Admin]
    
    subgraph Face_Recognition
        P41[4.1<br/>Face Detection<br/>ResNet-10 SSD]
        P42[4.2<br/>Feature Extraction<br/>HOG]
        P43[4.3<br/>Face Matching<br/>Cosine Similarity]
        P44[4.4<br/>Attendance Recording]
    end
    
    subgraph Data_Stores
        D41[(D4.1: Known Faces)]
        D42[(D4.2: Classroom Students)]
        D43[(D4.3: Attendance Records)]
    end
    
    Output1[Recognized Students<br/>to Admin]
    Output2[Unknown Faces<br/>to Admin]
    
    Input1 --> P41
    Input2 --> P41
    
    P41 -->|Face ROIs| P42
    P42 -->|Face Features| P43
    
    P43 <-->|Known Encodings| D41
    P43 <-->|Student List| D42
    
    P43 -->|Matches| P44
    P43 -->|Unknown| Output2
    
    P44 -->|Attendance Data| D43
    P44 --> Output1
```

## Level 2 - Analytics Generation Process (Process 5.0)

```mermaid
flowchart TB
    Input1[Behavior Data<br/>from Process 3.0]
    Input2[Session Data<br/>from Process 2.0]
    Input3[Analytics Request<br/>from User]
    
    subgraph Analytics_Process
        P51[5.1<br/>Data Aggregation]
        P52[5.2<br/>Metric Calculation]
        P53[5.3<br/>Behavior Distribution]
        P54[5.4<br/>Attention Analysis]
        P55[5.5<br/>Report Generation]
        P56[5.6<br/>Visualization]
    end
    
    subgraph Data_Stores
        D51[(D5.1: Frame Data)]
        D52[(D5.2: Analytics Snapshots)]
        D53[(D5.3: Behavior Analytics)]
    end
    
    Output[Analytics Report<br/>to User]
    
    Input1 --> P51
    Input2 --> P51
    Input3 --> P51
    
    P51 <-->|Raw Data| D51
    P51 -->|Aggregated Data| P52
    
    P52 -->|Metrics| P53
    P52 -->|Metrics| P54
    P52 <-->|Snapshots| D52
    
    P53 -->|Distribution| P55
    P54 -->|Attention %| P55
    
    P55 -->|Report Data| P56
    P55 -->|Analytics| D53
    
    P56 --> Output
```

## Data Flow - Complete System

```mermaid
flowchart LR
    subgraph Input_Layer
        Camera[Video Camera]
        Admin[Admin User]
        Student[Student User]
    end
    
    subgraph Processing_Layer
        VideoProc[Video<br/>Processing]
        PersonDet[Person<br/>Detection]
        BehaviorDet[Behavior<br/>Detection]
        FaceRec[Face<br/>Recognition]
        Analytics[Analytics<br/>Engine]
    end
    
    subgraph Storage_Layer
        SessionDB[(Sessions)]
        DetectionDB[(Detections)]
        AttendanceDB[(Attendance)]
        AnalyticsDB[(Analytics)]
    end
    
    subgraph Output_Layer
        Dashboard[Dashboard UI]
        Reports[Reports]
        Alerts[Real-time Alerts]
    end
    
    Camera -->|Video Stream| VideoProc
    VideoProc -->|Frames| PersonDet
    PersonDet -->|Tracked Persons| BehaviorDet
    VideoProc -->|Frames| FaceRec
    
    BehaviorDet -->|Behaviors| DetectionDB
    FaceRec -->|Matches| AttendanceDB
    VideoProc -->|Session Info| SessionDB
    
    DetectionDB -->|Data| Analytics
    AttendanceDB -->|Data| Analytics
    SessionDB -->|Data| Analytics
    
    Analytics -->|Metrics| AnalyticsDB
    
    AnalyticsDB -->|Data| Dashboard
    AnalyticsDB -->|Data| Reports
    DetectionDB -->|Real-time| Alerts
    
    Dashboard --> Admin
    Dashboard --> Student
    Reports --> Admin
    Alerts --> Admin
    
    Admin -->|Config| VideoProc
    Admin -->|Requests| FaceRec
    Admin -->|Queries| Analytics
    Student -->|Queries| Analytics
```

## Data Dictionary

### Data Flows

| Flow Name | Description | Data Elements | Source | Destination |
|-----------|-------------|---------------|--------|-------------|
| Video Stream | Raw video from camera | Frame pixels, timestamp | Camera | Video Processing |
| Tracked Persons | Detected and tracked persons | Person ID, bbox, confidence | Person Detection | Behavior Detection |
| Behavior Predictions | Classified behaviors | Person ID, behavior, confidence | Behavior Detection | Analytics |
| Face Matches | Recognized students | Student ID, name, confidence | Face Recognition | Attendance DB |
| Analytics Report | Aggregated metrics | Behavior counts, attention %, charts | Analytics Engine | Dashboard |
| Session Info | Session metadata | Session ID, classroom, timestamp | Video Processing | Sessions DB |
| Attendance Request | Request to mark attendance | Session ID, classroom ID | Admin | Face Recognition |
| Classroom Code | Access code for students | Share code | Student | Classroom Management |

### Data Stores

| Store Name | Description | Key Data Elements | Access Type |
|------------|-------------|-------------------|-------------|
| D1: Users DB | User accounts | ID, username, password_hash, role | Read/Write |
| D2: Sessions DB | Monitoring sessions | Session ID, classroom, start/end time | Read/Write |
| D3: Detections DB | Behavior detections | Frame data, behavior, confidence | Write/Read |
| D4: Attendance DB | Attendance records | Student ID, session ID, timestamp | Write/Read |
| D5: Classrooms DB | Classroom information | Classroom ID, name, share code | Read/Write |
| D6: Face Encodings | Face feature vectors | Student ID, encoding blob | Read/Write |

### Processes

| Process ID | Process Name | Input | Output | Description |
|------------|--------------|-------|--------|-------------|
| 1.0 | User Authentication | Credentials | Auth token | Validates user login |
| 2.0 | Video Processing | Video stream | Frames | Captures and processes video |
| 3.0 | Behavior Detection | Frames | Behaviors | Detects student behaviors |
| 4.0 | Face Recognition | Frames | Face matches | Recognizes student faces |
| 5.0 | Analytics Generation | Detection data | Reports | Generates analytics |
| 6.0 | Classroom Management | Admin requests | Classroom data | Manages classrooms |

## Data Transformation Flow

```mermaid
flowchart TD
    Start[Raw Video Stream] -->|Decode| Frames[Video Frames<br/>1920x1080 RGB]
    
    Frames -->|YOLO Detection| Boxes[Bounding Boxes<br/>x, y, w, h]
    Boxes -->|DeepSORT Tracking| Tracks[Tracked Persons<br/>ID, bbox, trajectory]
    
    Tracks -->|ROI Extraction| ROIs[Person ROIs<br/>Variable size]
    ROIs -->|Preprocessing| Normalized[Normalized Frames<br/>224x224, ImageNet norm]
    
    Normalized -->|Buffering| Sequences[Frame Sequences<br/>16 frames per person]
    Sequences -->|3D CNN| Features[Feature Vectors<br/>512-dim]
    Features -->|Softmax| Probs[Class Probabilities<br/>7 classes]
    
    Probs -->|Argmax| Predictions[Behavior Labels<br/>String + confidence]
    Predictions -->|Temporal Smoothing| Smoothed[Smoothed Behaviors<br/>20-frame window]
    
    Smoothed -->|Aggregation| Counts[Behavior Counts<br/>Per session]
    Counts -->|Calculation| Metrics[Analytics Metrics<br/>Percentages, averages]
    
    Metrics -->|Formatting| JSON[JSON Response<br/>Charts, tables]
    JSON -->|Rendering| UI[Dashboard UI<br/>Visual charts]
    
    UI --> End[User Display]
```

## Real-time Data Flow

```mermaid
sequenceDiagram
    participant Camera
    participant VideoThread
    participant YOLO
    participant CNN
    participant Database
    participant WebSocket
    participant UI
    
    loop Every Frame (30 FPS)
        Camera->>VideoThread: Video Frame
        VideoThread->>YOLO: Detect Persons
        YOLO-->>VideoThread: Bounding Boxes
        
        alt Every 2nd Frame
            VideoThread->>CNN: Process Frame
            CNN-->>VideoThread: Behaviors
            VideoThread->>VideoThread: Draw Annotations
        end
        
        VideoThread->>WebSocket: Emit Frame
        WebSocket->>UI: Display Frame
        
        alt Every 1 Second
            VideoThread->>VideoThread: Calculate Analytics
            VideoThread->>WebSocket: Emit Analytics
            WebSocket->>UI: Update Charts
        end
        
        alt Every 5 Seconds
            VideoThread->>Database: Save Snapshot
            Database-->>VideoThread: Confirm
        end
    end
```

## Data Volume Analysis

```mermaid
graph TB
    subgraph "Data Volume per Session (1 hour)"
        V1[Video Frames<br/>108,000 frames<br/>~15 GB raw]
        V2[Detections<br/>~5,000 records<br/>~500 KB]
        V3[Analytics Snapshots<br/>720 records<br/>~50 KB]
        V4[Attendance Records<br/>~30 records<br/>~5 KB]
    end
    
    subgraph "Storage Requirements"
        S1[Database<br/>~1 MB per session]
        S2[Video Archive<br/>Optional, ~2 GB compressed]
        S3[Face Encodings<br/>~10 KB per student]
    end
    
    V1 -.->|Processed, not stored| S2
    V2 --> S1
    V3 --> S1
    V4 --> S1
```

## Data Security Flow

```mermaid
flowchart LR
    subgraph Input
        User[User Input]
        Camera[Camera Feed]
    end
    
    subgraph Security_Layer
        Validate[Input Validation]
        Sanitize[Data Sanitization]
        Encrypt[Encryption]
        Hash[Password Hashing]
    end
    
    subgraph Processing
        Process[Process Data]
    end
    
    subgraph Storage
        DB[(Encrypted Database)]
        Files[Encrypted Files]
    end
    
    User -->|Credentials| Hash
    User -->|Data| Validate
    Camera -->|Video| Validate
    
    Hash --> Process
    Validate --> Sanitize
    Sanitize --> Encrypt
    Encrypt --> Process
    
    Process --> DB
    Process --> Files
```
