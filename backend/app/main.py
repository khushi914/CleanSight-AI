from pathlib import Path
from typing import Optional
import shutil
import uuid
import json

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .database import connect, init_db
from .ai_service import analyze_image


BASE = Path(__file__).resolve().parent.parent
UPLOADS = BASE / "uploads"
UPLOADS.mkdir(exist_ok=True)

app = FastAPI(title="CleanSight AI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOADS)),
    name="uploads"
)


class StatusBody(BaseModel):
    status: str = Field(
        pattern="^(Reported|Verified|Assigned|In Progress|Cleaned|Verified Complete)$"
    )


@app.on_event("startup")
def startup():
    init_db()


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

    if any(w in description.lower() for w in ["large", "pile", "many", "overflow"]):
        risk += 15

    return min(risk, 100)


def priority(score):
    return (
        "Critical" if score >= 81 else
        "High" if score >= 61 else
        "Medium" if score >= 31 else
        "Low"
    )


def serialize(row):
    d = dict(row)

    d["image_url"] = (
        f"http://127.0.0.1:8000/uploads/{d.pop('image_name')}"
    )

    # Convert saved JSON into normal Python data
    if d.get("ai_results"):
        d["ai_results"] = json.loads(d["ai_results"])

    d["priority"] = priority(d["severity"])

    return d


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/reports")
def reports():
    with connect() as c:
        rows = c.execute(
            "SELECT * FROM reports ORDER BY id DESC"
        ).fetchall()

    return [serialize(r) for r in rows]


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
        "image/jpeg", "image/png", "image/webp"
    }:
        raise HTTPException(
            400,
            "Upload a JPG, PNG or WEBP image."
        )

    ext = Path(image.filename or "image.jpg").suffix.lower()

    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        ext = ".jpg"

    name = uuid.uuid4().hex + ext
    image_path = UPLOADS / name

    try:
        # Save uploaded image
        with image_path.open("wb") as f:
            shutil.copyfileobj(image.file, f)

        if image_path.stat().st_size == 0:
            raise HTTPException(400, "Uploaded image is empty.")

        # Automatically analyze image using YOLOv8 + ResNet50
        ai_results = analyze_image(str(image_path))

        # Calculate severity
        score = severity_for(category, description)

        # Save report and AI predictions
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
        print("Report creation error:", str(error))
        raise HTTPException(
            500,
            "Could not create report. Please try again."
        )


@app.patch("/api/reports/{report_id}/status")
def update_status(report_id: int, body: StatusBody):

    with connect() as c:

        cur = c.execute(
            "UPDATE reports SET status = ? WHERE id = ?",
            (body.status, report_id)
        )

        if cur.rowcount == 0:
            raise HTTPException(404, "Report not found")

        row = c.execute(
            "SELECT * FROM reports WHERE id = ?",
            (report_id,)
        ).fetchone()

    return serialize(row)


@app.post("/api/ai/analyze")
async def ai_analyze(image: UploadFile = File(...)):

    if image.content_type not in {
        "image/jpeg", "image/png", "image/webp"
    }:
        raise HTTPException(
            400,
            "Upload a JPG, PNG or WEBP image."
        )

    name = "tmp-" + uuid.uuid4().hex
    path = UPLOADS / name

    try:
        with path.open("wb") as f:
            shutil.copyfileobj(image.file, f)

        if path.stat().st_size == 0:
            raise HTTPException(400, "Uploaded image is empty.")

        return analyze_image(str(path))

    finally:
        path.unlink(missing_ok=True)