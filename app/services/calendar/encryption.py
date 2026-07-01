from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from ...config import settings


def _fernet() -> Fernet:
    key = settings.CALENDAR_ENCRYPTION_KEY
    if not key:
        raise HTTPException(status_code=500, detail="Calendar encryption key not configured")
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        raise HTTPException(status_code=500, detail="Failed to decrypt calendar credential")
