# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

import json
import logging
import logging.config
import os
import time


class RootAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord):
        return "GET / HTTP/1.1" not in record.getMessage()


class AMLLogFormatter(logging.Formatter):
    def __init__(
        self,
        fmt: str = "%(asctime)s %(levelname).1s [%(process)d] %(name)s - %(message)s",
        datefmt: str = None,
        style: str = "%",
    ):
        super().__init__(fmt=fmt, datefmt=datefmt, style=style)
        self.converter = time.gmtime


# dictConfig imports and calls any dotted path given in "()" or "class" keys and resolves any "ext://" reference, so
# logging.json may only reference these classes and streams. Handlers that write to files or the network are not
# allowed because a crafted config could use them to overwrite code that the server later runs, e.g. the entry script.
_ALLOWED_EXT_REFERENCES = frozenset({"ext://sys.stdout", "ext://sys.stderr"})
_ALLOWED_FACTORIES = frozenset(
    f"{cls.__module__}.{cls.__qualname__}"
    for cls in (
        logging.StreamHandler,
        logging.NullHandler,
        logging.Formatter,
        logging.Filter,
        AMLLogFormatter,
        RootAccessFilter,
    )
)


def _validate_logging_config(node, path: str = "config") -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("()", "class") and isinstance(value, str) and value not in _ALLOWED_FACTORIES:
                raise ValueError(f"Disallowed logging factory '{value}' at '{path}.{key}' in logging config")
            _validate_logging_config(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, item in enumerate(node):
            _validate_logging_config(item, f"{path}[{index}]")
    elif isinstance(node, str) and node.startswith("ext://") and node not in _ALLOWED_EXT_REFERENCES:
        raise ValueError(f"Disallowed external reference '{node}' at '{path}' in logging config")


def load_logging_config(root_dir: str, silent: bool = False) -> bool:
    # Handle `None`, empty strings, and non-existent directories
    if root_dir and os.path.isdir(root_dir):
        # Check for a file named 'logging.json'
        config_path = os.path.join(root_dir, "logging.json")
        if os.path.isfile(config_path):
            with open(config_path) as f:
                logging_config = json.load(f)

            _validate_logging_config(logging_config)
            logging.config.dictConfig(logging_config)
            if not silent:
                logging.getLogger("azmlinfsrv").info(f"Loaded logging config from {config_path}")
            return True
    return False
