# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

import json
import logging
import logging.config
import logging.handlers
import os
import queue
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


# dictConfig imports and calls whatever a "()" or "class" key names (and, for a QueueHandler, its "queue" and
# "listener"), so each of these must name a logging class rather than an arbitrary callable such as os.system.
_LOGGING_CLASSES = (logging.Handler, logging.Formatter, logging.Filter)
_QUEUE_HANDLER_CLASSES = {
    "queue": (queue.Queue, queue.SimpleQueue),
    "listener": (logging.handlers.QueueListener,),
}


def _check_logging_class(name: str, allowed: tuple, location: str) -> type:
    cls = logging.config.BaseConfigurator({}).resolve(name)
    if not (isinstance(cls, type) and issubclass(cls, allowed)):
        expected = ", ".join(f"{base.__module__}.{base.__qualname__}" for base in allowed)
        raise ValueError(f"Disallowed '{name}' at '{location}' in logging config: must be a subclass of {expected}")
    return cls


def _validate_logging_config(node, location: str = "config", allowed: tuple = _LOGGING_CLASSES) -> None:
    if isinstance(node, list):
        for index, item in enumerate(node):
            _validate_logging_config(item, f"{location}[{index}]", allowed)
    elif isinstance(node, dict):
        special_keys = {}
        for key in ("()", "class"):
            if isinstance(node.get(key), str):
                cls = _check_logging_class(node[key], allowed, f"{location}.{key}")
                if issubclass(cls, logging.handlers.QueueHandler):
                    special_keys = _QUEUE_HANDLER_CLASSES
        for key, value in node.items():
            child_allowed = special_keys.get(key, _LOGGING_CLASSES)
            if key in special_keys and isinstance(value, str):
                _check_logging_class(value, child_allowed, f"{location}.{key}")
            _validate_logging_config(value, f"{location}.{key}", child_allowed)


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
