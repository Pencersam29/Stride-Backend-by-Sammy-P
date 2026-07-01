from datetime import datetime, timezone, timedelta

from botocore.signers import CloudFrontSigner
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.backends import default_backend

from ..config import settings


def _make_rsa_signer(pem: str):
    """Return a signer callable that CloudFrontSigner expects."""
    private_key = serialization.load_pem_private_key(
        pem.encode(),
        password=None,
        backend=default_backend(),
    )

    def signer(message: bytes) -> bytes:
        return private_key.sign(message, padding.PKCS1v15(), hashes.SHA1())

    return signer


def generate_video_url(s3_key: str) -> str:
    """Generate a signed CloudFront URL for the given S3 object key, valid for VIDEO_URL_EXPIRY_SECONDS."""
    pem = settings.CLOUDFRONT_PRIVATE_KEY.replace("\\n", "\n")
    cf = CloudFrontSigner(settings.CLOUDFRONT_KEY_PAIR_ID, _make_rsa_signer(pem))
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.VIDEO_URL_EXPIRY_SECONDS)
    url = f"https://{settings.CLOUDFRONT_DOMAIN}/{s3_key}"
    return cf.generate_presigned_url(url, date_less_than=expires_at)
