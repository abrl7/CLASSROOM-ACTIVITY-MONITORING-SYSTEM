from fastapi import FastAPI

from app.routers import classrooms, health,auth,enrollments,students,attendance,class_sessions


app = FastAPI(title="CAM System API")

app.include_router(health.router)
app.include_router(classrooms.router)
app.include_router(auth.router)
app.include_router(enrollments.router)
app.include_router(students.router)
app.include_router(attendance.router)
app.include_router(class_sessions.router)