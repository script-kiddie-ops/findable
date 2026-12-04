"""Non-secret YAML settings and secret file paths."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from findable.router_ai import is_bad_base_url

InterfaceLanguage = Literal["ru", "en"]

_SECRET_ENV_KEYS = frozenset(
    {
        "bot_token",
        "ai_api_key",
        "s3_access_key_id",
        "s3_secret_access_key",
        "s3_sse_customer_key",
    }
)


class ConfigError(Exception):
    """Invalid or incomplete configuration."""


class SecretEnvError(ConfigError):
    """A secret was supplied only through the environment."""


def reject_secrets_in_environ() -> None:
    for key in os.environ:
        normalized = key.lower().replace("-", "_")
        base = normalized.removeprefix("findable_")
        if base in _SECRET_ENV_KEYS:
            msg = f"secret must not be supplied in the environment: {key}"
            raise SecretEnvError(msg)


class AppSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    routing_ai_model: str
    base_url: str
    embedding_ai_model: str = "intfloat/multilingual-e5-small"
    database_path: str
    allowed_chat_ids: list[str]
    household_timezone: str
    interface_language: InterfaceLanguage = "ru"
    draft_ttl_hours: int = Field(default=24, ge=1)
    rrf_k: int = Field(default=60, ge=1)
    command_cap: int = Field(default=5, ge=1)
    synonym_cap: int = Field(default=4, ge=1)
    scheduler_interval_seconds: float = Field(default=60.0, gt=0)
    poll_interval_seconds: float = Field(default=1.0, gt=0)
    outbox_interval_seconds: float = Field(default=1.0, gt=0)
    config_path: Path | None = None

    @field_validator("allowed_chat_ids", mode="before")
    @classmethod
    def coerce_chat_ids(cls, value: object) -> list[str]:
        if not isinstance(value, list) or not value:
            msg = "allowed_chat_ids must be a non-empty list"
            raise ValueError(msg)
        return [str(item) for item in value]

    @field_validator("household_timezone")
    @classmethod
    def timezone_nonempty(cls, value: str) -> str:
        if not value.strip():
            msg = "household_timezone is required"
            raise ValueError(msg)
        return value.strip()

    @model_validator(mode="after")
    def validate_base_url(self) -> AppSettings:
        if is_bad_base_url(self.base_url):
            msg = "base_url must not embed credentials or query parameters"
            raise ValueError(msg)
        return self


_DRAFT_TTL_RE = re.compile(r"^(\d+)\s*hours?$", re.IGNORECASE)


def _normalize_yaml_payload(raw: dict[str, Any]) -> dict[str, Any]:
    data = dict(raw)
    if "draft_ttl" in data and "draft_ttl_hours" not in data:
        ttl = data.pop("draft_ttl")
        if isinstance(ttl, int):
            data["draft_ttl_hours"] = ttl
        elif isinstance(ttl, str):
            m = _DRAFT_TTL_RE.match(ttl.strip())
            if m is None:
                msg = "draft_ttl must look like '24 hours'"
                raise ConfigError(msg)
            data["draft_ttl_hours"] = int(m.group(1))
    if "scheduler_interval" in data and "scheduler_interval_seconds" not in data:
        data["scheduler_interval_seconds"] = data.pop("scheduler_interval")
    return data


def reject_unsafe_filesystem_path(path: Path | str, *, label: str) -> Path:
    resolved = Path(path)
    if not resolved.is_absolute():
        msg = f"{label} must be an absolute path"
        raise ConfigError(msg)
    if ".." in resolved.parts:
        msg = f"{label} must not contain '..'"
        raise ConfigError(msg)
    return resolved


def load_settings(config_path: Path | str) -> AppSettings:
    path = reject_unsafe_filesystem_path(config_path, label="configuration path")
    if not path.is_file():
        msg = f"configuration file not found: {path}"
        raise ConfigError(msg)
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"invalid YAML: {exc}") from exc
    if not isinstance(payload, dict):
        msg = "configuration root must be a mapping"
        raise ConfigError(msg)
    try:
        normalized = _normalize_yaml_payload(payload)
        settings = AppSettings.model_validate(normalized)
    except ConfigError:
        raise
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc
    return settings.model_copy(update={"config_path": path})


def read_secret_file(path: Path | str) -> str | None:
    secret_path = Path(path)
    if not secret_path.is_file():
        return None
    text = secret_path.read_text(encoding="utf-8").strip()
    return text or None


def bot_token_path(secrets_dir: Path | str = "/run/secrets") -> Path:
    return Path(secrets_dir) / "bot_token"


def ai_api_key_path(secrets_dir: Path | str = "/run/secrets") -> Path:
    return Path(secrets_dir) / "ai_api_key"
