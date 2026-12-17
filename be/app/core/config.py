from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from pydantic import SecretStr

BE_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "Scanofy"
    app_env: str = "development"
    database_url: str = "sqlite:///./scanofy_dev.db"
    redis_url: str = "redis://localhost:6379"
    upload_dir: Path = Path("storage/uploads")
    max_upload_size_mb: int = 50
    cpu_max_concurrent_jobs: int = Field(default=1, ge=1, le=8)
    worker_lock_dir: Path = Path("storage/worker_locks")
    job_recovery_interval_seconds: float = Field(default=5, ge=1, le=300)
    job_recovery_queued_grace_seconds: int = Field(default=30, ge=5, le=600)
    engine_probe_timeout_seconds: float = Field(default=2, gt=0, le=10)
    # Text generation is opt-in and separate from OCR workers.
    summary_enabled: bool = False
    summary_base_url: str = "https://api.openai.com/v1"
    summary_model: str = ""
    summary_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    summary_timeout_seconds: int = Field(default=90, ge=1, le=300)
    # Sized for free API tiers, which count input plus the reserved output against a per-minute token budget:
    # ~1900 tokens of source text + ~700 of instructions and schema + 4000 reserved for reasoning and the reply.
    # (3000 was too little once: reasoning used it up and the JSON was cut.) A request the provider still calls too
    # large is retried once with the reply budget that fits.
    summary_max_input_chars: int = Field(default=6000, ge=256, le=100000)
    summary_max_output_tokens: int = Field(default=4000, ge=512, le=16000)
    # gpt-oss reasons before answering; source-grounded tasks need little of it, and less keeps the JSON within budget.
    # Below this much source text an AI task has nothing to work on (e.g. a figure or an author line); refuse before paying.
    summary_min_source_chars: int = Field(default=200, ge=1)
    # Chat answers stay small: free API tiers count input plus the reserved output against a per-minute token budget.
    answer_max_input_chars: int = Field(default=4000, ge=256, le=100000)
    answer_max_output_tokens: int = Field(default=1500, ge=256, le=16000)
    # A single selected paragraph can be short and still worth explaining.
    summary_min_selection_chars: int = Field(default=40, ge=1)
    # Some networks route IPv6 to the AI API into a ~20 s timeout per address before falling back.
    summary_ipv4_only: bool = False
    # Qwen supports non-thinking mode; keep the provider's vocabulary explicit.
    summary_reasoning_effort: Literal["none", "default", "low", "medium", "high"] | None = "low"
    summary_max_response_bytes: int = Field(default=256000, ge=1024, le=2000000)
    ocr_paddle_min_confidence: float = Field(default=0.5, ge=0, le=1)
    ocr_paddle_max_low_confidence_ratio: float = Field(default=0.5, gt=0, le=1)

    object_storage_endpoint: str | None = None
    object_storage_access_key: str | None = None
    object_storage_secret_key: str | None = None
    object_storage_bucket: str | None = None

    mineru_enabled: bool = True
    mineru_command: str = "mineru-kit"
    mineru_output_dir: Path = Path("storage/mineru_outputs")
    mineru_ocr_mode: str = "auto"
    mineru_timeout_seconds: int = 900
    # Photos reach MinerU as a one-page PDF, embedded at this DPI so its renderer reads them near their own pixel size.
    mineru_image_dpi: int = Field(default=200, ge=72, le=600)
    mineru_max_pixels: int = Field(default=25_000_000, ge=1)
    ocr_output_dir: Path = Path("storage/ocr_outputs")
    paddleocr_enabled: bool = True
    paddleocr_lang: str = "vi"
    # PP-OCRv3 is the measured baseline; PP-OCRv5 ships a Latin recogniser trained with Vietnamese.
    paddleocr_ocr_version: Literal["PP-OCRv3", "PP-OCRv5"] = "PP-OCRv3"
    # PP-OCRv5's default server detector is slow on CPU; a mobile detector keeps the v5 recogniser affordable.
    paddleocr_det_model: str | None = None
    paddleocr_timeout_seconds: int = Field(default=900, ge=1)
    paddleocr_render_dpi: int = Field(default=144, ge=72, le=300)
    paddleocr_max_pages: int = Field(default=200, ge=1)
    paddleocr_max_pixels: int = Field(default=25_000_000, ge=1)
    paddleocr_deskew_enabled: bool = False
    chandra_enabled: bool = True
    vintern_enabled: bool = False
    chandra_base_url: str | None = None
    chandra_model: str = "datalab-to/chandra-ocr-2"
    chandra_api_key: SecretStr | None = None
    vintern_base_url: str | None = None
    vintern_model: str = "5CD-AI/Vintern-1B-v3_5"
    vintern_prompt_profile: Literal["ocr_v1", "literal_v2"] = "ocr_v1"
    vintern_api_key: SecretStr | None = None
    vision_timeout_seconds: int = Field(default=900, ge=1)
    vision_max_tokens: int = Field(default=8192, ge=128, le=32768)
    vision_render_dpi: int = Field(default=192, ge=72, le=300)
    vision_max_pages: int = Field(default=50, ge=1)
    vision_max_pixels: int = Field(default=25_000_000, ge=1)
    vision_max_image_bytes: int = Field(default=16 * 1024 * 1024, ge=1024, le=64 * 1024 * 1024)
    vision_max_request_bytes: int = Field(default=24 * 1024 * 1024, ge=1024, le=128 * 1024 * 1024)
    vision_min_image_long_edge: int = Field(default=1024, ge=64, le=8192)
    vision_max_response_bytes: int = Field(default=2 * 1024 * 1024, ge=1024, le=16 * 1024 * 1024)
    vision_diagnostic_text_chars: int = Field(default=16384, ge=0, le=131072)

    model_config = SettingsConfigDict(
        env_file=BE_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @staticmethod
    def _resolve_workspace_path(path: Path) -> Path:
        return path.resolve() if path.is_absolute() else (BE_ROOT / path).resolve()

    @property
    def summary_credential(self) -> SecretStr | None:
        if self.summary_api_key and self.summary_api_key.get_secret_value().strip():
            return self.summary_api_key
        # Never forward a general OpenAI key to an arbitrary custom endpoint.
        if self.summary_base_url.rstrip("/") == "https://api.openai.com/v1":
            return self.openai_api_key
        return None

    @property
    def upload_root(self) -> Path:
        return self._resolve_workspace_path(self.upload_dir)

    @property
    def mineru_output_root(self) -> Path:
        return self._resolve_workspace_path(self.mineru_output_dir)

    @property
    def ocr_output_root(self) -> Path:
        return self._resolve_workspace_path(self.ocr_output_dir)


@lru_cache
def get_settings() -> Settings:
    return Settings()
