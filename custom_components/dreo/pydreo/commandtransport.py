"""Dreo Transport Library."""

# flake8: noqa
# from .pydreo import PyDreo
import logging
import threading
import time

import asyncio
import json
from asyncio.exceptions import CancelledError
from collections.abc import Callable
from contextlib import aclosing

import websockets

from .constant import *  # pylint: disable=W0401,W0614
from .helpers import Helpers
from .models import *  # pylint: disable=W0401,W0614

_LOGGER = logging.getLogger(__name__)
_WEBSOCKET_LOGGER = logging.getLogger(f"{__name__}.websockets")
# The library includes the authenticated request URL in its handshake trace.
_WEBSOCKET_LOGGER.addFilter(lambda record: record.levelno >= logging.INFO and "accesstoken=" not in record.getMessage().lower())

WEBSOCKET_PING_INTERVAL = 15  # seconds between keepalive pings
WEBSOCKET_PING_MESSAGE = "2"  # Dreo WebSocket keepalive message
MAX_RETRY_COUNT = 3
RETRY_DELAY = 5  # seconds between send retries
WEBSOCKET_RETRY_DELAY = 5
WEBSOCKET_MAX_RETRY_DELAY = 300


class LoginRejected(Exception):
    """Login cannot proceed with the configured credentials."""


class CommandTransport:
    """Command transport class for Dreo API."""

    def __init__(
        self,
        recv_callback: Callable[[dict], None],
        reconnect_callback: Callable[[], None] | None = None,
        *,
        auth_failed_callback: Callable[[], bool] | None = None,
    ):

        self._event_thread = None
        # Command-triggered restart calls start_transport while holding this lock.
        self._lifecycle_lock = threading.RLock()
        self._ws = None
        self._ws_send_lock = None  # asyncio.Lock, created on the WS event loop
        self._transport_enabled = False
        self._signal_close = False
        self._testonly_signal_interrupt = False
        self._auto_reconnect = True
        self._loop = None
        self._websocket_task = None

        self._api_server_region = None
        self._token = None
        self._recv_callback = recv_callback
        self._reconnect_callback = reconnect_callback
        self._auth_failed_callback = auth_failed_callback

    @property
    def auto_reconnect(self) -> bool:
        """Return auto_reconnect option."""
        return self._auto_reconnect

    @auto_reconnect.setter
    def auto_reconnect(self, value: bool) -> None:
        """Set auto_reconnect option."""
        _LOGGER.debug("auto_reconnect.setter: Setting auto_reconnect to %s", value)
        self._auto_reconnect = value

    def start_transport(self, api_server_region: str, token: str) -> None:
        """Initialize the websocket and start monitoring"""

        with self._lifecycle_lock:
            if self._event_thread is not None and self._event_thread.is_alive():
                _LOGGER.warning("start_transport: Transport already started")
                return

            self._api_server_region = api_server_region
            self._token = token
            self._transport_enabled = True
            self._signal_close = False

            def start_ws_wrapper():
                asyncio.run(self._start_websocket())

            self._event_thread = threading.Thread(name="DreoWebSocketStream", target=start_ws_wrapper, args=())
            self._event_thread.daemon = True
            self._event_thread.start()

    def stop_transport(self) -> None:
        """Close down the monitoring socket"""
        _LOGGER.info("stop_transport: Stopping Transport")
        with self._lifecycle_lock:
            self._signal_close = True
            self._transport_enabled = False
            thread = self._event_thread

            loop, task = self._loop, self._websocket_task
            if loop is not None and task is not None:
                try:
                    loop.call_soon_threadsafe(task.cancel)
                except RuntimeError:
                    pass  # The WebSocket loop has already exited.

        # Wait for the thread to finish
        if thread and thread.is_alive():
            thread.join(timeout=20)
            if thread.is_alive():
                _LOGGER.warning("stop_transport: WebSocket thread did not stop within timeout")

    def update_token(self, token: str) -> None:
        """Update the authentication token used for WebSocket connections."""
        self._token = token

    def testonly_interrupt_transport(self) -> None:
        """Close down the monitoring socket"""
        _LOGGER.info("testonly_interrupt_transport: Interrupting Transport - May take up to 15s")
        self._testonly_signal_interrupt = True

    async def _start_websocket(self) -> None:
        """Start the websocket connection to monitor for device changes and send commands.
        This function exits when monitoring is stopped."""
        _LOGGER.info("_start_websocket: Starting WebSocket for incoming changes and commands.")
        self._loop = asyncio.get_running_loop()
        self._ws_send_lock = asyncio.Lock()
        self._websocket_task = asyncio.current_task()

        try:
            connected_once = False
            retry_delay = WEBSOCKET_RETRY_DELAY
            while not self._signal_close:
                # Rebuild URL each attempt so a refreshed token is always used
                url = f"wss://wsb-{self._api_server_region}.dreo-tech.com/websocket?accessToken={self._token}&timestamp={Helpers.api_timestamp()}"
                try:
                    # Give the outer loop control of every failed handshake.
                    connection = websockets.connect(url, process_exception=lambda exc: exc, logger=_WEBSOCKET_LOGGER)
                    async with aclosing(aiter(connection)) as sockets:
                        async for ws in sockets:
                            if self._signal_close:
                                _LOGGER.info("_start_websocket: Transport has been stopped")
                                break

                            try:
                                self._ws = ws
                                retry_delay = WEBSOCKET_RETRY_DELAY
                                _LOGGER.info("_start_websocket: WebSocket successfully opened")
                                if connected_once and self._reconnect_callback is not None:
                                    try:
                                        self._reconnect_callback()
                                    except Exception:  # pylint: disable=broad-except
                                        _LOGGER.exception("_start_websocket: Reconnect callback failed")
                                connected_once = True
                                await self._ws_handler(ws)
                            except websockets.exceptions.ConnectionClosed:
                                pass
                            finally:
                                self._ws = None

                            if not self._auto_reconnect:
                                _LOGGER.error("_start_websocket: WebSocket appears closed.  Not Reconnecting.  Restart HA to reconnect.")
                                return

                            # Break out of async for to rebuild URL with potentially refreshed token
                            _LOGGER.info("_start_websocket: Reconnecting with current token")
                            break

                except Exception as ex:  # pylint: disable=broad-except
                    status = ex.response.status_code if isinstance(ex, websockets.exceptions.InvalidStatus) else None
                    failure = f"HTTP {status}" if status is not None else type(ex).__name__
                    log = _LOGGER.warning if retry_delay == WEBSOCKET_RETRY_DELAY else _LOGGER.debug
                    log("_start_websocket: WebSocket connection failed (%s)", failure)
                    if not self._auto_reconnect or self._signal_close:
                        break
                    if status in (401, 403) and self._auth_failed_callback is not None:
                        try:
                            refreshed = await asyncio.to_thread(self._auth_failed_callback)
                        except LoginRejected:
                            _LOGGER.error("_start_websocket: Dreo credentials rejected or unavailable. WebSocket reconnect stopped.")
                            self._transport_enabled = False
                            break
                        except Exception:  # pylint: disable=broad-except
                            refreshed = False
                        if not refreshed:
                            log("_start_websocket: Dreo re-login failed. Retrying in %s seconds.", retry_delay)
                    await asyncio.sleep(retry_delay)
                    retry_delay = min(retry_delay * 2, WEBSOCKET_MAX_RETRY_DELAY)

        except CancelledError:
            if not self._signal_close:
                raise
        finally:
            # Always clear loop and ws references, even on unhandled BaseException
            self._loop = None
            self._websocket_task = None
            self._ws = None
            _LOGGER.info("_start_websocket: Transport has been stopped and thread done")

    async def _ws_handler(self, ws):
        consumer_task = asyncio.create_task(self._ws_consumer_handler(ws))
        ping_task = asyncio.create_task(self._ws_ping_handler(ws))
        tasks = (consumer_task, ping_task)
        try:
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        except CancelledError:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise
        _LOGGER.debug("_ws_handler: WebSocket appears closed.")
        for task in pending:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        for task in done:
            try:
                exc = task.exception()
            except asyncio.CancelledError:
                exc = None
            if exc:
                _LOGGER.error("_ws_handler: Task failed with exception: %s", exc)

    async def _ws_consumer_handler(self, ws):
        _LOGGER.debug("_ws_consumer_handler: Starting")
        try:
            async for message in ws:
                _LOGGER.debug("_ws_consumer_handler: got message")
                try:
                    self._ws_consume_message(json.loads(message))
                except json.JSONDecodeError as ex:
                    _LOGGER.error("_ws_consumer_handler: Failed to parse message as JSON: %s", ex)
                except Exception:  # pylint: disable=broad-except
                    _LOGGER.exception("_ws_consumer_handler: Unexpected error processing message")
        except websockets.exceptions.ConnectionClosedError:
            _LOGGER.debug("_ws_consumer_handler: WebSocket appears closed.")

    async def _ws_ping_handler(self, ws):
        _LOGGER.debug("_ws_ping_handler: Starting")
        while True:
            try:
                # Were we told to kill the connection?
                if self._signal_close:
                    _LOGGER.debug("_ws_ping_handler: Closing WebSocket")
                    await ws.close()

                if self._testonly_signal_interrupt:
                    _LOGGER.debug("_ws_ping_handler: Closing WebSocket (test interrupt)")
                    self._testonly_signal_interrupt = False
                    try:
                        await ws.close()
                    except CancelledError:
                        pass
                async with self._ws_send_lock:
                    await ws.send(WEBSOCKET_PING_MESSAGE)
                await asyncio.sleep(WEBSOCKET_PING_INTERVAL)

            except websockets.exceptions.ConnectionClosedError:
                _LOGGER.info("_ws_ping_handler: Dreo WebSocket Closed - Unless intended, will reconnect")
                break
            except CancelledError:
                _LOGGER.info("_ws_ping_handler: Dreo WebSocket Cancelled - Unless intended, will reconnect")
                break

    def _ws_consume_message(self, message):
        try:
            self._recv_callback(message)
        except Exception as ex:  # pylint: disable=broad-except
            _LOGGER.error("_ws_consume_message: Callback error: %s", ex)

    def send_message(self, content: dict):
        """Send a command to Dreo servers via the WebSocket."""
        if not self._transport_enabled:
            _LOGGER.error("send_message: Command transport disabled. Run start_transport first.")
            raise RuntimeError("Command transport disabled. Run start_transport first.")

        if self._loop is None or self._loop.is_closed():
            # Transport thread may have died unexpectedly while transport is still "enabled".
            # Detect this and try to restart the thread automatically.
            thread_dead = self._event_thread is not None and not self._event_thread.is_alive()
            if thread_dead:
                with self._lifecycle_lock:
                    if not self._transport_enabled:
                        raise RuntimeError("Command transport disabled. Run start_transport first.")
                    _LOGGER.warning("send_message: Transport thread has died unexpectedly. Restarting.")
                    self.start_transport(self._api_server_region, self._token)
                # Poll briefly for the event loop to be initialized by the new thread
                deadline = time.monotonic() + 5.0
                while (self._loop is None or self._loop.is_closed()) and time.monotonic() < deadline:
                    time.sleep(0.1)

            if self._loop is None or self._loop.is_closed():
                _LOGGER.error("send_message: WebSocket event loop not available.")
                raise RuntimeError("WebSocket event loop not available.")

        async def send_internal() -> None:
            retry_count = 0
            while retry_count < MAX_RETRY_COUNT:
                try:
                    if self._ws is None or getattr(self._ws, "closed", False):
                        raise RuntimeError("WebSocket not connected")
                    async with self._ws_send_lock:
                        await self._ws.send(content)
                    return
                except Exception:  # pylint: disable=broad-except
                    retry_count += 1
                    _LOGGER.error("send_message: Error sending command. Retrying in %s seconds. Retry count: %s", RETRY_DELAY, retry_count)
                    await asyncio.sleep(RETRY_DELAY)
            raise RuntimeError(f"send_message: Failed to send command after {MAX_RETRY_COUNT} retries")

        future = asyncio.run_coroutine_threadsafe(send_internal(), self._loop)
        future.result(timeout=MAX_RETRY_COUNT * RETRY_DELAY + 5)
