import pytest
import os
from arbitrage_system.config import load_config

def test_config_loading(tmp_path):
    # Create dummy config
    d = tmp_path / "config"
    d.mkdir()
    p = d / "config.yaml"
    p.write_text("system:\n  mode: ${TEST_MODE}\n")
    
    os.environ["TEST_MODE"] = "UNIT_TEST"
    
    config = load_config(str(p))
    assert config['system']['mode'] == "UNIT_TEST"
