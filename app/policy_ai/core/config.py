"""Application configuration loaded from environment variables.

All secrets and deployment-specific values come from the environment. Defaults are
chosen so the product runs offline with no credentials (demo mode).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_ROOT = Path(__file__).resolve().parents[2]

Mode = Literal["demo", "live"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # Env vars bind case-insensitively (MAX_UPLOAD_MB -> max_upload_mb) so
        # .env entries and .env.example stay valid. Init kwargs still take
        # precedence and remain case-sensitive Python identifiers.
        case_sensitive=False,
    )

    app_name: str = "Policy Pulse AI"
    version: str = "0.2.0"
    app_env: str = "development"
    demo_mode: bool = True
    # Load the evaluation documents into an empty store on start. Normally off:
    # the setup screen offers sample documents instead.
    auto_seed_demo: bool = False
    # People sign in with their own accounts. ACCESS_TOKEN and API_KEYS are optional,
    # for scripts; each one has full admin rights.
    access_token: str = ""
    api_keys: str = ""  # JSON: {"token": "payroll-script"}; replaces ACCESS_TOKEN when set
    # When set, the first-run setup screen asks for it, so a stranger who finds a new
    # deployment first cannot claim it.
    setup_code: str = ""
    # Session cookies are marked Secure automatically behind HTTPS; this forces it.
    cookie_secure: bool = False
    # The address people open, used for Google's return address. Must be exact.
    public_url: str = "http://localhost:3000"
    # A public demo: visitors to the site ask as a guest employee without signing in.
    # HR still signs in at /admin. Off by default: a company keeps its policies private.
    guest_access: bool = False
    # Sign in with Google: on when both are set. See RUNBOOK.md.
    google_client_id: str = ""
    google_client_secret: str = ""
    # Let anyone in this Google Workspace domain join as an employee, uninvited.
    google_signup_domain: str = ""
    # Google's published endpoints. Only changed by tests.
    google_discovery_url: str = "https://accounts.google.com/.well-known/openid-configuration"
    # Per-identity sliding-window rate limit (requests per minute). 0 disables.
    # Rate limiting is per authenticated identity, else per client IP.
    rate_limit_per_minute: int = 0

    # Comma-separated browser origins allowed to call the API with a token. The web
    # app does not need this: it reaches the API through its own address.
    cors_origins: str = ""

    # Storage
    database_url: str | None = Field(
        default=None, description="Overrides the default SQLite path under data_dir."
    )
    data_dir: Path = Field(default=APP_ROOT / "data")

    # Vector store
    qdrant_url: str = "http://localhost:6333"
    # Optional Qdrant Cloud cluster endpoint. When set and qdrant_url is still
    # the default localhost, this is used instead so a single QDRANT_CLUSTER_ENDPOINT
    # points the app at a hosted cluster (e.g. Qdrant Cloud).
    qdrant_cluster_endpoint: str = ""
    qdrant_api_key: str = ""
    qdrant_collection: str = "policy_pulse_chunks"
    local_vector_fallback: bool = True

    # Providers
    llm_provider: str = "mock"
    llm_api_key: str = ""
    llm_model: str = "policy-pulse-mock"
    llm_base_url: str = ""
    # "low", "medium" or "high" for models that reason first (gpt-oss); blank = not sent.
    llm_reasoning_effort: str = ""
    llm_timeout_s: float = 20.0
    llm_max_retries: int = 2
    # Models tried in order when the one before is out of free requests or down,
    # before falling back to quoting. Comma-separated "service:model"; a bare
    # model uses LLM_BASE_URL and LLM_API_KEY (Groq). Services and their keys:
    #   gemini:      GEMINI_API_KEY, or the embedding key when embeddings come from Gemini
    #   cloudflare:  CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN (Workers AI)
    #   nvidia:      NVIDIA_API_KEY (build.nvidia.com)
    #   openrouter:  OPENROUTER_API_KEY (models ending in :free cost nothing)
    #   hf:          HF_ACCESS_TOKEN (paid from Hugging Face credits)
    # A service without its key is left out.
    llm_fallback_models: str = ""
    gemini_api_key: str = ""
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    nvidia_api_key: str = ""
    openrouter_api_key: str = ""
    hf_access_token: str = ""

    embedding_provider: str = "offline"
    embedding_model: str = "offline-tfidf-v1"
    embedding_api_key: str = ""
    # Base URL for OpenAI-compatible embedding endpoints (blank = api.openai.com).
    embedding_base_url: str = ""
    embedding_dim: int = 2048
    # Ask the model for vectors this wide (Gemini and text-embedding-3 can shorten theirs).
    # 0 = the model's own width. Smaller vectors take less database space.
    embedding_dimensions: int = 0
    # When the model refuses some passages (a per-minute limit), try again after this
    # many seconds, up to this many times. Keyword search covers them meanwhile.
    embedding_retry_s: float = 65.0
    embedding_retry_limit: int = 30

    # Limits
    max_upload_mb: int = 20
    max_query_chars: int = 2000
    top_k: int = 5
    candidate_k: int = 20
    max_per_doc: int = 2
    max_context_chars: int = 12000
    rrf_k: int = 60
    min_rrf_score: float = 0.01
    min_answer_overlap: float = 0.45
    # Minimum number of distinct content terms a sentence must share with the
    # question before it may be used as an answer. Stops one word ("personal"
    # in "personal data") from satisfying the relative overlap alone.
    min_answer_terms: int = 2

    # Ingestion
    chunk_size: int = 1200
    chunk_overlap: int = 200
    min_extract_chars: int = 200
    min_extract_words: int = 50

    # Retrieval flags
    # On by default: best recall on the committed evaluation set, see ADR-013.
    rerank_enabled: bool = True

    # Retention: queries/feedback older than this many days are purged at
    # startup. 0 keeps everything. Documents are only removed by explicit delete.
    retention_days: int = 30

    # Evaluation / ops
    eval_dataset_path: str = "eval/datasets/policy_pulse_v1.jsonl"
    log_level: str = "INFO"

    @field_validator("chunk_overlap", "chunk_size")
    @classmethod
    def chunk_must_be_sane(cls, value: int, info) -> int:
        if info.field_name == "chunk_overlap" and value >= 1200:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        if value < 50:
            raise ValueError("chunk sizes must be at least 50 characters")
        return value

    @field_validator("demo_mode", "cookie_secure", "auto_seed_demo", mode="before")
    @classmethod
    def parse_boolish(cls, value):
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on", "y", "t"}
        return value

    @field_validator("min_rrf_score", "min_answer_overlap")
    @classmethod
    def parse_floatish(cls, value):
        if isinstance(value, str):
            return float(value)
        return value

    @model_validator(mode="before")
    @classmethod
    def accept_python_kwargs(cls, data):
        """No-op passthrough.

        Settings bind environment variables case-insensitively and accept init
        kwargs by field name, so both `Settings(max_upload_mb=3)` and
        `MAX_UPLOAD_MB=3` work without an alias map.
        """
        return data

    @model_validator(mode="after")
    def resolve_database_url(self):
        """Derive a per-data-directory SQLite URL when DATABASE_URL is unset.

        Without this, changing DATA_DIR at runtime left the app bound to the
        hard-coded ./data/policy_pulse.db, so tests and multi-instance runs
        shared (and polluted) one database.

        Also normalizes the driver: the project ships psycopg (v3), so a bare
        ``postgresql://`` (psycopg2-style, e.g. Neon's default connection
        string) is rewritten to ``postgresql+psycopg://``. Without this,
        SQLAlchemy would look for the not-installed psycopg2 and fail to
        connect. SQLite and other dialects are left untouched.
        """
        if not (self.database_url or "").strip():  # unset, or blank in .env
            self.database_url = f"sqlite:///{(Path(self.data_dir) / 'policy_pulse.db').as_posix()}"
        elif self.database_url and self.database_url.startswith("postgresql://"):
            # Neon/RDS default to postgresql:// ; we use psycopg3.
            self.database_url = self.database_url.replace(
                "postgresql://", "postgresql+psycopg://", 1
            )
        return self

    @model_validator(mode="after")
    def check_google(self):
        """Stop at startup rather than fail when the first person signs in."""
        self.public_url = self.public_url.strip().rstrip("/")
        self.google_client_id = self.google_client_id.strip()
        self.google_client_secret = self.google_client_secret.strip()
        self.google_signup_domain = self.google_signup_domain.strip().lower().removeprefix("@")
        if bool(self.google_client_id) != bool(self.google_client_secret):
            raise ValueError("Set both GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET, or neither")
        if self.google_enabled:
            address = urlsplit(self.public_url)
            local = address.hostname in {"localhost", "127.0.0.1"}
            if address.scheme != "https" and not (local and address.scheme == "http"):
                raise ValueError("Google sign-in needs PUBLIC_URL to start with https://, except on localhost")
            if address.path or address.query or address.fragment or not address.hostname:
                raise ValueError("PUBLIC_URL must be only the site address, such as https://policies.example.com")
        return self

    @property
    def google_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_demo(self) -> bool:
        return self.demo_mode

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
