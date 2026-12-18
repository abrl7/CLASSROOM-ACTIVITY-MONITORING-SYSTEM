# Classroom Activity Monitoring System - Complete Diagrams

This directory contains comprehensive diagrams documenting the entire Classroom Activity Monitoring (CAM) System architecture, design, and workflows.

## 📋 Table of Contents

1. [System Architecture](#1-system-architecture)
2. [Entity-Relationship Diagram](#2-entity-relationship-diagram)
3. [Activity Diagrams](#3-activity-diagrams)
4. [Sequence Diagrams](#4-sequence-diagrams)
5. [Flowcharts](#5-flowcharts)
6. [Use Case Diagram](#6-use-case-diagram)
7. [Deployment Diagram](#7-deployment-diagram)
8. [Class Diagram](#8-class-diagram)
9. [State Diagrams](#9-state-diagrams)
10. [Data Flow Diagram](#10-data-flow-diagram)

---

## 1. System Architecture

**File:** [01_system_architecture.md](01_system_architecture.md)

### Contents:
- **High-Level System Architecture** - Overview of all system layers
- **Component Architecture** - Frontend and backend components
- **Technology Stack** - Complete technology mindmap

### Key Diagrams:
- Client-Server architecture with AI/ML layer
- Component interactions and dependencies
- Technology stack visualization

**Use this for:** Understanding overall system structure and technology choices

---

## 2. Entity-Relationship Diagram

**File:** [02_er_diagram.md](02_er_diagram.md)

### Contents:
- **Complete Database Schema** - All 14 tables with relationships
- **Database Relationships Summary** - Visual relationship overview
- **Key Relationships** - Detailed relationship descriptions

### Tables Documented:
- Students, Face_Students, Admins
- Sessions, Frame_Data, Analytics_Snapshots
- Classrooms, Classroom_Students
- Attendance_Records, Session_Attendance
- Live_Sessions, Live_Detections
- Behavior_Analytics

**Use this for:** Database design, schema understanding, and data modeling

---

## 3. Activity Diagrams

**File:** [03_activity_diagrams.md](03_activity_diagrams.md)

### Contents:
1. **User Registration and Login Flow** - Complete authentication workflow
2. **Live Monitoring and Behavior Detection Flow** - Real-time detection pipeline
3. **Face Recognition Attendance Flow** - Attendance marking process
4. **Student Registration for Face Recognition** - Face enrollment workflow
5. **Analytics Generation and Viewing Flow** - Analytics retrieval and display
6. **Classroom Management Flow** - Classroom CRUD operations

**Use this for:** Understanding user workflows and system processes

---

## 4. Sequence Diagrams

**File:** [04_sequence_diagrams.md](04_sequence_diagrams.md)

### Contents:
1. **User Authentication Sequence** - Login/logout interactions
2. **Live Monitoring Session Sequence** - Real-time monitoring flow
3. **Face Recognition Attendance Sequence** - Attendance marking interactions
4. **Student Face Registration Sequence** - Face enrollment process
5. **Analytics Retrieval Sequence** - Analytics data flow
6. **Behavior Detection Pipeline Sequence** - Frame-by-frame processing
7. **Classroom Management Sequence** - Classroom operations

**Use this for:** Understanding component interactions and message flow

---

## 5. Flowcharts

**File:** [05_flowcharts.md](05_flowcharts.md)

### Contents:
1. **Main Application Flow** - Application startup and routing
2. **Video Frame Processing Flow** - Frame-by-frame processing logic
3. **Behavior Classification Decision Flow** - Classification algorithm
4. **Face Recognition Matching Flow** - Face matching algorithm
5. **Session Management Flow** - Session lifecycle
6. **Database Operations Flow** - CRUD operations
7. **Error Handling Flow** - Error handling strategies

**Use this for:** Understanding algorithms and decision logic

---

## 6. Use Case Diagram

**File:** [06_use_case_diagram.md](06_use_case_diagram.md)

### Contents:
- **System Use Cases** - All system use cases organized by category
- **Detailed Use Case Descriptions** - Admin and student use cases
- **Use Case Relationships** - Includes and extends relationships
- **Actor Interactions** - Sequence of actor interactions
- **Use Case Priority Matrix** - Priority vs complexity analysis

### Categories:
- Authentication (3 use cases)
- Admin Functions (11 use cases)
- Student Functions (4 use cases)
- System Functions (7 use cases)

**Use this for:** Requirements analysis and feature planning

---

## 7. Deployment Diagram

**File:** [07_deployment_diagram.md](07_deployment_diagram.md)

### Contents:
- **System Deployment Architecture** - Complete deployment view
- **Physical Deployment View** - Hardware infrastructure
- **Software Stack Deployment** - Software layers
- **Network Topology** - Network configuration
- **Container Deployment** - Docker deployment (optional)
- **Deployment Process Flow** - Step-by-step deployment
- **Scalability Architecture** - Future scaling options
- **Security Deployment** - Security layers

**Use this for:** System deployment, infrastructure planning, and scaling

---

## 8. Class Diagram

**File:** [08_class_diagram.md](08_class_diagram.md)

### Contents:
- **Core System Classes** - Main application classes
- **AI/ML Model Classes** - Machine learning components
- **Data Models** - Data structures and DTOs
- **Utility Classes** - Helper and utility classes

### Key Classes:
- FlaskApp, User, Admin, Student
- UnifiedBehaviorDetector, BehaviorDetector3D
- YOLOTracker, FaceRecognitionSystem
- Session, Classroom, Analytics classes
- Database and utility classes

**Use this for:** Code structure, OOP design, and implementation

---

## 9. State Diagrams

**File:** [09_state_diagram.md](09_state_diagram.md)

### Contents:
1. **Monitoring Session State Diagram** - Session lifecycle states
2. **User Authentication State Diagram** - Authentication states
3. **Behavior Detection State Diagram** - Detection process states
4. **Face Recognition State Diagram** - Face recognition states
5. **Classroom Management State Diagram** - Classroom operation states
6. **Video Processing State Diagram** - Video capture states
7. **Analytics Generation State Diagram** - Analytics workflow states

**Use this for:** Understanding state transitions and system behavior

---

## 10. Data Flow Diagram

**File:** [10_data_flow_diagram.md](10_data_flow_diagram.md)

### Contents:
- **Level 0 - Context Diagram** - System boundary and external entities
- **Level 1 - Main System Processes** - Major processes and data stores
- **Level 2 - Behavior Detection Process** - Detailed detection flow
- **Level 2 - Face Recognition Process** - Detailed recognition flow
- **Level 2 - Analytics Generation Process** - Detailed analytics flow
- **Data Flow - Complete System** - End-to-end data flow
- **Data Dictionary** - Complete data element definitions
- **Data Transformation Flow** - Data transformation pipeline
- **Real-time Data Flow** - Real-time processing sequence
- **Data Volume Analysis** - Storage and volume estimates
- **Data Security Flow** - Security and encryption flow

**Use this for:** Understanding data movement, transformations, and system integration

---

## 🎯 Quick Reference Guide

### For Developers:
- **Starting Development:** Review System Architecture → Class Diagram → Flowcharts
- **Understanding Database:** Entity-Relationship Diagram
- **Implementing Features:** Activity Diagrams → Sequence Diagrams → Flowcharts
- **Debugging:** State Diagrams → Sequence Diagrams

### For Project Managers:
- **Project Overview:** System Architecture → Use Case Diagram
- **Feature Planning:** Use Case Diagram → Activity Diagrams
- **Resource Planning:** Deployment Diagram

### For System Architects:
- **Architecture Design:** System Architecture → Deployment Diagram
- **Scalability Planning:** Deployment Diagram (Scalability section)
- **Integration Planning:** Sequence Diagrams → Class Diagram

### For Database Administrators:
- **Schema Design:** Entity-Relationship Diagram
- **Query Optimization:** Database Operations Flow (in Flowcharts)

### For QA/Testers:
- **Test Case Design:** Use Case Diagram → Activity Diagrams
- **Integration Testing:** Sequence Diagrams
- **State Testing:** State Diagrams

---

## 📊 Diagram Statistics

- **Total Diagrams:** 60+
- **Total Files:** 10 markdown files
- **Diagram Types:** 10 different types
- **Coverage:** Complete system documentation

### Diagram Breakdown:
- System Architecture: 3 diagrams
- ER Diagram: 2 diagrams
- Activity Diagrams: 6 diagrams
- Sequence Diagrams: 7 diagrams
- Flowcharts: 7 diagrams
- Use Case Diagrams: 5 diagrams
- Deployment Diagrams: 8 diagrams
- Class Diagrams: 4 diagrams
- State Diagrams: 7 diagrams
- Data Flow Diagrams: 11 diagrams

---

## 🔧 Viewing the Diagrams

All diagrams are created using **Mermaid** syntax, which is supported by:

1. **GitHub** - Renders automatically in markdown files
2. **VS Code** - Install "Markdown Preview Mermaid Support" extension
3. **Mermaid Live Editor** - https://mermaid.live/
4. **Documentation Sites** - GitBook, Docusaurus, MkDocs

### Recommended Tools:
- **VS Code Extensions:**
  - Markdown Preview Mermaid Support
  - Mermaid Markdown Syntax Highlighting
  
- **Online Editors:**
  - Mermaid Live Editor: https://mermaid.live/
  - Mermaid Chart: https://www.mermaidchart.com/

---

## 📝 Diagram Conventions

### Color Coding (where applicable):
- **Green:** Success states, valid data
- **Red:** Error states, invalid data
- **Yellow:** Warning states, pending actions
- **Blue:** Information, neutral states
- **Gray:** Inactive or disabled states

### Notation:
- **Solid Lines:** Direct relationships, synchronous calls
- **Dashed Lines:** Indirect relationships, asynchronous calls
- **Arrows:** Direction of data flow or control
- **Diamonds:** Decision points
- **Rectangles:** Processes or components
- **Cylinders:** Databases or storage

---

## 🔄 Keeping Diagrams Updated

When making changes to the system:

1. **Code Changes:** Update Class Diagram and Sequence Diagrams
2. **Database Changes:** Update ER Diagram
3. **New Features:** Update Use Case Diagram and Activity Diagrams
4. **Workflow Changes:** Update Activity Diagrams and Flowcharts
5. **Deployment Changes:** Update Deployment Diagram
6. **State Changes:** Update State Diagrams

---

## 📚 Related Documentation

- **Main README:** [../../README.md](../../README.md)
- **Face Recognition Docs:** [../face_recognition_system.md](../face_recognition_system.md)
- **API Documentation:** See inline code comments in `app.py`
- **Database Schema:** See `utils/database.py`

---

## 🤝 Contributing

When adding new diagrams:

1. Follow the existing naming convention: `##_diagram_name.md`
2. Use Mermaid syntax for consistency
3. Include a description and use cases
4. Update this README with the new diagram
5. Ensure diagrams are clear and well-documented

---

## 📧 Contact

For questions about the diagrams or system architecture:
- Review the specific diagram file
- Check the main README for system overview
- Examine source code for implementation details

---

**Last Updated:** February 2026  
**Version:** 1.0  
**System:** Classroom Activity Monitoring (CAM) System

---

## 🎓 Learning Path

### Beginner:
1. System Architecture (high-level overview)
2. Use Case Diagram (understand features)
3. Activity Diagrams (understand workflows)

### Intermediate:
1. ER Diagram (understand data model)
2. Sequence Diagrams (understand interactions)
3. Flowcharts (understand algorithms)

### Advanced:
1. Class Diagram (understand code structure)
2. State Diagrams (understand state management)
3. Deployment Diagram (understand infrastructure)

---

**Happy Diagramming! 📊**
