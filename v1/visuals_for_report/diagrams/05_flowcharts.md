# Flowcharts

## 1. Main Application Flow

```mermaid
flowchart TD
    Start([Application Start]) --> InitDB[Initialize Database]
    InitDB --> MigrateTables[Migrate Tables]
    MigrateTables --> CheckIntegrity[Check DB Integrity]
    CheckIntegrity --> InitModels[Initialize AI Models]
    
    InitModels --> LoadBehavior[Load Behavior Detector]
    LoadBehavior --> LoadYOLO[Load YOLO Tracker]
    LoadYOLO --> InitFlask[Initialize Flask App]
    
    InitFlask --> InitSocketIO[Initialize SocketIO]
    InitSocketIO --> RegisterRoutes[Register Routes]
    
    RegisterRoutes --> StartServer[Start Server on Port 5000]
    StartServer --> WaitRequest[Wait for HTTP Request]
    
    WaitRequest --> RequestType{Request Type?}
    
    RequestType -->|GET /| ServeLanding[Serve Landing Page]
    RequestType -->|POST /login| HandleLogin[Handle Login]
    RequestType -->|POST /register| HandleRegister[Handle Registration]
    RequestType -->|GET /admin| ServeAdmin[Serve Admin Dashboard]
    RequestType -->|GET /student| ServeStudent[Serve Student Dashboard]
    RequestType -->|POST /start_monitoring| StartMonitoring[Start Monitoring]
    RequestType -->|POST /api/mark_attendance| MarkAttendance[Mark Attendance]
    RequestType -->|GET /api/get_analytics| GetAnalytics[Get Analytics]
    
    ServeLanding --> WaitRequest
    HandleLogin --> WaitRequest
    HandleRegister --> WaitRequest
    ServeAdmin --> WaitRequest
    ServeStudent --> WaitRequest
    StartMonitoring --> WaitRequest
    MarkAttendance --> WaitRequest
    GetAnalytics --> WaitRequest
    
    RequestType -->|Shutdown| Cleanup[Cleanup Resources]
    Cleanup --> End([Application End])
```

## 2. Video Frame Processing Flow

```mermaid
flowchart TD
    Start([Frame Received]) --> ValidFrame{Frame Valid?}
    
    ValidFrame -->|No| Skip[Skip Frame]
    Skip --> End([End])
    
    ValidFrame -->|Yes| FrameCount[Increment Frame Counter]
    FrameCount --> ProcessInterval{Process Frame?<br/>Every 2nd frame}
    
    ProcessInterval -->|No| EmitOnly[Emit Frame Only]
    EmitOnly --> End
    
    ProcessInterval -->|Yes| PersonDetection[YOLO Person Detection]
    
    PersonDetection --> Deduplicate[Deduplicate Bounding Boxes<br/>IoU Threshold: 0.5]
    
    Deduplicate --> HasPersons{Persons<br/>Detected?}
    
    HasPersons -->|No| NoPersons[Draw "No people detected"]
    NoPersons --> EmitFrame[Emit Frame via WebSocket]
    EmitFrame --> End
    
    HasPersons -->|Yes| LoopPersons[For Each Person]
    
    LoopPersons --> ExtractROI[Extract Person ROI]
    ExtractROI --> CropSquare[Center Crop to Square]
    CropSquare --> Resize[Resize to 224x224]
    Resize --> Normalize[Normalize<br/>RGB, ImageNet mean/std]
    
    Normalize --> AddToBuffer[Add to Frame Buffer]
    AddToBuffer --> CheckBuffer{Buffer Size >= 16?}
    
    CheckBuffer -->|No| SetAnalyzing[Set Status: "Analyzing..."]
    SetAnalyzing --> NextPerson
    
    CheckBuffer -->|Yes| SampleFrames[Uniform Temporal Sampling]
    SampleFrames --> CNNInference[3D CNN Inference]
    
    CNNInference --> Softmax[Apply Softmax]
    Softmax --> GetProbs[Get Class Probabilities]
    
    GetProbs --> TTA{Use TTA?}
    
    TTA -->|Yes| HorizontalFlip[Horizontal Flip]
    HorizontalFlip --> CNNInference2[CNN Inference on Flipped]
    CNNInference2 --> EnsembleAvg[Ensemble Average]
    EnsembleAvg --> CNNResult[CNN Behavior + Confidence]
    
    TTA -->|No| CNNResult
    
    CNNResult --> PoseEstimation[MediaPipe Pose Estimation]
    PoseEstimation --> AnalyzePose[Analyze Pose Angles]
    AnalyzePose --> PoseRules[Apply Pose Rules]
    PoseRules --> PoseResult[Pose Behavior + Confidence]
    
    PoseResult --> ObjectDetection[YOLO Object Detection]
    ObjectDetection --> FilterObjects[Filter by Wrist Proximity]
    FilterObjects --> ObjectResult[Detected Objects]
    
    ObjectResult --> CombinePredictions[Combine Predictions<br/>CNN: 60%, Pose: 40%]
    CombinePredictions --> ApplyObjectRules[Apply Object Rules]
    
    ApplyObjectRules --> TemporalSmoothing[Temporal Smoothing<br/>20-frame window]
    TemporalSmoothing --> MajorityVote[Majority Voting]
    MajorityVote --> FinalBehavior[Final Behavior + Confidence]
    
    FinalBehavior --> StorePrediction[Store Prediction]
    StorePrediction --> NextPerson{More Persons?}
    
    NextPerson -->|Yes| LoopPersons
    NextPerson -->|No| DrawAnnotations[Draw Bounding Boxes & Labels]
    
    DrawAnnotations --> EmitFrame
```

## 3. Behavior Classification Decision Flow

```mermaid
flowchart TD
    Start([Behavior Classification]) --> GetCNNOutput[Get CNN Output Probabilities]
    
    GetCNNOutput --> GetMaxProb[Get Max Probability Class]
    GetMaxProb --> CNNBehavior[CNN Predicted Behavior]
    
    CNNBehavior --> CheckConfidence{Confidence >=<br/>Class Threshold?}
    
    CheckConfidence -->|No| DefaultSitting1[Default to "sitting"]
    DefaultSitting1 --> End1([Return sitting])
    
    CheckConfidence -->|Yes| CheckPhone{Behavior =<br/>"using_phone"?}
    
    CheckPhone -->|No| UseCNN[Use CNN Prediction]
    UseCNN --> CombineWithPose
    
    CheckPhone -->|Yes| CheckPhoneConf{Confidence < 0.75?}
    
    CheckPhoneConf -->|No| UseCNN
    
    CheckPhoneConf -->|Yes| GetEatingProb[Get Eating Probability]
    GetEatingProb --> CompareEating{Eating Prob ><br/>85% of Phone Prob?}
    
    CompareEating -->|Yes| UseEating[Change to "eating"]
    CompareEating -->|No| UseCNN
    
    UseEating --> CombineWithPose
    
    CombineWithPose[Combine with Pose Estimation]
    CombineWithPose --> PoseEnabled{Pose<br/>Enabled?}
    
    PoseEnabled -->|No| CheckObjects
    
    PoseEnabled -->|Yes| GetPoseBehavior[Get Pose Behavior]
    GetPoseBehavior --> WeightedAvg[Weighted Average<br/>CNN: 60%, Pose: 40%]
    WeightedAvg --> CheckObjects
    
    CheckObjects[Check Detected Objects]
    CheckObjects --> HasPhone{Phone<br/>Detected?}
    
    HasPhone -->|Yes| ForcePhone[Force "using_phone"]
    ForcePhone --> ApplySmoothing
    
    HasPhone -->|No| HasBook{Book<br/>Detected?}
    
    HasBook -->|Yes| CheckReading{Current =<br/>"reading"?}
    CheckReading -->|Yes| KeepReading[Keep "reading"]
    CheckReading -->|No| CheckWriting{Current =<br/>"writing"?}
    CheckWriting -->|Yes| KeepWriting[Keep "writing"]
    CheckWriting -->|No| DefaultReading[Default to "reading"]
    
    KeepReading --> ApplySmoothing
    KeepWriting --> ApplySmoothing
    DefaultReading --> ApplySmoothing
    
    HasBook -->|No| NoObjects[No Object Rules]
    NoObjects --> ApplySmoothing
    
    ApplySmoothing[Apply Temporal Smoothing]
    ApplySmoothing --> GetHistory[Get Prediction History<br/>20 frames]
    
    GetHistory --> CountBehaviors[Count Each Behavior]
    CountBehaviors --> GetMostCommon[Get Most Common]
    
    GetMostCommon --> CheckAgreement{Agreement > 60%?}
    
    CheckAgreement -->|Yes| UseSmoothed[Use Smoothed Prediction]
    CheckAgreement -->|No| UseCurrent[Use Current Prediction]
    
    UseSmoothed --> FinalResult[Final Behavior + Confidence]
    UseCurrent --> FinalResult
    
    FinalResult --> End2([Return Result])
```

## 4. Face Recognition Matching Flow

```mermaid
flowchart TD
    Start([Face Detected]) --> ExtractROI[Extract Face ROI]
    
    ExtractROI --> ValidROI{Valid ROI?<br/>Size > 0}
    
    ValidROI -->|No| Skip[Skip Face]
    Skip --> End([End])
    
    ValidROI -->|Yes| ExtractFeatures[Extract HOG Features]
    
    ExtractFeatures --> InitVars[Initialize:<br/>best_match = None<br/>best_distance = ∞]
    
    InitVars --> GetStudents[Get Classroom Students]
    GetStudents --> LoopStudents[For Each Student]
    
    LoopStudents --> GetEncoding[Get Student Face Encoding]
    
    GetEncoding --> HasEncoding{Encoding<br/>Exists?}
    
    HasEncoding -->|No| NextStudent1
    
    HasEncoding -->|Yes| NormalizeFeatures[Normalize Features<br/>L2 Normalization]
    
    NormalizeFeatures --> NormalizeEncoding[Normalize Student Encoding<br/>L2 Normalization]
    
    NormalizeEncoding --> DotProduct[Calculate Dot Product<br/>Cosine Similarity]
    
    DotProduct --> CalcDistance[Distance = 1 - Similarity]
    
    CalcDistance --> CheckThreshold{Distance < 0.20<br/>AND<br/>Distance < best_distance?}
    
    CheckThreshold -->|Yes| UpdateBest[Update best_match<br/>Update best_distance]
    UpdateBest --> NextStudent1
    
    CheckThreshold -->|No| NextStudent1{More<br/>Students?}
    
    NextStudent1 -->|Yes| LoopStudents
    NextStudent1 -->|No| HasMatch{best_match<br/>Found?}
    
    HasMatch -->|No| UnknownFace[Mark as Unknown Face]
    UnknownFace --> EncodeBase64[Encode Face as Base64]
    EncodeBase64 --> AddToUnknown[Add to Unknown List]
    AddToUnknown --> End
    
    HasMatch -->|Yes| CalcConfidence[Calculate Confidence<br/>1 - distance/0.20]
    
    CalcConfidence --> CreateRecord[Create Recognition Record]
    CreateRecord --> AddToRecognized[Add to Recognized List]
    
    AddToRecognized --> MarkPresent[Mark Student Present in DB]
    MarkPresent --> CheckDuplicate{Already<br/>Marked?}
    
    CheckDuplicate -->|Yes| SkipDB[Skip Database Insert]
    CheckDuplicate -->|No| InsertDB[INSERT into session_attendance]
    
    SkipDB --> End
    InsertDB --> End
```

## 5. Session Management Flow

```mermaid
flowchart TD
    Start([Session Request]) --> Action{Action Type?}
    
    Action -->|Start| ValidateInput[Validate Input Parameters]
    Action -->|Stop| GetSessionID[Get Session ID]
    Action -->|Status| CheckActive[Check Active Sessions]
    
    ValidateInput --> GenerateID[Generate Unique Session ID]
    GenerateID --> CreateDBSession[Create Database Session Record]
    
    CreateDBSession --> InitSessionData[Initialize Session Data Structure]
    InitSessionData --> SetupTracking[Setup Tracking Variables]
    
    SetupTracking --> StartThread[Start Video Processing Thread]
    StartThread --> OpenVideo[Open Video Source]
    
    OpenVideo --> VideoOpened{Video<br/>Opened?}
    
    VideoOpened -->|No| ErrorVideo[Set Error Status]
    ErrorVideo --> ReturnError[Return Error Response]
    ReturnError --> End([End])
    
    VideoOpened -->|Yes| SetActive[Set Session Active = True]
    SetActive --> ReturnSuccess[Return Success Response]
    ReturnSuccess --> ProcessLoop
    
    ProcessLoop[Video Processing Loop]
    ProcessLoop --> CheckActive2{Session<br/>Active?}
    
    CheckActive2 -->|No| StopProcessing
    CheckActive2 -->|Yes| ReadFrame[Read Frame]
    
    ReadFrame --> ProcessFrame[Process Frame]
    ProcessFrame --> EmitFrame[Emit Frame to UI]
    EmitFrame --> UpdateAnalytics[Update Analytics]
    
    UpdateAnalytics --> SaveInterval{5 Seconds<br/>Elapsed?}
    
    SaveInterval -->|Yes| SaveToDB[Save to Database]
    SaveInterval -->|No| ProcessLoop
    
    SaveToDB --> ProcessLoop
    
    GetSessionID --> SessionExists{Session<br/>Exists?}
    
    SessionExists -->|No| ErrorNoSession[Return Error]
    ErrorNoSession --> End
    
    SessionExists -->|Yes| SetInactive[Set Session Active = False]
    SetInactive --> WaitThreads[Wait for Threads to Finish]
    
    WaitThreads --> StopProcessing[Stop Video Processing]
    
    StopProcessing --> ReleaseVideo[Release Video Capture]
    ReleaseVideo --> UpdateDBSession[Update Database Session<br/>Set end_time]
    
    UpdateDBSession --> CleanupSession[Cleanup Session Data]
    CleanupSession --> ReturnStopSuccess[Return Success]
    ReturnStopSuccess --> End
    
    CheckActive --> HasActive{Active<br/>Sessions?}
    
    HasActive -->|Yes| ReturnStatus[Return Session Status]
    HasActive -->|No| ReturnInactive[Return Inactive Status]
    
    ReturnStatus --> End
    ReturnInactive --> End
```

## 6. Database Operations Flow

```mermaid
flowchart TD
    Start([Database Operation]) --> OpType{Operation Type?}
    
    OpType -->|Initialize| CreateTables[Create All Tables]
    OpType -->|Insert| ValidateData[Validate Input Data]
    OpType -->|Update| CheckExists[Check Record Exists]
    OpType -->|Delete| ConfirmDelete[Confirm Deletion]
    OpType -->|Select| BuildQuery[Build SELECT Query]
    
    CreateTables --> StudentsTable[Create students Table]
    StudentsTable --> FaceStudentsTable[Create face_students Table]
    FaceStudentsTable --> AdminsTable[Create admins Table]
    AdminsTable --> SessionsTable[Create sessions Table]
    SessionsTable --> FrameDataTable[Create frame_data Table]
    FrameDataTable --> AnalyticsTable[Create analytics_snapshots Table]
    AnalyticsTable --> ClassroomsTable[Create classrooms Table]
    ClassroomsTable --> AttendanceTable[Create attendance_records Table]
    AttendanceTable --> CommitInit[Commit Transaction]
    CommitInit --> Success1[Return Success]
    Success1 --> End([End])
    
    ValidateData --> DataValid{Data Valid?}
    DataValid -->|No| ValidationError[Return Validation Error]
    ValidationError --> End
    
    DataValid -->|Yes| OpenConnection[Open DB Connection]
    OpenConnection --> BeginTransaction[Begin Transaction]
    BeginTransaction --> ExecuteInsert[Execute INSERT Statement]
    
    ExecuteInsert --> InsertSuccess{Success?}
    InsertSuccess -->|No| Rollback1[Rollback Transaction]
    Rollback1 --> InsertError[Return Error]
    InsertError --> End
    
    InsertSuccess -->|Yes| CommitInsert[Commit Transaction]
    CommitInsert --> GetLastID[Get Last Insert ID]
    GetLastID --> CloseConn1[Close Connection]
    CloseConn1 --> ReturnID[Return Record ID]
    ReturnID --> End
    
    CheckExists --> RecordExists{Record<br/>Exists?}
    RecordExists -->|No| NotFoundError[Return Not Found Error]
    NotFoundError --> End
    
    RecordExists -->|Yes| ValidateUpdate[Validate Update Data]
    ValidateUpdate --> UpdateValid{Valid?}
    
    UpdateValid -->|No| UpdateError[Return Validation Error]
    UpdateError --> End
    
    UpdateValid -->|Yes| ExecuteUpdate[Execute UPDATE Statement]
    ExecuteUpdate --> UpdateSuccess{Success?}
    
    UpdateSuccess -->|No| Rollback2[Rollback Transaction]
    Rollback2 --> UpdateFailed[Return Error]
    UpdateFailed --> End
    
    UpdateSuccess -->|Yes| CommitUpdate[Commit Transaction]
    CommitUpdate --> CloseConn2[Close Connection]
    CloseConn2 --> ReturnSuccess2[Return Success]
    ReturnSuccess2 --> End
    
    ConfirmDelete --> DeleteConfirmed{Confirmed?}
    DeleteConfirmed -->|No| CancelDelete[Cancel Operation]
    CancelDelete --> End
    
    DeleteConfirmed -->|Yes| CheckForeignKeys[Check Foreign Key Constraints]
    CheckForeignKeys --> ExecuteDelete[Execute DELETE Statement]
    
    ExecuteDelete --> DeleteSuccess{Success?}
    DeleteSuccess -->|No| Rollback3[Rollback Transaction]
    Rollback3 --> DeleteError[Return Error]
    DeleteError --> End
    
    DeleteSuccess -->|Yes| CommitDelete[Commit Transaction]
    CommitDelete --> CloseConn3[Close Connection]
    CloseConn3 --> ReturnSuccess3[Return Success]
    ReturnSuccess3 --> End
    
    BuildQuery --> AddFilters[Add WHERE Filters]
    AddFilters --> AddJoins[Add JOIN Clauses]
    AddJoins --> AddOrderBy[Add ORDER BY]
    AddOrderBy --> ExecuteSelect[Execute SELECT Statement]
    
    ExecuteSelect --> FetchResults[Fetch Results]
    FetchResults --> HasResults{Results<br/>Found?}
    
    HasResults -->|No| EmptyResult[Return Empty List]
    EmptyResult --> End
    
    HasResults -->|Yes| FormatResults[Format Results as Dict/List]
    FormatResults --> CloseConn4[Close Connection]
    CloseConn4 --> ReturnResults[Return Results]
    ReturnResults --> End
```

## 7. Error Handling Flow

```mermaid
flowchart TD
    Start([Error Occurred]) --> ErrorType{Error Type?}
    
    ErrorType -->|Video Capture| VideoCaptureError
    ErrorType -->|Model Loading| ModelLoadError
    ErrorType -->|Database| DatabaseError
    ErrorType -->|Authentication| AuthError
    ErrorType -->|Validation| ValidationError
    ErrorType -->|Network| NetworkError
    
    VideoCaptureError[Video Capture Error]
    VideoCaptureError --> LogVideoError[Log Error Details]
    LogVideoError --> RetryVideo{Retry Count < 3?}
    
    RetryVideo -->|Yes| IncrementRetry[Increment Retry Counter]
    IncrementRetry --> WaitRetry[Wait 100ms]
    WaitRetry --> RetryCapture[Retry Video Capture]
    RetryCapture --> CaptureSuccess{Success?}
    
    CaptureSuccess -->|Yes| ClearError1[Clear Error State]
    ClearError1 --> End([End])
    
    CaptureSuccess -->|No| RetryVideo
    
    RetryVideo -->|No| SetVideoError[Set Session Error State]
    SetVideoError --> NotifyUser1[Notify User via UI]
    NotifyUser1 --> StopSession1[Stop Session]
    StopSession1 --> End
    
    ModelLoadError[Model Loading Error]
    ModelLoadError --> LogModelError[Log Error with Stack Trace]
    LogModelError --> CheckCUDA{CUDA Error?}
    
    CheckCUDA -->|Yes| FallbackCPU[Fallback to CPU]
    FallbackCPU --> RetryLoad[Retry Model Load]
    RetryLoad --> LoadSuccess{Success?}
    
    LoadSuccess -->|Yes| WarnCPU[Warn: Using CPU]
    WarnCPU --> End
    
    LoadSuccess -->|No| DisableModel[Disable Model]
    DisableModel --> GracefulDegradation[Enable Graceful Degradation]
    GracefulDegradation --> NotifyUser2[Notify User]
    NotifyUser2 --> End
    
    CheckCUDA -->|No| CheckFileNotFound{File Not<br/>Found?}
    
    CheckFileNotFound -->|Yes| ShowFilePath[Show Expected Path]
    ShowFilePath --> NotifyUser3[Notify User]
    NotifyUser3 --> End
    
    CheckFileNotFound -->|No| GenericModelError[Generic Model Error]
    GenericModelError --> NotifyUser4[Notify User]
    NotifyUser4 --> End
    
    DatabaseError[Database Error]
    DatabaseError --> LogDBError[Log Error Details]
    LogDBError --> CheckLocked{Database<br/>Locked?}
    
    CheckLocked -->|Yes| WaitDB[Wait 500ms]
    WaitDB --> RetryDB[Retry Operation]
    RetryDB --> DBSuccess{Success?}
    
    DBSuccess -->|Yes| End
    DBSuccess -->|No| CheckLocked
    
    CheckLocked -->|No| CheckIntegrity{Integrity<br/>Error?}
    
    CheckIntegrity -->|Yes| RollbackTrans[Rollback Transaction]
    RollbackTrans --> NotifyUser5[Notify User]
    NotifyUser5 --> End
    
    CheckIntegrity -->|No| GenericDBError[Generic DB Error]
    GenericDBError --> NotifyUser6[Notify User]
    NotifyUser6 --> End
    
    AuthError[Authentication Error]
    AuthError --> LogAuthError[Log Auth Failure]
    LogAuthError --> InvalidCreds{Invalid<br/>Credentials?}
    
    InvalidCreds -->|Yes| IncrementAttempts[Increment Failed Attempts]
    IncrementAttempts --> CheckLockout{Attempts >= 5?}
    
    CheckLockout -->|Yes| LockAccount[Lock Account Temporarily]
    LockAccount --> NotifyLockout[Notify User: Account Locked]
    NotifyLockout --> End
    
    CheckLockout -->|No| ShowAuthError[Show Error Message]
    ShowAuthError --> End
    
    InvalidCreds -->|No| UnauthorizedAccess[Unauthorized Access]
    UnauthorizedAccess --> LogUnauth[Log Unauthorized Attempt]
    LogUnauth --> Return403[Return 403 Forbidden]
    Return403 --> End
    
    ValidationError[Validation Error]
    ValidationError --> IdentifyField[Identify Invalid Field]
    IdentifyField --> FormatMessage[Format Error Message]
    FormatMessage --> Return400[Return 400 Bad Request]
    Return400 --> End
    
    NetworkError[Network Error]
    NetworkError --> LogNetError[Log Network Error]
    LogNetError --> CheckTimeout{Timeout?}
    
    CheckTimeout -->|Yes| RetryNetwork{Retry?}
    RetryNetwork -->|Yes| RetryRequest[Retry Request]
    RetryRequest --> End
    
    RetryNetwork -->|No| NotifyTimeout[Notify User: Timeout]
    NotifyTimeout --> End
    
    CheckTimeout -->|No| ConnectionError[Connection Error]
    ConnectionError --> NotifyConnection[Notify User]
    NotifyConnection --> End
```
