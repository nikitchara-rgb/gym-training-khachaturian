from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.db import init_db
from app.routers import auth, profile, setup, dashboard, history, exercises

app = FastAPI(title='Контроль силовых тренировок')

app.mount(
    '/static',
    StaticFiles(directory=str(Path(__file__).parent / 'static')),
    name='static'
)

app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(setup.router)
app.include_router(dashboard.router)
app.include_router(history.router)
app.include_router(exercises.router)

init_db()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)