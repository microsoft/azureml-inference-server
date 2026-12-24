# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

import json
import logging
import logging.config
import logging.handlers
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
# only the standard logging classes, this module's classes and the standard streams may be referenced in logging.json.
# QueueHandler is excluded because its configuration resolves and calls arbitrary "queue" and "listener" paths.
_ALLOWED_EXT_REFERENCES = frozenset({"ext://sys.stdout", "ext://sys.stderr"})
_ALLOWED_FACTORIES = frozenset(
    {f"{__name__}.{cls.__name__}" for cls in (AMLLogFormatter, RootAccessFilter)}
    | {
        f"{module.__name__}.{name}"
        for module in (logging, logging.handlers)
        for name, obj in vars(module).items()
        if isinstance(obj, type)
        and issubclass(obj, (logging.Handler, logging.Formatter, logging.Filter))
        and not issubclass(obj, logging.handlers.QueueHandler)
        and not name.startswith("_")
    }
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
