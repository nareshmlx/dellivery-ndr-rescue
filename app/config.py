"""Settings, read once from environment variables.

Secrets (the TMS key, the LLM key, the console password) come only from the
environment. For local work a .env file next to the code is read too; it is in
.gitignore, so it never reaches the repo. Real environment variables win over it.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Config:
    port: int = 8000
    db_path: str = "./data/app.db"
    tms_base_url: str = "https://d2fx6o52qv8n2b.cloudfront.net"
    tms_api_key: str = ""
    eval_hooks_enabled: bool = False
    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    llm_price_in_per_m: float = 0.0
    llm_price_out_per_m: float = 0.0
    usd_inr: float = 85.0
    reminder_after_minutes: float = 30.0
    handoff_after_minutes: float = 30.0
    poll_interval_seconds: float = 120.0
    poll_pages_per_cycle: int = 5
    poll_max_new_per_cycle: int = 20
    poll_backlog_limit: int = 200
    ops_password: str = ""
    log_level: str = "INFO"  # DEBUG also shows the pages' own refresh calls
    log_file: str = ""  # empty: app.log next to the database
    desk_contact: str = "Dellivery NDR desk, 1800-000-0000"


def _read_dotenv(path: Path) -> dict:
    values = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                name, value = line.split("=", 1)
                values[name.strip()] = value.strip()
    return values


def load_config() -> Config:
    """Match each Config field to the variable of the same name in capitals."""
    values = {**_read_dotenv(ROOT / ".env"), **os.environ}
    config = Config()
    for field, default in vars(Config()).items():
        raw = values.get(field.upper(), "")
        if raw == "":
            continue  # unset or empty: keep the default
        if isinstance(default, bool):
            setattr(config, field, raw.lower() in ("1", "true", "yes", "on"))
        else:
            setattr(config, field, type(default)(raw))
    return config
