from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        extra="ignore",
        hide_input_in_errors=True,
    )
    app_mode: Literal["local", "supabase"] = "supabase"
    database_url: str
    local_password: str = ""
    local_github_id: str = ""
    github_workspace_signup: bool = False
    allowed_origin: str = "http://127.0.0.1:5173"
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    workspace_encryption_key: SecretStr = SecretStr("")
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    hindsight_url: str = "https://api.hindsight.ai"
    hindsight_api_key: str = ""
    memory_provider: Literal["hindsight", "local"] = "hindsight"
    github_repository: str = ""
    github_organization_id: str = ""
    github_token: str = ""
    github_use_cli: bool = False
    trusted_proxy_hops: int = 0
    judge_organization_id: UUID | None = None
    judge_access_until: AwareDatetime | None = None
    judge_action_limit: int = Field(default=20, ge=1, le=500)

    @model_validator(mode="after")
    def validate_judging(self):
        if not any(field.startswith("judge_") for field in self.model_fields_set):
            return self
        if not self.judge_organization_id or not self.judge_access_until:
            raise ValueError("Set both JUDGE_ORGANIZATION_ID and JUDGE_ACCESS_UNTIL.")
        if self.app_mode != "supabase" or self.memory_provider != "hindsight":
            raise ValueError("Judge access requires Supabase and Hindsight.")
        if self.github_workspace_signup:
            raise ValueError("Disable personal signup on a dedicated judge server.")
        if not self.groq_api_key.strip() or not self.hindsight_api_key.strip():
            raise ValueError("Configure both AI providers on the judge server.")
        return self

    @property
    def signup_enabled(self) -> bool:
        return self.github_workspace_signup or (
            self.app_mode == "local" and bool(self.local_github_id)
        )


cfg = Config()
if (cfg.app_mode == "supabase" or cfg.signup_enabled) and (
    not cfg.supabase_url.startswith("https://")
    or not cfg.supabase_publishable_key.startswith("sb_publishable_")
):
    raise RuntimeError("Configure the Supabase URL and publishable key.")
if cfg.app_mode == "supabase" and cfg.memory_provider != "hindsight":
    raise RuntimeError("Hosted mode requires Hindsight.")
if cfg.local_github_id and not cfg.local_github_id.isdecimal():
    raise RuntimeError("LOCAL_GITHUB_ID must be a numeric account ID.")
