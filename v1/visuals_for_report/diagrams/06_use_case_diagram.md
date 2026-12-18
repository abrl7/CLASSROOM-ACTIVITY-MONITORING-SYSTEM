# Use Case Diagram

## System Use Cases

```mermaid
graph TB
    subgraph "Classroom Activity Monitoring System"
        subgraph "Authentication"
            UC1[Register Account]
            UC2[Login to System]
            UC3[Logout]
        end
        
        subgraph "Admin Functions"
            UC4[Create Classroom]
            UC5[Manage Students]
            UC6[Start Live Monitoring]
            UC7[Stop Monitoring]
            UC8[Mark Attendance]
            UC9[Register Student Face]
            UC10[View Analytics]
            UC11[Generate Reports]
            UC12[Manage Sessions]
            UC13[Delete Classroom]
            UC14[Configure Video Source]
        end
        
        subgraph "Student Functions"
            UC15[View Personal Dashboard]
            UC16[Access Classroom with Code]
            UC17[View Attendance Records]
            UC18[View Session Analytics]
        end
        
        subgraph "System Functions"
            UC19[Detect Persons]
            UC20[Track Students]
            UC21[Classify Behavior]
            UC22[Recognize Faces]
            UC23[Generate Real-time Analytics]
            UC24[Store Session Data]
            UC25[Stream Video]
        end
    end
    
    Admin([Admin]) --> UC1
    Admin --> UC2
    Admin --> UC3
    Admin --> UC4
    Admin --> UC5
    Admin --> UC6
    Admin --> UC7
    Admin --> UC8
    Admin --> UC9
    Admin --> UC10
    Admin --> UC11
    Admin --> UC12
    Admin --> UC13
    Admin --> UC14
    
    Student([Student]) --> UC1
    Student --> UC2
    Student --> UC3
    Student --> UC15
    Student --> UC16
    Student --> UC17
    Student --> UC18
    
    UC6 --> UC19
    UC6 --> UC25
    UC19 --> UC20
    UC20 --> UC21
    UC21 --> UC23
    UC23 --> UC24
    
    UC8 --> UC22
    UC9 --> UC22
    
    UC10 --> UC24
    UC11 --> UC24
    UC18 --> UC24
```

## Detailed Use Case Descriptions

### Admin Use Cases

```mermaid
mindmap
  root((Admin))
    Authentication
      Register as Admin
      Login with Credentials
      Logout from System
    Classroom Management
      Create New Classroom
        Enter Name & Description
        Generate Share Code
      Add Students to Classroom
        Search Student
        Link to Classroom
      Remove Students
      Delete Classroom
        Confirm Deletion
        Cascade Delete Data
    Live Monitoring
      Configure Video Source
        Select Webcam
        Enter IP Camera URL
        Choose Video File
      Start Monitoring Session
        Initialize Detection
        Start Video Stream
      View Real-time Feed
        See Behavior Annotations
        Monitor Multiple Students
      Stop Monitoring
        End Session
        Save Analytics
    Face Recognition
      Register Student Face
        Upload Photo
        Extract Features
        Save to Database
      Mark Attendance
        Detect Faces
        Match Students
        Record Attendance
    Analytics & Reports
      View Session Analytics
        Behavior Distribution
        Attention Metrics
        Confidence Scores
      View Classroom Statistics
        Total Sessions
        Average Attention
        Student Participation
      Generate Reports
        Export to CSV
        Export to PDF
      View Attendance Records
        Session-wise
        Student-wise
```

### Student Use Cases

```mermaid
mindmap
  root((Student))
    Authentication
      Register as Student
      Login with Credentials
      Logout from System
    Dashboard
      View Personal Info
      See Recent Activity
      Access Quick Links
    Classroom Access
      Enter Classroom Code
      View Classroom Info
      See Classmates
    Records
      View Attendance History
        By Session
        By Date Range
      Check Attendance Status
        Present/Absent
        Confidence Score
    Analytics
      View Session Analytics
        Behavior Breakdown
        Participation Metrics
      Compare with Class Average
      Track Progress Over Time
```

## Use Case Relationships

```mermaid
graph LR
    subgraph "Includes Relationships"
        A[Start Monitoring] -->|includes| B[Detect Persons]
        B -->|includes| C[Track Students]
        C -->|includes| D[Classify Behavior]
        D -->|includes| E[Generate Analytics]
        
        F[Mark Attendance] -->|includes| G[Detect Faces]
        G -->|includes| H[Match Students]
        H -->|includes| I[Record Attendance]
        
        J[Register Student Face] -->|includes| G
        G -->|includes| K[Extract Features]
    end
    
    subgraph "Extends Relationships"
        L[View Analytics] -->|extends| M[Export Report]
        N[Start Monitoring] -->|extends| O[Configure Advanced Settings]
        P[Mark Attendance] -->|extends| Q[Handle Unknown Faces]
    end
```

## Actor Interactions

```mermaid
sequenceDiagram
    participant Admin
    participant System
    participant Student
    participant Database
    participant AI_Models
    
    Note over Admin,AI_Models: Admin Workflow
    Admin->>System: Login
    System->>Database: Authenticate
    Database-->>System: Success
    System-->>Admin: Dashboard
    
    Admin->>System: Create Classroom
    System->>Database: Save Classroom
    Database-->>System: Share Code
    System-->>Admin: Display Code
    
    Admin->>System: Start Monitoring
    System->>AI_Models: Initialize Models
    AI_Models-->>System: Ready
    System->>System: Start Video Stream
    System-->>Admin: Live Feed
    
    loop Real-time Detection
        System->>AI_Models: Process Frame
        AI_Models-->>System: Behaviors
        System->>Database: Save Analytics
        System-->>Admin: Update UI
    end
    
    Admin->>System: Mark Attendance
    System->>AI_Models: Recognize Faces
    AI_Models-->>System: Matched Students
    System->>Database: Record Attendance
    System-->>Admin: Attendance Report
    
    Note over Student,Database: Student Workflow
    Student->>System: Login
    System->>Database: Authenticate
    Database-->>System: Success
    System-->>Student: Dashboard
    
    Student->>System: Enter Classroom Code
    System->>Database: Validate Code
    Database-->>System: Classroom Info
    System-->>Student: Session List
    
    Student->>System: View Analytics
    System->>Database: Fetch Data
    Database-->>System: Analytics
    System-->>Student: Charts & Metrics
```

## Use Case Priority Matrix

```mermaid
quadrantChart
    title Use Case Priority Matrix
    x-axis Low Complexity --> High Complexity
    y-axis Low Priority --> High Priority
    quadrant-1 Plan Carefully
    quadrant-2 Implement First
    quadrant-3 Nice to Have
    quadrant-4 Quick Wins
    
    Login: [0.2, 0.9]
    Register: [0.25, 0.85]
    Start Monitoring: [0.7, 0.95]
    Detect Persons: [0.75, 0.9]
    Classify Behavior: [0.85, 0.95]
    Mark Attendance: [0.6, 0.8]
    Face Recognition: [0.7, 0.75]
    View Analytics: [0.4, 0.7]
    Generate Reports: [0.5, 0.5]
    Create Classroom: [0.3, 0.65]
    Manage Students: [0.35, 0.6]
    Export Data: [0.45, 0.4]
    Configure Settings: [0.55, 0.35]
```
