# Activity Diagrams

## 1. User Registration and Login Flow

```mermaid
flowchart TD
    Start([User Visits System]) --> Choice{User Type?}
    
    Choice -->|New User| Register[Navigate to Register Page]
    Choice -->|Existing User| Login[Navigate to Login Page]
    
    Register --> SelectRole{Select Role}
    SelectRole -->|Admin| AdminReg[Fill Admin Registration Form]
    SelectRole -->|Student| StudentReg[Fill Student Registration Form]
    
    AdminReg --> ValidateAdmin{Validate Input}
    StudentReg --> ValidateStudent{Validate Input}
    
    ValidateAdmin -->|Invalid| ErrorAdmin[Show Error Message]
    ValidateStudent -->|Invalid| ErrorStudent[Show Error Message]
    
    ErrorAdmin --> AdminReg
    ErrorStudent --> StudentReg
    
    ValidateAdmin -->|Valid| HashPass1[Hash Password]
    ValidateStudent -->|Valid| HashPass2[Hash Password]
    
    HashPass1 --> SaveAdmin[Save to Admins Table]
    HashPass2 --> SaveStudent[Save to Students Table]
    
    SaveAdmin --> RegSuccess[Registration Success]
    SaveStudent --> RegSuccess
    
    RegSuccess --> Login
    
    Login --> EnterCreds[Enter Username & Password]
    EnterCreds --> SelectLoginRole{Select Role}
    
    SelectLoginRole -->|Admin| AuthAdmin[Authenticate Admin]
    SelectLoginRole -->|Student| AuthStudent[Authenticate Student]
    
    AuthAdmin --> CheckAdmin{Valid Credentials?}
    AuthStudent --> CheckStudent{Valid Credentials?}
    
    CheckAdmin -->|No| LoginError1[Show Error]
    CheckStudent -->|No| LoginError2[Show Error]
    
    LoginError1 --> EnterCreds
    LoginError2 --> EnterCreds
    
    CheckAdmin -->|Yes| CreateAdminSession[Create Admin Session]
    CheckStudent -->|Yes| CreateStudentSession[Create Student Session]
    
    CreateAdminSession --> AdminDash[Redirect to Admin Dashboard]
    CreateStudentSession --> StudentDash[Redirect to Student Dashboard]
    
    AdminDash --> End([End])
    StudentDash --> End
```

## 2. Live Monitoring and Behavior Detection Flow

```mermaid
flowchart TD
    Start([Admin Starts Monitoring]) --> SelectSource{Select Video Source}
    
    SelectSource -->|Webcam| ConfigWebcam[Select Camera ID]
    SelectSource -->|IP Camera| ConfigIP[Enter IP Address]
    SelectSource -->|Video File| ConfigFile[Select Video File]
    
    ConfigWebcam --> CreateSession[Create Monitoring Session]
    ConfigIP --> CreateSession
    ConfigFile --> CreateSession
    
    CreateSession --> InitDB[Initialize Session in Database]
    InitDB --> StartThread[Start Video Processing Thread]
    
    StartThread --> OpenVideo{Video Source<br/>Opened?}
    
    OpenVideo -->|No| ErrorVideo[Show Error Message]
    ErrorVideo --> End([End])
    
    OpenVideo -->|Yes| ReadFrame[Read Video Frame]
    
    ReadFrame --> FrameValid{Frame Valid?}
    
    FrameValid -->|No| CheckActive{Session<br/>Active?}
    FrameValid -->|Yes| DetectPersons[YOLO Person Detection]
    
    DetectPersons --> Deduplicate[Deduplicate Detections<br/>IoU Threshold]
    
    Deduplicate --> HasPersons{Persons<br/>Detected?}
    
    HasPersons -->|No| EmitFrame1[Emit Frame to UI]
    HasPersons -->|Yes| ProcessEach[Process Each Person]
    
    ProcessEach --> ExtractROI[Extract Person ROI]
    ExtractROI --> Preprocess[Preprocess Frame<br/>Crop, Resize, Normalize]
    
    Preprocess --> AddBuffer[Add to Frame Buffer]
    AddBuffer --> BufferFull{Buffer Full?<br/>16 frames}
    
    BufferFull -->|No| SkipPrediction[Mark as Analyzing]
    BufferFull -->|Yes| CNNPredict[3D CNN Prediction]
    
    CNNPredict --> PoseDetect[MediaPipe Pose Detection]
    PoseDetect --> ObjectDetect[Object Detection<br/>Phone/Book]
    
    ObjectDetect --> CombinePred[Combine Predictions<br/>CNN + Pose + Objects]
    
    CombinePred --> Smooth[Temporal Smoothing<br/>20-frame window]
    
    Smooth --> StorePred[Store Prediction]
    SkipPrediction --> StorePred
    
    StorePred --> MorePersons{More Persons?}
    
    MorePersons -->|Yes| ProcessEach
    MorePersons -->|No| DrawAnnotations[Draw Bounding Boxes<br/>& Labels]
    
    DrawAnnotations --> EmitFrame2[Emit Frame to UI<br/>via WebSocket]
    
    EmitFrame1 --> GenAnalytics[Generate Analytics]
    EmitFrame2 --> GenAnalytics
    
    GenAnalytics --> EmitAnalytics{1 Second<br/>Elapsed?}
    
    EmitAnalytics -->|Yes| SendAnalytics[Send Analytics to UI]
    EmitAnalytics -->|No| SaveSnapshot
    
    SendAnalytics --> SaveSnapshot{5 Seconds<br/>Elapsed?}
    
    SaveSnapshot -->|Yes| SaveDB[Save Analytics to Database]
    SaveSnapshot -->|No| CheckActive
    
    SaveDB --> CheckActive
    
    CheckActive -->|Yes| ReadFrame
    CheckActive -->|No| Cleanup[Release Video Capture]
    
    Cleanup --> EndSession[End Session in Database]
    EndSession --> End
```

## 3. Face Recognition Attendance Flow

```mermaid
flowchart TD
    Start([Admin Initiates Attendance]) --> CheckSession{Active<br/>Session?}
    
    CheckSession -->|No| ErrorSession[Show Error: No Active Session]
    ErrorSession --> End([End])
    
    CheckSession -->|Yes| SelectClassroom[Select Classroom]
    SelectClassroom --> GetFrame[Get Current Video Frame]
    
    GetFrame --> FrameAvail{Frame<br/>Available?}
    
    FrameAvail -->|No| ErrorFrame[Show Error: No Frame]
    ErrorFrame --> End
    
    FrameAvail -->|Yes| LoadFaces[Load Known Faces<br/>from Database]
    
    LoadFaces --> GetStudents[Get Classroom Students]
    
    GetStudents --> DetectFaces[Detect Faces in Frame<br/>ResNet-10 SSD]
    
    DetectFaces --> HasFaces{Faces<br/>Detected?}
    
    HasFaces -->|No| NoFaces[Show: No Faces Detected]
    NoFaces --> End
    
    HasFaces -->|Yes| ProcessFace[Process Each Face]
    
    ProcessFace --> ExtractFace[Extract Face ROI]
    ExtractFace --> ExtractFeatures[Extract HOG Features]
    
    ExtractFeatures --> MatchLoop[Compare with Each Student]
    
    MatchLoop --> CalcSimilarity[Calculate Cosine Similarity]
    CalcSimilarity --> CheckThreshold{Similarity > 80%<br/>Distance < 0.20?}
    
    CheckThreshold -->|No| NextStudent{More<br/>Students?}
    CheckThreshold -->|Yes| UpdateBest[Update Best Match]
    
    UpdateBest --> NextStudent
    
    NextStudent -->|Yes| MatchLoop
    NextStudent -->|No| HasMatch{Best Match<br/>Found?}
    
    HasMatch -->|No| UnknownFace[Add to Unknown Faces List]
    HasMatch -->|Yes| RecognizedFace[Add to Recognized List]
    
    RecognizedFace --> MarkPresent[Mark Student Present<br/>in Database]
    
    MarkPresent --> MoreFaces{More<br/>Faces?}
    UnknownFace --> MoreFaces
    
    MoreFaces -->|Yes| ProcessFace
    MoreFaces -->|No| GenerateReport[Generate Attendance Report]
    
    GenerateReport --> DisplayResults[Display Results to Admin]
    DisplayResults --> ShowRecognized[Show Recognized Students]
    ShowRecognized --> ShowUnknown[Show Unknown Faces]
    
    ShowUnknown --> End
```

## 4. Student Registration for Face Recognition

```mermaid
flowchart TD
    Start([Admin Registers Student Face]) --> OpenForm[Open Registration Form]
    
    OpenForm --> EnterDetails[Enter Student Name<br/>& Roll Number]
    
    EnterDetails --> UploadPhoto[Upload Student Photo]
    
    UploadPhoto --> ValidateInput{Valid Input?}
    
    ValidateInput -->|No| ShowError[Show Error Message]
    ShowError --> EnterDetails
    
    ValidateInput -->|Yes| ReadImage[Read Image File]
    
    ReadImage --> ValidImage{Valid Image?}
    
    ValidImage -->|No| ImageError[Show: Invalid Image]
    ImageError --> UploadPhoto
    
    ValidImage -->|Yes| DetectFace[Detect Face in Image<br/>ResNet-10 SSD]
    
    DetectFace --> FaceFound{Face<br/>Detected?}
    
    FaceFound -->|No| NoFaceError[Show: No Face Detected]
    NoFaceError --> UploadPhoto
    
    FaceFound -->|Yes| ExtractFeatures[Extract HOG Features]
    
    ExtractFeatures --> SavePhoto[Save Photo to File System]
    SavePhoto --> EncodeFeatures[Encode Features as BLOB]
    
    EncodeFeatures --> SaveDB[Save to face_students Table]
    
    SaveDB --> Success{Save<br/>Successful?}
    
    Success -->|No| DBError[Show Database Error]
    DBError --> End([End])
    
    Success -->|Yes| ShowSuccess[Show Success Message]
    ShowSuccess --> UpdateList[Update Student List]
    
    UpdateList --> End
```

## 5. Analytics Generation and Viewing Flow

```mermaid
flowchart TD
    Start([User Requests Analytics]) --> CheckRole{User Role?}
    
    CheckRole -->|Admin| AdminAnalytics[Access All Sessions]
    CheckRole -->|Student| StudentAnalytics[Enter Classroom Code]
    
    StudentAnalytics --> ValidateCode{Valid Code?}
    ValidateCode -->|No| CodeError[Show Error]
    CodeError --> End([End])
    
    ValidateCode -->|Yes| GetClassroomSessions[Get Classroom Sessions]
    
    AdminAnalytics --> SelectSession[Select Session]
    GetClassroomSessions --> SelectSession
    
    SelectSession --> CheckSessionType{Session Type?}
    
    CheckSessionType -->|Active| GetLiveData[Get Live Session Data]
    CheckSessionType -->|Historical| GetHistoricalData[Get Historical Data]
    
    GetLiveData --> FetchDetections[Fetch Current Detections]
    GetHistoricalData --> FetchSnapshots[Fetch Analytics Snapshots]
    
    FetchDetections --> CalcMetrics[Calculate Metrics]
    FetchSnapshots --> CalcMetrics
    
    CalcMetrics --> BehaviorDist[Calculate Behavior Distribution]
    BehaviorDist --> AttentionRate[Calculate Attention Rate]
    AttentionRate --> AvgConfidence[Calculate Avg Confidence]
    
    AvgConfidence --> GetAttendance[Get Attendance Records]
    GetAttendance --> GenerateCharts[Generate Charts<br/>Pie, Bar, Line]
    
    GenerateCharts --> DisplayDashboard[Display Analytics Dashboard]
    
    DisplayDashboard --> ShowCharts[Show Behavior Charts]
    ShowCharts --> ShowMetrics[Show Key Metrics]
    ShowMetrics --> ShowAttendance[Show Attendance List]
    
    ShowAttendance --> ExportOption{Export<br/>Requested?}
    
    ExportOption -->|Yes| ExportData[Export to CSV/PDF]
    ExportOption -->|No| End
    
    ExportData --> End
```

## 6. Classroom Management Flow

```mermaid
flowchart TD
    Start([Admin Manages Classroom]) --> Dashboard[Open Classroom Page]
    
    Dashboard --> Action{Select Action}
    
    Action -->|Create| CreateForm[Open Create Form]
    Action -->|View| ViewList[View Classroom List]
    Action -->|Delete| SelectDelete[Select Classroom to Delete]
    
    CreateForm --> EnterName[Enter Classroom Name<br/>& Description]
    EnterName --> GenerateCode[Generate Share Code]
    GenerateCode --> SaveClassroom[Save to Database]
    
    SaveClassroom --> CreateSuccess{Success?}
    CreateSuccess -->|No| CreateError[Show Error]
    CreateSuccess -->|Yes| ShowCode[Display Share Code]
    
    ShowCode --> ViewList
    CreateError --> End([End])
    
    ViewList --> SelectClassroom[Select Classroom]
    SelectClassroom --> ClassroomAction{Action?}
    
    ClassroomAction -->|Add Student| AddStudentForm[Open Add Student Form]
    ClassroomAction -->|View Students| ShowStudents[Display Student List]
    ClassroomAction -->|View Sessions| ShowSessions[Display Session History]
    ClassroomAction -->|Back| ViewList
    
    AddStudentForm --> SearchStudent[Search/Select Student]
    SearchStudent --> ValidateStudent{Student<br/>Exists?}
    
    ValidateStudent -->|No| StudentError[Show Error]
    ValidateStudent -->|Yes| CheckDuplicate{Already<br/>in Classroom?}
    
    CheckDuplicate -->|Yes| DuplicateError[Show: Already Added]
    CheckDuplicate -->|No| LinkStudent[Add to classroom_students]
    
    LinkStudent --> AddSuccess[Show Success]
    AddSuccess --> ShowStudents
    
    StudentError --> End
    DuplicateError --> End
    
    ShowStudents --> StudentAction{Action?}
    StudentAction -->|Remove| RemoveStudent[Remove from Classroom]
    StudentAction -->|Back| ViewList
    
    RemoveStudent --> ConfirmRemove{Confirm?}
    ConfirmRemove -->|No| ShowStudents
    ConfirmRemove -->|Yes| DeleteLink[Delete from classroom_students]
    
    DeleteLink --> ShowStudents
    
    ShowSessions --> SessionAction{Action?}
    SessionAction -->|View Analytics| ViewAnalytics[Show Session Analytics]
    SessionAction -->|View Attendance| ViewAttendance[Show Attendance]
    SessionAction -->|Back| ViewList
    
    ViewAnalytics --> End
    ViewAttendance --> End
    
    SelectDelete --> ConfirmDelete{Confirm<br/>Deletion?}
    ConfirmDelete -->|No| ViewList
    ConfirmDelete -->|Yes| DeleteClassroom[Delete Classroom<br/>& Related Data]
    
    DeleteClassroom --> DeleteSuccess[Show Success]
    DeleteSuccess --> ViewList
```
