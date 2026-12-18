# Backend (FastAPI)

The API that the React app talks to. The only part of v2 that reads or writes the database.

Planned layout (you will create these as you go):

```
backend/
  app/
    main.py        # creates the FastAPI app, includes routers
    config.py      # settings read from .env
    database.py    # SQLAlchemy engine and session
    models/        # database tables (SQLAlchemy)
    schemas/       # request/response shapes (Pydantic)
    routers/       # API routes: auth, classrooms, students, sessions
    services/      # logic that is not tied to HTTP
  alembic/         # database migrations
  tests/
  requirements.txt
  .env.example     # names of the settings, no real values
```
