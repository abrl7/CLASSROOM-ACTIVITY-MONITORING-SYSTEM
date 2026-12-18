# Classroom Activity Monitoring (CAM) System

Monitors student activity and takes attendance from a classroom or seminar camera.

This repository has two versions side by side, so the improvement can be compared.

| | [Version 1](v1/) | [Version 2](v2/) |
|---|---|---|
| Status | Finished (final-year defence) | In development |
| Frontend | Flask templates (HTML/JS) | React (JavaScript, Vite) |
| Backend | Flask + Flask-SocketIO | FastAPI (REST + WebSocket) |
| Database | SQLite | PostgreSQL |
| Auth | Basic session login | Hashed passwords (Argon2), JWT in httpOnly cookie, roles |
| Behaviour model | R(2+1)D-18 3D CNN + rule-based fallback | Fine-tuned detector + tracking, trained on public datasets |
| Model runs in | The web server process | A separate worker process |

- **v1** is frozen at tag `v1.0`. See [v1/README.md](v1/README.md) to run it.
- **v2** is being rebuilt from scratch. See [v2/README.md](v2/README.md) for the architecture and roadmap.
