"""
Physio sheet capture + Claude-powered analysis.

Flow per spec (Feature_ Physio Sheet Image Analysis):
1. Caregiver uploads physio sheet image  → POST /physio/upload  (any tier)
2. Image is stored privately. Free users can SEE that it's saved but can't read AI output.
3. Premium users get POST /physio/{id}/analyze which returns a JSON-shaped list of
   recommendations that map sheet entries → gentle wellness movements.

The Claude prompt is wellness-not-clinical and must include the disclaimer.
"""
import os
import uuid
import base64
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import Column, String, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from anthropic import AsyncAnthropic

from ..database import get_db
from ..models.base import Base
from ..dependencies import get_current_user
from ..models.user import User
from ..models.organization import SubscriptionStatus


# ── Model ────────────────────────────────────────────────────────────────────
class PhysioSheet(Base):
    __tablename__ = "physio_sheets"
    id = Column(PgUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(PgUUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    content_type = Column(String(64), nullable=False)
    storage_key = Column(String(512), nullable=False)
    size_bytes = Column(String(32), nullable=False)
    summary = Column(Text, nullable=True)
    recommendations_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    analyzed_at = Column(DateTime(timezone=True), nullable=True)


# ── Storage (S3 if configured, else local) ───────────────────────────────────
def _store_bytes(key: str, data: bytes, content_type: str) -> str:
    bucket = os.getenv("AWS_S3_BUCKET")
    if bucket:
        import boto3
        s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION", "ca-central-1"))
        s3.put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type,
                      ServerSideEncryption="AES256")
        return f"s3://{bucket}/{key}"
    # Local fallback for development
    base = os.getenv("LOCAL_UPLOAD_DIR", "/tmp/stride_uploads")
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, key.replace("/", "_"))
    with open(path, "wb") as f:
        f.write(data)
    return f"file://{path}"


def _read_bytes(storage_key: str) -> bytes:
    if storage_key.startswith("s3://"):
        import boto3
        _, _, rest = storage_key.partition("s3://")
        bucket, _, key = rest.partition("/")
        s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION", "ca-central-1"))
        obj = s3.get_object(Bucket=bucket, Key=key)
        return obj["Body"].read()
    if storage_key.startswith("file://"):
        with open(storage_key[len("file://"):], "rb") as f:
            return f.read()
    raise RuntimeError(f"Unknown storage_key scheme: {storage_key}")


# ── Schemas ──────────────────────────────────────────────────────────────────
class UploadResponse(BaseModel):
    id: uuid.UUID
    status: str


class AnalyzeResponse(BaseModel):
    summary: str
    recommendations: list[str]


router = APIRouter(prefix="/physio", tags=["Physio"])


# ── Endpoints ────────────────────────────────────────────────────────────────
@router.post("/upload", response_model=UploadResponse, status_code=201,
             summary="Upload a physio sheet image (stored privately)")
async def upload_physio_sheet(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Must match what Claude's `image` content block can actually analyze (see analyze_sheet below) —
    # PDF/HEIC uploads were previously accepted here but always failed at analysis time.
    if file.content_type not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
        raise HTTPException(400, "Unsupported file type — please upload a JPEG, PNG, GIF, or WEBP image")
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(400, "File exceeds 10MB limit")

    key = f"physio/{current_user.id}/{uuid.uuid4()}-{file.filename}"
    storage_key = _store_bytes(key, data, file.content_type)

    sheet = PhysioSheet(
        user_id=current_user.id,
        filename=file.filename or "physio.jpg",
        content_type=file.content_type,
        storage_key=storage_key,
        size_bytes=str(len(data)),
    )
    db.add(sheet)
    db.commit()
    db.refresh(sheet)
    return UploadResponse(id=sheet.id, status="saved")


CLAUDE_SYSTEM = (
    "You are a wellness mapper for Stride, an app for older adults. "
    "You will be shown a photo of a physiotherapy sheet that a senior's "
    "physiotherapist has prepared. Your job is to read the sheet, then "
    "translate each prescribed exercise into a GENTLE WELLNESS MOVEMENT "
    "that the senior can do at home as part of a daily 1-minute Stride. "
    "Strides are NOT clinical exercises. They are gentle, low-intensity, "
    "feel-good wellness movements. Always defer to the physiotherapist's "
    "direct guidance for clinical treatment. Output strict JSON with two "
    "keys: \"summary\" (one short sentence describing the sheet) and "
    "\"recommendations\" (an array of 3 to 6 short strings, each a single "
    "movement the user should try, written in plain warm language)."
)


@router.post("/{sheet_id}/analyze", response_model=AnalyzeResponse,
             summary="Analyze physio sheet via Claude (premium only)")
async def analyze_sheet(
    sheet_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sheet = db.query(PhysioSheet).filter(PhysioSheet.id == sheet_id).first()
    if not sheet or sheet.user_id != current_user.id:
        raise HTTPException(404, "Not found")

    # Paywall: only premium-tier users may run analysis
    org = current_user.organization if current_user.organization_id else None
    if not org or org.subscription_status != SubscriptionStatus.ACTIVE:
        raise HTTPException(402, "Premium subscription required to analyze your physio sheet")

    if sheet.recommendations_json:
        return AnalyzeResponse(
            summary=sheet.summary or "",
            recommendations=json.loads(sheet.recommendations_json),
        )

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(500, "Claude API not configured")

    image_b64 = base64.b64encode(_read_bytes(sheet.storage_key)).decode()

    client = AsyncAnthropic(api_key=api_key)
    try:
        response = await client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            system=[{
                "type": "text",
                "text": CLAUDE_SYSTEM,
                "cache_control": {"type": "ephemeral"},
            }],
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image", "source": {
                        "type": "base64", "media_type": sheet.content_type, "data": image_b64,
                    }},
                    {"type": "text", "text": (
                        "Read this physio sheet and return JSON with summary + recommendations. "
                        "Remember: gentle wellness movements only, not clinical exercises."
                    )},
                ],
            }],
        )
    except Exception as e:
        raise HTTPException(502, f"Claude API error: {str(e)[:200]}")

    text = "".join(b.text for b in response.content if b.type == "text")
    try:
        # Trim accidental markdown fences
        cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(cleaned)
        summary = str(parsed.get("summary", "")).strip()
        recs = [str(x).strip() for x in parsed.get("recommendations", []) if str(x).strip()]
    except Exception:
        summary = "Your physio sheet has been analyzed."
        recs = [text.strip()[:200]] if text.strip() else []

    sheet.summary = summary
    sheet.recommendations_json = json.dumps(recs)
    sheet.analyzed_at = datetime.now(timezone.utc)
    db.commit()

    return AnalyzeResponse(summary=summary, recommendations=recs)


@router.get("/mine", summary="List my uploaded physio sheets")
def list_mine(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(PhysioSheet).filter(PhysioSheet.user_id == current_user.id).order_by(
        PhysioSheet.created_at.desc()
    ).all()
    return [
        {
            "id": str(r.id),
            "filename": r.filename,
            "size_bytes": r.size_bytes,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "analyzed": bool(r.recommendations_json),
        }
        for r in rows
    ]
