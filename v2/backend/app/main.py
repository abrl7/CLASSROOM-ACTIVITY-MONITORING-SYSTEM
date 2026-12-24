from fastapi import FastAPI

from app.routers import classrooms, health,auth


app = FastAPI(title="CAM System API")

app.include_router(health.router)
app.include_router(classrooms.router)
app.include_router(auth.router)