# CAM System — Version 2

A rebuild of v1, written by hand to understand every layer: frontend, backend, database and the AI model.

## Architecture

```
React app (JavaScript)              frontend/
   │  REST API + WebSocket (live updates)
   ▼
FastAPI backend (Python)  ───────▶  PostgreSQL
   │  start/stop jobs   ▲ events/results
   ▼                    │
Model worker (separate Python process)   worker/
   ▲
camera / video stream
```

- **frontend/**: the screens a teacher or organiser uses. Talks only to the backend. Created in Phase 2 with `npm create vite@latest frontend -- --template react`.
- **backend/**: logins, classes, students, sessions, attendance, reports. The only part that touches the database.
- **worker/**: reads the camera, runs the models, sends events to the backend. Kept separate so heavy video work never slows the API.
- **ml/**: notebooks and scripts for training the models (run on Google Colab / Kaggle).
- **docs/**: design notes and the decision log.

## Users

- **Teacher / organiser**: logs in, manages classes and students, runs sessions, sees reports.
- **Students**: records only (name, roll number, face photos for attendance). They do not log in.

## Tools

| Tool | Version on this Mac | Used for |
|---|---|---|
| Python | 3.11 (3.12 recommended for v2) | backend, worker, ml |
| Node.js / npm | 24 / 11 | frontend |
| PostgreSQL | 19 (running on port 5432) | database |
| Google Colab / Kaggle | — | GPU training |

## Roadmap

Tick items off as you finish them.

### Phase 0 — Setup
- [x] Move v1 into `v1/` and tag it `v1.0`
- [x] Create the `v2/` folder layout
- [ ] Create a Postgres user and database for v2 (`cam_v2`)

### Phase 1 — Backend (FastAPI + PostgreSQL)
- [ ] Hello-world FastAPI app, run with uvicorn, explore `/docs`
- [ ] Settings from `.env` (database URL, secret key)
- [ ] Connect to Postgres with SQLAlchemy; first table with Alembic migration
- [ ] Database design: users, classrooms, students, sessions, attendance, behaviour events
- [ ] Auth: register/login, Argon2 password hashing, JWT in httpOnly cookie, `get_current_user` dependency
- [ ] CRUD routes for classrooms and students, with Pydantic validation
- [ ] Tests with pytest

### Phase 2 — Frontend (React)
- [ ] Vite + React project, routing, layout
- [ ] Login page and protected routes
- [ ] Classrooms and students pages (list, create, edit)
- [ ] Session page and reports page

### Phase 3 — Deep learning basics (in parallel with 1–2)
- [ ] PyTorch basics: tensors, training loop, train/val/test split
- [ ] Transfer learning on a small image dataset
- [ ] Object detection with YOLO; evaluation metrics (precision, recall, mAP)

### Phase 4 — Train model v2
- [ ] Choose behaviours a camera can really see; pick public dataset(s), check licences
- [ ] Split by video/scene (no leakage), keep a separate real-life test set
- [ ] Fine-tune, evaluate, compare with v1 on the same test set

### Phase 5 — AI worker
- [ ] Read webcam / video / network stream
- [ ] Detection + tracking + behaviour per student
- [ ] Face embeddings for attendance
- [ ] Send events to the backend

### Phase 6 — Integration
- [ ] Start/stop a live session from the UI
- [ ] Live updates over WebSocket
- [ ] Attendance and analytics reports

### Phase 7 — Finish
- [ ] v1 vs v2 comparison (accuracy, speed, usability)
- [ ] Deployment
