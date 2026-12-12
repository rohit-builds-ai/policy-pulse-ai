"""Shared pytest configuration and fixtures."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

# NOTE: we deliberately do not set DATA_DIR globally. pydantic-settings gives
# environment variables precedence over init kwargs, so a global DATA_DIR would
# silently override the per-test data directories and leak documents between
# tests. Each test/app passes an explicit data_dir instead.

# Never read a developer's .env: tests must not reach real databases or providers.
from policy_ai.core.config import Settings  # noqa: E402

Settings.model_config["env_file"] = None
