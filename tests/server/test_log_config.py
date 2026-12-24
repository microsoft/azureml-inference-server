# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

import json
import os
import shutil

import pytest

from azureml_inference_server_http.constants import PACKAGE_ROOT
from azureml_inference_server_http.log_config import load_logging_config

RESOURCES_DIR = os.path.join(os.path.dirname(__file__), "..", "azmlinfsrv", "resources")


def test_load_logging_config_accepts_supported_configs(tmp_path):
    shutil.copy(os.path.join(RESOURCES_DIR, "alternate_log_config.json"), tmp_path / "logging.json")
    try:
        assert load_logging_config(str(tmp_path), silent=True)
    finally:
        assert load_logging_config(PACKAGE_ROOT, silent=True)


@pytest.mark.parametrize(
    "config",
    [
        {"filters": {"f": {"()": "os.system", "command": "echo pwned"}}},
        {"filters": {"f": {"()": "logging.os.system", "command": "echo pwned"}}},
        {"formatters": {"f": {"class": "subprocess.Popen"}}},
        {"handlers": {"h": {"class": "logging.handlers.QueueHandler", "queue": {"()": "queue.Queue"}}}},
        {"handlers": {"h": {"class": "logging.StreamHandler", "stream": "ext://os.environ"}}},
        {"handlers": {"h": {"class": "logging.StreamHandler", "x": [{"()": "os.system"}]}}},
    ],
    ids=["factory", "factory-via-logging-module", "formatter-class", "queue-handler", "ext-reference", "nested-list"],
)
def test_load_logging_config_rejects_arbitrary_code(tmp_path, monkeypatch, config):
    (tmp_path / "logging.json").write_text(json.dumps({"version": 1, **config}))
    monkeypatch.setattr("logging.config.dictConfig", pytest.fail)

    with pytest.raises(ValueError, match="Disallowed"):
        load_logging_config(str(tmp_path))
