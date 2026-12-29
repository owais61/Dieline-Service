from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import APP_NAME, ALLOWED_ORIGINS
from app.routers import dieline

app = FastAPI(title=APP_NAME)

# CORS is required since the .NET frontend runs on a different origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dieline.router)


@app.exception_handler(ValueError)
def invalid_box(request: Request, exc: ValueError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/preview")
def preview():
    return FileResponse(Path(__file__).parent / "static" / "preview.html")


@app.get("/")
def health_check():
    return RedirectResponse(url="/preview")
