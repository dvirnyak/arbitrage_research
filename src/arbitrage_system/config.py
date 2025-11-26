import os
import yaml
from typing import Dict, Any
import logging

logger = logging.getLogger("config_loader")

def load_config(config_path: str = "config/config.yaml") -> Dict[str, Any]:
    """
    Load configuration from a YAML file and substitute variables from secrets.yaml.
    """
    # 1. Load Secrets
    secrets = {}
    try:
        # Try loading from secrets.yaml adjacent to config.yaml
        secrets_path = os.path.join(os.path.dirname(config_path), "secrets.yaml")
        if os.path.exists(secrets_path):
            with open(secrets_path, 'r') as f:
                secrets = yaml.safe_load(f) or {}
        else:
            logger.warning(f"Secrets file not found at {secrets_path}")
    except Exception as e:
        logger.error(f"Error loading secrets: {e}")

    # 2. Load Config Template
    try:
        with open(config_path, 'r') as f:
            config_str = f.read()
        
        # 3. Substitute variables
        # Priority: Env Vars > Secrets File > Defaults
        for key, value in secrets.items():
            if value is not None:
                config_str = config_str.replace(f"${{{key}}}", str(value))
            
        # Also fallback to os.environ for any remaining
        for key, value in os.environ.items():
            config_str = config_str.replace(f"${{{key}}}", value)
            
        config = yaml.safe_load(config_str)
        
        return config
    except FileNotFoundError:
        logger.error(f"Config file not found at {config_path}")
        raise
    except Exception as e:
        logger.error(f"Error loading config: {e}")
        raise
