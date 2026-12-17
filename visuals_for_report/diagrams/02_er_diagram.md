# Entity-Relationship Diagram (ERD)

## Database Schema

```mermaid
erDiagram
    STUDENTS ||--o{ ATTENDANCE_RECORDS : has
    STUDENTS ||--o{ FRAME_DATA : tracked_in
    ADMINS ||--o{ SESSIONS : creates
    SESSIONS ||--o{ FRAME_DATA : contains
    SESSIONS ||--o{ ANALYTICS_SNAPSHOTS : generates
    SESSIONS ||--o{ BEHAVIOR_ANALYTICS : produces
    SESSIONS }o--|| CLASSROOMS : belongs_to
    CLASSROOMS ||--o{ CLASSROOM_STUDENTS : contains
    FACE_STUDENTS ||--o{ CLASSROOM_STUDENTS : enrolled_in
    FACE_STUDENTS ||--o{ ATTENDANCE_RECORDS : marked_for
    FACE_STUDENTS ||--o{ SESSION_ATTENDANCE : tracks
    SESSIONS ||--o{ SESSION_ATTENDANCE : records
    CLASSROOMS ||--o{ SESSION_ATTENDANCE : manages
    LIVE_SESSIONS ||--o{ LIVE_DETECTIONS : generates

    STUDENTS {
        int id PK
        string full_name
        string email UK
        string username UK
        string password
        blob face_encoding
        timestamp created_at
        timestamp updated_at
    }

    FACE_STUDENTS {
        int id PK
        string student_name
        string roll_number
        blob face_encoding
        string photo_path
        timestamp created_at
        timestamp updated_at
    }

    ADMINS {
        int id PK
        string full_name
        string email UK
        string username UK
        string password
        timestamp created_at
        timestamp updated_at
    }

    SESSIONS {
        int id PK
        string session_id UK
        string session_name
        string classroom_name
        string instructor_name
        int classroom_id FK
        string video_source
        date date
        timestamp start_time
        timestamp end_time
        string status
        real average_fps
        int total_frames
    }

    FRAME_DATA {
        int id PK
        int session_id FK
        int student_id FK
        string behavior
        real confidence
        timestamp timestamp
    }

    ANALYTICS_SNAPSHOTS {
        int id PK
        int session_id FK
        int total_students
        int attentive_count
        int distracted_count
        int using_phone_count
        real attention_percentage
        timestamp timestamp
    }

    BEHAVIOR_ANALYTICS {
        int id PK
        int session_id FK
        string behavior
        int count
        real percentage
        real avg_confidence
        timestamp timestamp
    }

    CLASSROOMS {
        int id PK
        string classroom_name UK
        string description
        string share_code
        timestamp created_at
        timestamp updated_at
    }

    CLASSROOM_STUDENTS {
        int id PK
        int classroom_id FK
        int student_id FK
        timestamp added_at
    }

    ATTENDANCE_RECORDS {
        int id PK
        string session_id
        int student_id FK
        string student_name
        string roll_number
        real confidence
        timestamp timestamp
    }

    SESSION_ATTENDANCE {
        int id PK
        string session_id
        int classroom_id FK
        int student_id FK
        string student_name
        string roll_number
        boolean is_present
        real confidence
        timestamp marked_at
    }

    LIVE_SESSIONS {
        int id PK
        string session_id UK
        string session_name
        string mode
        timestamp start_time
        timestamp end_time
        int frame_count
        string status
    }

    LIVE_DETECTIONS {
        int id PK
        string session_id FK
        string behavior
        int count
        real avg_confidence
        timestamp timestamp
    }
```

## Database Relationships Summary

```mermaid
graph TD
    A[Students Table] -->|Login Accounts| B[Authentication]
    C[Face Students Table] -->|Face Recognition| D[Attendance System]
    E[Admins Table] -->|Manage| F[System Control]
    
    G[Sessions Table] -->|Tracks| H[Monitoring Sessions]
    H -->|Generates| I[Frame Data]
    H -->|Produces| J[Analytics Snapshots]
    H -->|Creates| K[Behavior Analytics]
    
    L[Classrooms Table] -->|Organizes| M[Student Groups]
    M -->|Links| C
    M -->|Manages| N[Session Attendance]
    
    O[Live Sessions] -->|Real-time| P[Live Detections]
```

## Key Relationships

1. **User Management**
   - Students and Admins are separate tables with different privileges
   - Face_Students table specifically for face recognition (can have duplicates)

2. **Session Management**
   - Sessions belong to classrooms
   - Sessions generate multiple types of analytics data
   - Frame data tracks individual student behaviors per frame

3. **Classroom Organization**
   - Classrooms contain multiple students via junction table
   - Share codes enable student access
   - Session attendance links sessions, classrooms, and students

4. **Attendance Tracking**
   - Attendance_Records: General face recognition attendance
   - Session_Attendance: Specific to classroom sessions
   - Both track confidence scores and timestamps
