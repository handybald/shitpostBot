"""Configuration loader - reads config.yaml and environment variables"""

import logging
import os
import re
import yaml
from pathlib import Path
from typing import Any, Dict, Optional, Set

CONFIG_PATH = Path(__file__).parent.parent.parent / "config" / "config.yaml"
_ENV_PATTERN = re.compile(r'\$\{([^:}]+)(?::([^}]*))?\}')
logger = logging.getLogger(__name__)


def substitute_env_vars(value: Any, *, _missing: Optional[Set[str]] = None) -> Any:
    """Substitute ${VAR} or ${VAR:default} recursively.

    Unset variables without defaults make the whole string None. List entries
    that become None are dropped; existing null entries are preserved.
    """
    if _missing is None:
        _missing = set()
    if isinstance(value, str):
        unresolved = False

        def replace(match: re.Match) -> str:
            nonlocal unresolved
            name, default = match.groups()
            env_value = os.getenv(name)
            if env_value is not None:
                return env_value
            if default is not None:
                return default
            _missing.add(name)
            unresolved = True
            return ""

        value = _ENV_PATTERN.sub(replace, value)
        if unresolved:
            return None

        # Try to convert to int if it looks like a number
        try:
            return int(value)
        except ValueError:
            return value
    elif isinstance(value, dict):
        return {k: substitute_env_vars(v, _missing=_missing) for k, v in value.items()}
    elif isinstance(value, list):
        result = []
        for item in value:
            resolved = substitute_env_vars(item, _missing=_missing)
            if isinstance(item, str) and resolved is None:
                continue
            result.append(resolved)
        return result
    else:
        return value


def load_config(config_path: Path = CONFIG_PATH) -> Dict:
    """Load configuration from YAML file with environment variable substitution"""
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # Substitute environment variables
    missing = set()
    config = substitute_env_vars(config, _missing=missing)
    if missing:
        logger.warning(
            "Config references unset environment variable(s) with no default: %s",
            ", ".join(sorted(missing)),
        )

    return config


def get_config() -> Dict:
    """Singleton-like function to get config"""
    return load_config()


class Config:
    """Configuration object with dot-notation access"""
    def __init__(self, data: Dict = None):
        if data is None:
            data = load_config()
        self._data = data

    def get(self, key: str, default: Any = None) -> Any:
        """Get value by dot-separated key path (e.g., 'instagram.user_id')"""
        keys = key.split('.')
        value = self._data
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        return value if value is not None else default

    def __getattr__(self, name: str) -> Any:
        """Allow dot-notation access"""
        if name.startswith('_'):
            return super().__getattr__(name)
        return self._data.get(name)

    def __repr__(self):
        return f"<Config {self._data}>"


# Global config instance
_config_instance = None


def get_config_instance() -> Config:
    """Get or create global config instance"""
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance
