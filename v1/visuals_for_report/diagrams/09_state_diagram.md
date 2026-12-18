# State Diagrams

## 1. Monitoring Session State Diagram

```mermaid
stateDiagram-v2
    [*] --> Idle
    
    Idle --> Initializing : Start Monitoring
    
    Initializing --> ConfiguringSource : Validate Input
    ConfiguringSource --> OpeningVideo : Select Source
    
    OpeningVideo --> Error : Video Open Failed
    OpeningVideo --> Active : Video Opened
    
    Active --> Processing : Frame Available
    Processing --> Detecting : Process Frame
    Detecting --> Tracking : Persons Detected
    Tracking --> Classifying : Track Persons
    Classifying --> Annotating : Classify Behaviors
    Annotating --> Streaming : Draw Annotations
    Streaming --> Active : Emit Frame
    
    Active --> AnalyticsUpdate : 1 Second Elapsed
    AnalyticsUpdate --> Active : Send Analytics
    
    Active --> DatabaseSave : 5 Seconds Elapsed
    DatabaseSave --> Active : Save Snapshot
    
    Active --> Stopping : Stop Request
    Stopping --> Cleanup : Set Inactive
    Cleanup --> Finalizing : Release Resources
    Finalizing --> Completed : Update Database
    
    Error --> Idle : Reset
    Completed --> [*]
    
    note right of Active
        Main processing loop
        Handles frame processing
        and real-time updates
    end note
    
    note right of Error
        Error states include:
        - Video capture failure
        - Model loading error
        - Database error
    end note
```

## 2. User Authentication State Diagram

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    
    Anonymous --> RegisterForm : Click Register
    Anonymous --> LoginForm : Click Login
    
    RegisterForm --> Validating : Submit Form
    Validating --> RegisterError : Invalid Input
    RegisterError --> RegisterForm : Show Error
    
    Validating --> CreatingAccount : Valid Input
    CreatingAccount --> AccountCreated : Success
    CreatingAccount --> RegisterError : Database Error
    
    AccountCreated --> LoginForm : Redirect to Login
    
    LoginForm --> Authenticating : Submit Credentials
    Authenticating --> LoginError : Invalid Credentials
    LoginError --> LoginForm : Show Error
    
    Authenticating --> CheckingRole : Valid Credentials
    CheckingRole --> AdminSession : Role = Admin
    CheckingRole --> StudentSession : Role = Student
    
    AdminSession --> AdminDashboard : Create Session
    StudentSession --> StudentDashboard : Create Session
    
    AdminDashboard --> AdminActive : Load Dashboard
    StudentDashboard --> StudentActive : Load Dashboard
    
    AdminActive --> AdminActive : Perform Actions
    StudentActive --> StudentActive : Perform Actions
    
    AdminActive --> LoggingOut : Click Logout
    StudentActive --> LoggingOut : Click Logout
    
    LoggingOut --> SessionDestroyed : Clear Session
    SessionDestroyed --> Anonymous : Redirect to Home
    
    AdminActive --> SessionExpired : Timeout
    StudentActive --> SessionExpired : Timeout
    SessionExpired --> Anonymous : Clear Session
    
    note right of Authenticating
        Password verification
        using bcrypt hashing
    end note
```

## 3. Behavior Detection State Diagram

```mermaid
stateDiagram-v2
    [*] --> Idle
    
    Idle --> FrameReceived : New Frame
    
    FrameReceived --> PersonDetection : Process Frame
    
    PersonDetection --> NoPersons : No Detections
    PersonDetection --> PersonsFound : Persons Detected
    
    NoPersons --> FrameReceived : Wait Next Frame
    
    PersonsFound --> ExtractingROI : For Each Person
    
    ExtractingROI --> Preprocessing : Extract Region
    Preprocessing --> BufferUpdate : Normalize Frame
    
    BufferUpdate --> BufferIncomplete : Buffer < 16 frames
    BufferUpdate --> BufferReady : Buffer >= 16 frames
    
    BufferIncomplete --> Analyzing : Set Status
    Analyzing --> NextPerson : Skip Prediction
    
    BufferReady --> CNNInference : Sample Frames
    CNNInference --> PoseEstimation : Get CNN Prediction
    PoseEstimation --> ObjectDetection : Get Pose Prediction
    ObjectDetection --> CombiningPredictions : Detect Objects
    
    CombiningPredictions --> ApplyingRules : Weighted Average
    ApplyingRules --> TemporalSmoothing : Apply Object Rules
    
    TemporalSmoothing --> BehaviorDetermined : Majority Vote
    
    BehaviorDetermined --> NextPerson : Store Prediction
    
    NextPerson --> ExtractingROI : More Persons
    NextPerson --> AllProcessed : No More Persons
    
    AllProcessed --> DrawingAnnotations : All Persons Done
    DrawingAnnotations --> EmittingFrame : Add Labels
    EmittingFrame --> FrameReceived : Send to UI
    
    note right of CNNInference
        3D CNN processes
        16-frame sequence
        with TTA
    end note
    
    note right of TemporalSmoothing
        20-frame window
        Majority voting
        Reduces jitter
    end note
```

## 4. Face Recognition State Diagram

```mermaid
stateDiagram-v2
    [*] --> Idle
    
    Idle --> AttendanceRequest : Mark Attendance
    
    AttendanceRequest --> ValidatingSession : Check Session
    
    ValidatingSession --> SessionInvalid : No Active Session
    ValidatingSession --> LoadingFaces : Valid Session
    
    SessionInvalid --> Idle : Show Error
    
    LoadingFaces --> FaceDetection : Load Known Faces
    
    FaceDetection --> NoFaces : No Faces Detected
    FaceDetection --> FacesFound : Faces Detected
    
    NoFaces --> Idle : Show Message
    
    FacesFound --> ProcessingFace : For Each Face
    
    ProcessingFace --> ExtractingFeatures : Extract ROI
    ExtractingFeatures --> Matching : Compute HOG
    
    Matching --> ComparingStudents : For Each Student
    
    ComparingStudents --> CalculatingSimilarity : Get Encoding
    CalculatingSimilarity --> CheckingThreshold : Cosine Similarity
    
    CheckingThreshold --> UpdateBestMatch : Distance < 0.20
    CheckingThreshold --> NextStudent : Distance >= 0.20
    
    UpdateBestMatch --> NextStudent : Update Best
    
    NextStudent --> ComparingStudents : More Students
    NextStudent --> MatchEvaluation : All Compared
    
    MatchEvaluation --> Recognized : Match Found
    MatchEvaluation --> Unknown : No Match
    
    Recognized --> MarkingPresent : Add to Recognized
    MarkingPresent --> CheckDuplicate : Save to DB
    
    CheckDuplicate --> AlreadyMarked : Duplicate Entry
    CheckDuplicate --> AttendanceRecorded : New Entry
    
    AlreadyMarked --> NextFace : Skip
    AttendanceRecorded --> NextFace : Success
    
    Unknown --> AddingUnknown : Add to Unknown List
    AddingUnknown --> NextFace : Encode as Base64
    
    NextFace --> ProcessingFace : More Faces
    NextFace --> GeneratingReport : All Faces Done
    
    GeneratingReport --> DisplayingResults : Create Report
    DisplayingResults --> Idle : Show to User
    
    note right of Matching
        HOG feature extraction
        Cosine similarity
        Threshold: 80%
    end note
```

## 5. Classroom Management State Diagram

```mermaid
stateDiagram-v2
    [*] --> ViewingList
    
    ViewingList --> CreatingClassroom : Click Create
    ViewingList --> SelectingClassroom : Click Classroom
    ViewingList --> DeletingClassroom : Click Delete
    
    CreatingClassroom --> EnteringDetails : Open Form
    EnteringDetails --> ValidatingInput : Submit Form
    
    ValidatingInput --> InputError : Invalid Data
    ValidatingInput --> GeneratingCode : Valid Data
    
    InputError --> EnteringDetails : Show Error
    
    GeneratingCode --> SavingClassroom : Generate Share Code
    SavingClassroom --> ClassroomCreated : Save to DB
    SavingClassroom --> SaveError : Database Error
    
    SaveError --> EnteringDetails : Show Error
    
    ClassroomCreated --> ViewingList : Show Success
    
    SelectingClassroom --> ClassroomView : Load Classroom
    
    ClassroomView --> AddingStudent : Click Add Student
    ClassroomView --> ViewingStudents : View Students
    ClassroomView --> ViewingSessions : View Sessions
    ClassroomView --> ViewingList : Back
    
    AddingStudent --> SearchingStudent : Open Form
    SearchingStudent --> ValidatingStudent : Select Student
    
    ValidatingStudent --> StudentNotFound : Not Found
    ValidatingStudent --> CheckingDuplicate : Found
    
    StudentNotFound --> SearchingStudent : Show Error
    
    CheckingDuplicate --> AlreadyAdded : Duplicate
    CheckingDuplicate --> LinkingStudent : Not Duplicate
    
    AlreadyAdded --> SearchingStudent : Show Error
    
    LinkingStudent --> StudentAdded : Save Link
    StudentAdded --> ViewingStudents : Show Success
    
    ViewingStudents --> RemovingStudent : Click Remove
    ViewingStudents --> ClassroomView : Back
    
    RemovingStudent --> ConfirmingRemoval : Confirm Dialog
    ConfirmingRemoval --> RemovalCancelled : Cancel
    ConfirmingRemoval --> DeletingLink : Confirm
    
    RemovalCancelled --> ViewingStudents : Back
    DeletingLink --> StudentRemoved : Delete from DB
    StudentRemoved --> ViewingStudents : Update List
    
    ViewingSessions --> ViewingAnalytics : Select Session
    ViewingSessions --> ClassroomView : Back
    
    ViewingAnalytics --> ViewingSessions : Back
    
    DeletingClassroom --> ConfirmingDeletion : Confirm Dialog
    ConfirmingDeletion --> DeletionCancelled : Cancel
    ConfirmingDeletion --> DeletingData : Confirm
    
    DeletionCancelled --> ViewingList : Back
    
    DeletingData --> ClassroomDeleted : Cascade Delete
    ClassroomDeleted --> ViewingList : Update List
```

## 6. Video Processing State Diagram

```mermaid
stateDiagram-v2
    [*] --> Closed
    
    Closed --> Opening : Open Video Source
    
    Opening --> OpenFailed : Open Error
    Opening --> Opened : Success
    
    OpenFailed --> Closed : Release Resources
    
    Opened --> Reading : Read Frame
    
    Reading --> ReadFailed : Read Error
    Reading --> FrameAvailable : Frame Read
    
    ReadFailed --> RetryReading : Retry < 3
    ReadFailed --> Closing : Retry >= 3
    
    RetryReading --> Reading : Wait 100ms
    
    FrameAvailable --> Validating : Check Frame
    
    Validating --> InvalidFrame : Frame Invalid
    Validating --> ValidFrame : Frame Valid
    
    InvalidFrame --> Reading : Skip Frame
    
    ValidFrame --> Processing : Process Frame
    
    Processing --> ProcessingError : Error Occurred
    Processing --> Processed : Success
    
    ProcessingError --> Reading : Log Error, Continue
    
    Processed --> Encoding : Encode Frame
    Encoding --> Emitting : Emit to UI
    Emitting --> Reading : Continue
    
    Reading --> Closing : Stop Request
    Closing --> Releasing : Close Capture
    Releasing --> Closed : Cleanup
    
    note right of Reading
        Main video loop
        Reads frames continuously
        until stop requested
    end note
    
    note right of ProcessingError
        Graceful degradation
        Log error but continue
        processing next frame
    end note
```

## 7. Analytics Generation State Diagram

```mermaid
stateDiagram-v2
    [*] --> Idle
    
    Idle --> AnalyticsRequest : Request Analytics
    
    AnalyticsRequest --> CheckingSource : Validate Request
    
    CheckingSource --> LiveSession : Active Session
    CheckingSource --> HistoricalSession : Historical Session
    CheckingSource --> InvalidRequest : Invalid
    
    InvalidRequest --> Idle : Return Error
    
    LiveSession --> FetchingDetections : Get Current Data
    FetchingDetections --> CalculatingLive : Process Detections
    
    CalculatingLive --> CountingBehaviors : Count Each Behavior
    CountingBehaviors --> CalculatingMetrics : Calculate Percentages
    CalculatingMetrics --> LiveAnalyticsReady : Compute Attention
    
    HistoricalSession --> FetchingSnapshots : Query Database
    FetchingSnapshots --> FetchingBehaviors : Get Snapshots
    FetchingBehaviors --> FetchingAttendance : Get Behaviors
    FetchingAttendance --> AggregatingData : Get Attendance
    
    AggregatingData --> CalculatingHistorical : Aggregate Data
    CalculatingHistorical --> HistoricalAnalyticsReady : Calculate Metrics
    
    LiveAnalyticsReady --> GeneratingCharts : Format Data
    HistoricalAnalyticsReady --> GeneratingCharts : Format Data
    
    GeneratingCharts --> CreatingVisualizations : Prepare Chart Data
    CreatingVisualizations --> AnalyticsComplete : Create JSON
    
    AnalyticsComplete --> SendingResponse : Send to Client
    SendingResponse --> Idle : Response Sent
    
    note right of CalculatingMetrics
        Metrics include:
        - Attention percentage
        - Behavior distribution
        - Average confidence
        - Student count
    end note
```
