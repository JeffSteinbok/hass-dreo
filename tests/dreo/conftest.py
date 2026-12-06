import logging

# Match Home Assistant startup so its voluptuous alias is installed before Dreo imports it.
import homeassistant  # noqa: F401
import pytest


@pytest.fixture(autouse=True)
def set_debug_mode(caplog):
    # Force capture of all debug logging. This is useful if you want to verify
    # log messages with `<message> in caplog.text`. If you run
    # pytest -rP it will display all log messages, including passing tests.
    caplog.set_level(logging.DEBUG)
