from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 365

    APP_ENV: str = "development"
    APP_SECRET_KEY: str = "change-me"
    DEBUG: bool = False
    CORS_ORIGINS: str = "http://localhost:3000"

    RESEND_API_KEY: str = ""

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "Stride <noreply@getstride.ca>"

    STRIPE_WEBHOOK_SECRET: str = ""

    # Supabase project credentials (not used by SQLAlchemy layer)
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""

    # S3 + CloudFront video delivery (ca-central-1)
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_S3_BUCKET: str = ""
    AWS_REGION: str = "ca-central-1"
    CLOUDFRONT_DOMAIN: str = ""      # e.g. d1234abcd.cloudfront.net
    CLOUDFRONT_KEY_PAIR_ID: str = "" # CloudFront key pair ID
    # PEM private key — store literal \n in .env; loaded with newline substitution
    CLOUDFRONT_PRIVATE_KEY: str = ""
    VIDEO_URL_EXPIRY_SECONDS: int = 900  # 15 minutes

    BOOTSTRAP_ADMIN_EMAIL: str = ""
    BOOTSTRAP_ADMIN_PASSWORD: str = ""

    # Calendar / schedule integration
    CALENDAR_ENCRYPTION_KEY: str = ""  # Fernet key — generate with Fernet.generate_key()
    CALENDAR_SYNC_INTERVAL_SECONDS: int = 300  # 5 minutes
    CALENDAR_LOOKAHEAD_MINUTES: int = 15
    CALENDAR_MATCH_THRESHOLD: float = 80.0  # rapidfuzz 0-100 scale

    # Google Calendar OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = ""  # e.g. https://api.getstride.ca/caregiver/calendar/callback/google

    # Microsoft Graph OAuth (Outlook)
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_REDIRECT_URI: str = ""  # e.g. https://api.getstride.ca/caregiver/calendar/callback/outlook
    MICROSOFT_TENANT_ID: str = "common"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",")]

    class Config:
        env_file = ".env"


settings = Settings()
