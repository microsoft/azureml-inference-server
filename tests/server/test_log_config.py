# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

import json
import os
import shutil

import pytest

from azureml_inference_server_http.constants import PACKAGE_ROOT
from azureml_inference_server_http.log_config import load_logging_config

RESOURCES_DIR = os.path.join(os.path.dirname(__file__), "..", "azmlinfsrv", "resources")


@pytest.fixture
def applied_configs(monkeypatch):
    # Record instead of applying the config so the global logging setup from conftest.py is left untouched.
    applied = []
    monkeypatch.setattr("logging.config.dictConfig", applied.append)
    return applied


@pytest.mark.parametrize(
    "config_file",
    [os.path.join(PACKAGE_ROOT, "logging.json"), os.path.join(RESOURCES_DIR, "alternate_log_config.json")],
    ids=["packaged", "alternate"],
)
def test_load_logging_config_accepts_existing_configs(tmp_path, applied_configs, config_file):
    shutil.copy(config_file, tmp_path / "logging.json")

    assert load_logging_config(str(tmp_path), silent=True)
    assert len(applied_configs) == 1


@pytest.mark.parametrize(
    "config",
    [
        {"version": 1, "handlers": {"h": {"()": "custom_log_handler.CustomHandler"}}},
        {"version": 1, "handlers": {"h": {"class": "logging.handlers.RotatingFileHandler", "filename": "x.log"}}},
        {"version": 1, "handlers": {"h": {"class": "logging.handlers.QueueHandler", "queue": "queue.Queue"}}},
    ],
    ids=["custom-subclass", "file-handler", "queue-handler"],
)
def test_load_logging_config_accepts_logging_classes(tmp_path, monkeypatch, applied_configs, config):
    (tmp_path / "custom_log_handler.py").write_text(
        "import logging\n\nclass CustomHandler(logging.Handler):\n    pass\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    (tmp_path / "logging.json").write_text(json.dumps(config))

    assert load_logging_config(str(tmp_path), silent=True)
    assert applied_configs == [config]


@pytest.mark.parametrize(
    "config",
    [
        {"filters": {"f": {"()": "os.system", "command": "echo pwned"}}},
        {"formatters": {"f": {"class": "subprocess.Popen"}}},
        {"handlers": {"h": {"class": "builtins.eval"}}},
        {"handlers": {"h": {"class": "logging.StreamHandler", "x": [{"()": "os.system"}]}}},
        {"handlers": {"h": {"class": "logging.handlers.QueueHandler", "queue": "os.getpid"}}},
        {"handlers": {"h": {"class": "logging.handlers.QueueHandler", "listener": "os.system"}}},
    ],
    ids=["factory", "formatter-class", "handler-class", "nested-list", "queue", "listener"],
)
def test_load_logging_config_rejects_non_logging_callables(tmp_path, applied_configs, config):
    (tmp_path / "logging.json").write_text(json.dumps({"version": 1, **config}))

    with pytest.raises(ValueError, match="Disallowed"):
        load_logging_config(str(tmp_path))
    assert applied_configs == []
