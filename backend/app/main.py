
from pathlib import Path
from typing import Optional
import shutil
import uuid
import json
import os

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .database import connect, init_db
from .ai_service import analyze_image


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

BASE = Path(__file__).resolve().parent.parent

# Use persistent storage on Render when configured.
STORAGE_DIR = Path(
    os.getenv("STORAGE_DIR", str(BASE))
)

UPLOADS = STORAGE_DIR / "uploads"
UPLOADS.mkdir(parents=True, exist_ok=True)


app = FastAPI(
    title="CleanSight AI API",
    description="AI-powered smart city waste monitoring system",
    version="1.0.0"
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

origins = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174"
]

# Add deployed frontend URL through Render environment variables.
frontend_url = os.getenv("FRONTEND_URL", "")

if frontend_url:
    origins.append(frontend_url.rstrip("/"))

# Support multiple frontend origins if required.
extra_origins = os.getenv("CORS_ORIGINS", "")

if extra_origins:
    origins.extend([
        origin.strip().rstrip("/")
        for origin in extra_origins.split(",")
        if origin.strip()
    ])

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


# --------------------------------------------------
# STATIC IMAGE UPLOADS
# --------------------------------------------------

app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOADS)),
    name="uploads"
)


# --------------------------------------------------
# STATUS MODEL
# --------------------------------------------------

class StatusBody(BaseModel):
    status: str = Field(
        pattern="^(Reported|Verified|Assigned|In Progress|Cleaned|Verified Complete)$"
    )


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

@app.on_event("startup")
def startup():
    init_db()


# --------------------------------------------------
# SEVERITY CALCULATION
# --------------------------------------------------

def severity_for(category, description):

    risk = {
        "Battery": 85,
        "Biological": 80,
        "Glass": 65,
        "Trash": 45,
        "Metal": 40,
        "Plastic": 35,
        "Unclassified": 30,
        "Paper": 20,
        "Cardboard": 20,
        "Clothes": 15,
        "Shoes": 15
    }.get(category, 30)

    if any(
        word in description.lower()
        for word in ["large", "pile", "many", "overflow"]
    ):
        risk += 15

    return min(risk, 100)


def priority(score):

    return (
        "Critical" if score >= 81 else
        "High" if score >= 61 else
        "Medium" if score >= 31 else
        "Low"
    )


# --------------------------------------------------
# REPORT SERIALIZATION
# --------------------------------------------------

def serialize(row):

    d = dict(row)

    image_name = d.pop("image_name")

    # Relative URL works with local and deployed backend.
    d["image_url"] = f"/uploads/{image_name}"

    if d.get("ai_results"):
        d["ai_results"] = json.loads(d["ai_results"])

    d["priority"] = priority(d["severity"])

    return d


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/")
def root():

    return {
        "message": "Welcome to CleanSight AI API",
        "status": "running"
    }


@app.get("/api/health")
def health():

    return {
        "status": "ok",
        "service": "CleanSight AI API"
    }


# --------------------------------------------------
# GET ALL REPORTS
# --------------------------------------------------

@app.get("/api/reports")
def reports():

    with connect() as c:

        rows = c.execute(
            "SELECT * FROM reports ORDER BY id DESC"
        ).fetchall()

    return [
        serialize(row)
        for row in rows
    ]


# --------------------------------------------------
# CREATE REPORT + AUTOMATIC AI ANALYSIS
# --------------------------------------------------

@app.post("/api/reports")
async def create_report(

    title: str = Form(...),
    description: str = Form(""),
    category: str = Form("Unclassified"),

    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),

    image: UploadFile = File(...)

):

    if image.content_type not in {
        "image/jpeg",
        "image/png",
        "image/webp"
    }:

        raise HTTPException(
            status_code=400,
            detail="Upload a JPG, PNG or WEBP image."
        )

    ext = Path(
        image.filename or "image.jpg"
    ).suffix.lower()

    if ext not in {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp"
    }:
        ext = ".jpg"

    name = uuid.uuid4().hex + ext

    image_path = UPLOADS / name

    try:

        # Save uploaded image.
        with image_path.open("wb") as f:
            shutil.copyfileobj(image.file, f)

        if image_path.stat().st_size == 0:

            raise HTTPException(
                status_code=400,
                detail="Uploaded image is empty."
            )

        # Automatically analyze image.
        ai_results = analyze_image(
            str(image_path)
        )

        # Calculate severity.
        score = severity_for(
            category,
            description
        )

        # Save report and AI predictions.
        with connect() as c:

            cur = c.execute(
                """
                INSERT INTO reports
                (
                    title,
                    description,
                    category,
                    latitude,
                    longitude,
                    image_name,
                    severity,
                    ai_results
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title,
                    description,
                    category,
                    latitude,
                    longitude,
                    name,
                    score,
                    json.dumps(ai_results)
                )
            )

            row = c.execute(
                "SELECT * FROM reports WHERE id = ?",
                (cur.lastrowid,)
            ).fetchone()

        return serialize(row)

    except HTTPException:

        image_path.unlink(missing_ok=True)
        raise

    except Exception as error:

        image_path.unlink(missing_ok=True)

        print(
            "Report creation error:",
            str(error)
        )

        raise HTTPException(
            status_code=500,
            detail="Could not create report. Please try again."
        )


# --------------------------------------------------
# UPDATE REPORT STATUS
# --------------------------------------------------

@app.patch("/api/reports/{report_id}/status")
def update_status(
    report_id: int,
    body: StatusBody
):

    with connect() as c:

        cur = c.execute(
            """
            UPDATE reports
            SET status = ?
            WHERE id = ?
            """,
            (
                body.status,
                report_id
            )
        )

        if cur.rowcount == 0:

            raise HTTPException(
                status_code=404,
                detail="Report not found"
            )

        row = c.execute(
            "SELECT * FROM reports WHERE id = ?",
            (report_id,)
        ).fetchone()

    return serialize(row)


# --------------------------------------------------
# INDIVIDUAL AI IMAGE ANALYSIS
# --------------------------------------------------

@app.post("/api/ai/analyze")
async def ai_analyze(
    image: UploadFile = File(...)
):

    if image.content_type not in {
        "image/jpeg",
        "image/png",
        "image/webp"
    }:

        raise HTTPException(
            status_code=400,
            detail="Upload a JPG, PNG or WEBP image."
        )

    name = "tmp-" + uuid.uuid4().hex

    path = UPLOADS / name

    try:

        with path.open("wb") as f:
            shutil.copyfileobj(image.file, f)

        if path.stat().st_size == 0:

            raise HTTPException(
                status_code=400,
                detail="Uploaded image is empty."
            )

        return analyze_image(
            str(path)
        )

    finally:

        path.unlink(missing_ok=True)
