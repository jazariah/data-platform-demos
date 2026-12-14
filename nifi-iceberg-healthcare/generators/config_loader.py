import os
from pathlib import Path

import yaml


def load_config() -> dict:
    path = os.environ.get("GENERATOR_CONFIG", "config/generator.yaml")
    config_path = Path(path)
    if not config_path.is_absolute():
        config_path = Path("/app") / path if path.startswith("config/") else config_path
    with open(config_path) as f:
        return yaml.safe_load(f)
