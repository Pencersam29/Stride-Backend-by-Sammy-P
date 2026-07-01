from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from .config import settings
from .routers import (
    auth, organizations, divisions, users, admins, assignments,
    exercises, brain_games, strides, badges, leaderboard, quiz,
    invitations, privacy, dashboard, webhooks, family_sharing,
)
from .routers import recommendations
from .routers import billing, physio
from .routers import caregiver_calendar

limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="Stride API",
    description=(
        "Personalized wellness platform for older adults. "
        "All data is stored in Canada (AWS ca-central-1) under PIPEDA and Quebec Law 25."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(admins.router)
app.include_router(organizations.router)
app.include_router(divisions.router)
app.include_router(assignments.router)
app.include_router(exercises.router)
app.include_router(brain_games.router)
app.include_router(strides.router)
app.include_router(badges.router)
app.include_router(leaderboard.router)
app.include_router(quiz.router)
app.include_router(invitations.router)
app.include_router(privacy.router)
app.include_router(dashboard.router)
app.include_router(webhooks.router)
app.include_router(family_sharing.router)
app.include_router(recommendations.router)
app.include_router(billing.router)
app.include_router(physio.router)
app.include_router(caregiver_calendar.router)


@app.get("/", include_in_schema=False)
def root():
    return {"service": "Stride API", "version": "1.0.0", "docs": "/docs"}


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
