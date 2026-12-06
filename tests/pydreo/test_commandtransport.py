"""Test CommandTransport for PyDreo."""

import asyncio
import json
import logging
import threading
import time
from urllib.parse import parse_qs, urlsplit
from unittest.mock import MagicMock, AsyncMock, patch, call

import pytest
from websockets.datastructures import Headers
from websockets.exceptions import InvalidStatus
from websockets.http11 import Response

from custom_components.dreo.pydreo import commandtransport

from .imports import CommandTransport, PyDreo


class TestCommandTransport:
    """Test CommandTransport class."""

    def test_init_defaults(self):
        """Test that __init__ sets all default attributes correctly."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        assert transport._event_thread is None
        assert transport._ws is None
        assert transport._ws_send_lock is None  # created lazily on WS event loop
        assert transport._transport_enabled is False
        assert transport._signal_close is False
        assert transport._testonly_signal_interrupt is False
        assert transport._auto_reconnect is True
        assert transport._api_server_region is None
        assert transport._token is None
        assert transport._recv_callback is callback

    def test_auto_reconnect_property_get(self):
        """Test auto_reconnect property getter."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        # Test default value
        assert transport.auto_reconnect is True

        # Test after modification
        transport._auto_reconnect = False
        assert transport.auto_reconnect is False

    def test_auto_reconnect_property_set(self):
        """Test auto_reconnect property setter."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        # Set to False
        transport.auto_reconnect = False
        assert transport._auto_reconnect is False
        assert transport.auto_reconnect is False

        # Set back to True
        transport.auto_reconnect = True
        assert transport._auto_reconnect is True
        assert transport.auto_reconnect is True

    def test_start_transport_creates_thread(self):
        """Test that start_transport creates and starts a thread."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        with patch.object(threading.Thread, "start") as mock_start:
            with patch.object(threading, "Thread") as mock_thread:
                mock_thread_instance = MagicMock()
                mock_thread_instance.is_alive.return_value = False
                mock_thread.return_value = mock_thread_instance

                transport.start_transport("us", "test_token_123")

                # Verify Thread was created with correct parameters
                mock_thread.assert_called_once()
                args, kwargs = mock_thread.call_args
                assert kwargs["name"] == "DreoWebSocketStream"
                assert kwargs["args"] == ()
                assert "target" in kwargs

                # Verify daemon was set to True
                assert mock_thread_instance.daemon is True

                # Verify thread was started
                mock_thread_instance.start.assert_called_once()

    def test_start_transport_already_running(self):
        """Test that start_transport does nothing when thread is already alive."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        # Create a mock thread that is already alive
        mock_thread = MagicMock()
        mock_thread.is_alive.return_value = True
        transport._event_thread = mock_thread

        with patch.object(threading, "Thread") as mock_thread_constructor:
            transport.start_transport("us", "test_token_123")

            # Thread constructor should not be called
            mock_thread_constructor.assert_not_called()

            # Properties should not be updated
            assert transport._api_server_region != "us"
            assert transport._token != "test_token_123"

    def test_start_transport_stores_credentials(self):
        """Test that start_transport stores region and token."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        with patch.object(threading.Thread, "start"):
            with patch.object(threading, "Thread") as mock_thread:
                mock_thread_instance = MagicMock()
                mock_thread_instance.is_alive.return_value = False
                mock_thread.return_value = mock_thread_instance

                transport.start_transport("eu", "token_abc_123")

                assert transport._api_server_region == "eu"
                assert transport._token == "token_abc_123"
                assert transport._transport_enabled is True
                assert transport._signal_close is False

    def test_stop_transport_sets_flags(self):
        """Test that stop_transport sets the correct flags."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        # Set initial state
        transport._transport_enabled = True
        transport._signal_close = False

        transport.stop_transport()

        assert transport._signal_close is True
        assert transport._transport_enabled is False

    def test_testonly_interrupt_transport(self):
        """Test that testonly_interrupt_transport sets the interrupt flag."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        assert transport._testonly_signal_interrupt is False

        transport.testonly_interrupt_transport()

        assert transport._testonly_signal_interrupt is True

    def test_send_message_disabled_raises(self):
        """Test that send_message raises RuntimeError when transport is disabled."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        # Transport is disabled by default
        assert transport._transport_enabled is False

        with pytest.raises(RuntimeError) as exc_info:
            transport.send_message({"command": "test"})

        assert "Command transport disabled" in str(exc_info.value)
        assert "Run start_transport first" in str(exc_info.value)

    def test_send_message_no_event_loop_raises(self):
        """Test that send_message raises when event loop is not available."""
        callback = MagicMock()
        transport = CommandTransport(callback)
        transport._transport_enabled = True
        transport._loop = None

        with pytest.raises(RuntimeError) as exc_info:
            transport.send_message({"command": "test"})
        assert "event loop not available" in str(exc_info.value)

    def test_send_message_enabled(self):
        """Test that send_message calls ws.send when transport is enabled."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        # Enable transport and set up mock event loop
        transport._transport_enabled = True

        # Create a mock websocket
        mock_ws = AsyncMock()
        mock_ws.closed = False
        transport._ws = mock_ws

        test_message = {"command": "power", "value": "on"}

        # Use a real event loop running in a thread to test send_message
        loop = asyncio.new_event_loop()
        transport._loop = loop
        transport._ws_send_lock = asyncio.Lock()

        def run_loop():
            loop.run_forever()

        t = threading.Thread(target=run_loop, daemon=True)
        t.start()
        try:
            transport.send_message(test_message)
            # Verify ws.send was called with the correct content
            mock_ws.send.assert_called_once_with(test_message)
        finally:
            loop.call_soon_threadsafe(loop.stop)
            t.join(timeout=5)

    def test_send_message_retry_on_failure(self):
        """Test that send_message retries on failure."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        transport._transport_enabled = True

        mock_ws = AsyncMock()
        mock_ws.closed = False
        mock_ws.send.side_effect = [
            Exception("Connection error"),
            Exception("Connection error"),
            None,  # Success on third attempt
        ]
        transport._ws = mock_ws

        test_message = {"command": "power", "value": "on"}

        loop = asyncio.new_event_loop()
        transport._loop = loop
        transport._ws_send_lock = asyncio.Lock()

        def run_loop():
            loop.run_forever()

        t = threading.Thread(target=run_loop, daemon=True)
        t.start()
        try:
            with patch("asyncio.sleep", new_callable=AsyncMock):
                transport.send_message(test_message)
            assert mock_ws.send.call_count == 3
            mock_ws.send.assert_called_with(test_message)
        finally:
            loop.call_soon_threadsafe(loop.stop)
            t.join(timeout=5)

    def test_send_message_max_retries(self):
        """Test that send_message raises RuntimeError after MAX_RETRY_COUNT failures."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        transport._transport_enabled = True

        mock_ws = AsyncMock()
        mock_ws.closed = False
        mock_ws.send.side_effect = Exception("Connection error")
        transport._ws = mock_ws

        test_message = {"command": "power", "value": "on"}

        loop = asyncio.new_event_loop()
        transport._loop = loop
        transport._ws_send_lock = asyncio.Lock()

        def run_loop():
            loop.run_forever()

        t = threading.Thread(target=run_loop, daemon=True)
        t.start()
        try:
            with patch("asyncio.sleep", new_callable=AsyncMock):
                with pytest.raises(RuntimeError, match="Failed to send command after"):
                    transport.send_message(test_message)
            assert mock_ws.send.call_count == 3
        finally:
            loop.call_soon_threadsafe(loop.stop)
            t.join(timeout=5)

    def test_ws_consume_message_calls_callback(self):
        """Test that _ws_consume_message calls the recv_callback."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        test_message = {"type": "status", "data": {"power": "on"}}

        transport._ws_consume_message(test_message)

        callback.assert_called_once_with(test_message)

    def test_ws_consume_message_with_various_messages(self):
        """Test _ws_consume_message with different message types."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        messages = [
            {"type": "status"},
            {"type": "update", "device": "fan1", "state": {"power": True}},
            {},
            {"complex": {"nested": {"data": [1, 2, 3]}}},
        ]

        for msg in messages:
            transport._ws_consume_message(msg)

        assert callback.call_count == len(messages)
        callback.assert_has_calls([call(msg) for msg in messages])

    def test_ws_consumer_handler(self):
        """Test _ws_consumer_handler receives and processes messages."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)

            # Create mock websocket with async iteration
            mock_ws = AsyncMock()
            test_messages = [
                '{"type": "status", "power": "on"}',
                '{"type": "update", "value": 123}',
            ]

            # Make the websocket async iterable
            mock_ws.__aiter__.return_value = iter(test_messages)

            # Run the consumer handler
            await transport._ws_consumer_handler(mock_ws)

            # Verify callback was called for each message
            assert callback.call_count == 2
            callback.assert_any_call({"type": "status", "power": "on"})
            callback.assert_any_call({"type": "update", "value": 123})

        asyncio.run(_test())

    def test_ws_consumer_handler_connection_closed(self):
        """Test _ws_consumer_handler handles ConnectionClosedError gracefully."""
        # Import the actual exception for testing
        import websockets.exceptions

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)

            # Create mock websocket that raises ConnectionClosedError
            mock_ws = AsyncMock()

            # Create an async generator that raises the exception
            async def async_iter():
                raise websockets.exceptions.ConnectionClosedError(None, None)
                yield  # pragma: no cover - never reached

            # Set up the mock to use our async generator
            mock_ws.__aiter__ = lambda self: async_iter()

            # Should not raise an exception
            await transport._ws_consumer_handler(mock_ws)

        asyncio.run(_test())

    def test_ws_consumer_handler_json_decode_error(self):
        """Test _ws_consumer_handler handles JSONDecodeError without propagating."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)

            mock_ws = AsyncMock()
            bad_messages = ["not-json", "also{bad"]

            mock_ws.__aiter__.return_value = iter(bad_messages)

            # Should not raise — JSONDecodeError is caught and logged
            await transport._ws_consumer_handler(mock_ws)

            # Callback should never have been called
            callback.assert_not_called()

        asyncio.run(_test())

    def test_ws_consumer_handler_unexpected_exception_logged(self):
        """Test _ws_consumer_handler logs unexpected exceptions from callback."""

        async def _test():
            callback = MagicMock(side_effect=AttributeError("missing field"))
            transport = CommandTransport(callback)

            mock_ws = AsyncMock()
            mock_ws.__aiter__.return_value = iter(['{"type": "status"}'])

            # Unexpected exception is caught by the broad handler and logged
            await transport._ws_consumer_handler(mock_ws)

            # Callback was called once and raised
            callback.assert_called_once()

        asyncio.run(_test())

    def test_ws_ping_handler_signal_close(self):
        """Test _ws_ping_handler closes WS when signal_close is set."""
        import websockets.exceptions

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._ws_send_lock = asyncio.Lock()

            # Set signal_close immediately
            transport._signal_close = True

            mock_ws = AsyncMock()

            # Mock asyncio.sleep to avoid delays and break the loop
            with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
                mock_sleep.side_effect = websockets.exceptions.ConnectionClosedError(None, None)

                await transport._ws_ping_handler(mock_ws)

            # Verify close was called
            mock_ws.close.assert_called()

        asyncio.run(_test())

    def test_ws_ping_handler_test_interrupt(self):
        """Test _ws_ping_handler closes WS when testonly_signal_interrupt is set."""
        import websockets.exceptions

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._ws_send_lock = asyncio.Lock()

            # Set test interrupt flag
            transport._testonly_signal_interrupt = True

            mock_ws = AsyncMock()

            # Mock asyncio.sleep to break after first iteration
            with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
                mock_sleep.side_effect = websockets.exceptions.ConnectionClosedError(None, None)

                await transport._ws_ping_handler(mock_ws)

            # Verify close was called
            mock_ws.close.assert_called()
            # Verify flag was reset
            assert transport._testonly_signal_interrupt is False

        asyncio.run(_test())

    def test_ws_ping_handler_sends_ping(self):
        """Test _ws_ping_handler sends ping messages."""
        import websockets.exceptions

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._ws_send_lock = asyncio.Lock()

            mock_ws = AsyncMock()

            # Create a counter to limit iterations
            iteration_count = [0]

            async def limited_sleep(duration):
                iteration_count[0] += 1
                if iteration_count[0] >= 2:
                    raise websockets.exceptions.ConnectionClosedError(None, None)

            with patch("asyncio.sleep", side_effect=limited_sleep):
                await transport._ws_ping_handler(mock_ws)

            # Verify ping was sent (at least once)
            assert mock_ws.send.call_count >= 1
            mock_ws.send.assert_called_with("2")

        asyncio.run(_test())

    def test_ws_ping_handler_connection_closed(self):
        """Test _ws_ping_handler breaks on ConnectionClosedError."""
        import websockets.exceptions

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._ws_send_lock = asyncio.Lock()

            mock_ws = AsyncMock()
            mock_ws.send.side_effect = websockets.exceptions.ConnectionClosedError(None, None)

            # Should exit gracefully
            await transport._ws_ping_handler(mock_ws)

            # Verify send was called before breaking
            mock_ws.send.assert_called_once_with("2")

        asyncio.run(_test())

    def test_ws_ping_handler_cancelled(self):
        """Test _ws_ping_handler handles CancelledError."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._ws_send_lock = asyncio.Lock()

            mock_ws = AsyncMock()
            mock_ws.send.side_effect = asyncio.CancelledError()

            # Should exit gracefully
            await transport._ws_ping_handler(mock_ws)

            # Verify send was called before breaking
            mock_ws.send.assert_called_once_with("2")

        asyncio.run(_test())

    def test_ws_handler_cancels_pending_tasks(self):
        """Test _ws_handler cancels pending tasks when one completes."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)

            mock_ws = AsyncMock()

            # Make consumer complete quickly
            mock_ws.__aiter__.return_value = iter([])

            # Track if ping task gets cancelled
            ping_cancelled = [False]

            async def mock_ping_handler(ws):
                try:
                    await asyncio.sleep(10)
                except asyncio.CancelledError:
                    ping_cancelled[0] = True
                    raise

            # Patch the handlers
            with patch.object(transport, "_ws_consumer_handler", return_value=asyncio.sleep(0)):
                with patch.object(transport, "_ws_ping_handler", side_effect=mock_ping_handler):
                    await transport._ws_handler(mock_ws)

            # Verify the pending task was cancelled
            assert ping_cancelled[0] is True

        asyncio.run(_test())

    def test_ws_handler_both_tasks_complete(self):
        """Test _ws_handler handles both tasks completing."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)

            mock_ws = AsyncMock()

            # Both tasks complete quickly
            async def quick_consumer(ws):
                pass

            async def quick_ping(ws):
                pass

            with patch.object(transport, "_ws_consumer_handler", side_effect=quick_consumer):
                with patch.object(transport, "_ws_ping_handler", side_effect=quick_ping):
                    await transport._ws_handler(mock_ws)

            # Should complete without errors

        asyncio.run(_test())

    def test_start_websocket_signal_close_before_connect(self):
        """Test _start_websocket exits if signal_close is set before connection."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._api_server_region = "us"
            transport._token = "test_token"
            transport._signal_close = True

            # Mock websockets.connect to yield once
            mock_ws = AsyncMock()

            async def mock_connect(url, *, logger, **kwargs):
                yield mock_ws

            with patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=mock_connect):
                await transport._start_websocket()

            # Handler should not be called since we break immediately
            assert transport._ws is None  # ws is not assigned when signal_close is True

        asyncio.run(_test())

    def test_start_websocket_auto_reconnect_false(self):
        """Test _start_websocket exits after disconnect when auto_reconnect is False."""
        import websockets.exceptions

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._api_server_region = "us"
            transport._token = "test_token"
            transport._auto_reconnect = False

            # Mock websockets.connect to yield once then raise ConnectionClosed
            mock_ws = AsyncMock()

            iteration_count = [0]

            async def mock_connect(url, *, logger, **kwargs):
                iteration_count[0] += 1
                if iteration_count[0] == 1:
                    yield mock_ws

            with patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=mock_connect):
                with patch.object(transport, "_ws_handler", side_effect=websockets.exceptions.ConnectionClosed(None, None)):
                    await transport._start_websocket()

            # Should only connect once
            assert iteration_count[0] == 1

        asyncio.run(_test())

    def test_start_websocket_auto_reconnect_true(self):
        """Test _start_websocket reconnects when auto_reconnect is True."""
        import websockets.exceptions

        async def _test():
            callback = MagicMock()
            reconnect_callback = MagicMock()
            transport = CommandTransport(callback, reconnect_callback)
            transport._api_server_region = "us"
            transport._token = "test_token"
            transport._auto_reconnect = True

            mock_ws = AsyncMock()

            connect_count = [0]

            async def mock_connect_factory(url, *, logger, **kwargs):
                if connect_count[0] < 3:
                    connect_count[0] += 1
                    yield mock_ws

            with patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=mock_connect_factory):
                # Handler raises exception first time to trigger reconnect
                call_count = [0]

                async def mock_handler(ws):
                    call_count[0] += 1
                    if call_count[0] == 1:
                        # First call raises exception to trigger reconnect
                        raise websockets.exceptions.ConnectionClosed(None, None)
                    else:
                        # Second call sets signal_close to stop reconnecting
                        transport._signal_close = True

                with patch.object(transport, "_ws_handler", side_effect=mock_handler):
                    await transport._start_websocket()

            # Handler should be called twice (once on first connection, once on reconnect)
            assert call_count[0] == 2
            reconnect_callback.assert_called_once_with()

        asyncio.run(_test())

    def test_start_websocket_url_format(self, caplog):
        """Test _start_websocket constructs the correct WebSocket URL."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._api_server_region = "eu"
            transport._token = "my_token_123"

            captured_url = [None]

            async def mock_connect(url, *, logger=None, **kwargs):
                logger = logger or logging.getLogger("websockets.client")
                logger.debug("WebSocket handshake: %s", url)
                logger.info("WebSocket connection detail: %s", url)
                logger.info("WebSocket connected")
                captured_url[0] = url
                # Signal close after capturing URL so the loop exits
                transport._signal_close = True
                # Yield nothing — the async for won't iterate
                return
                yield  # Make this an async generator  # pylint: disable=unreachable

            with patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=mock_connect):
                with patch.object(transport._recv_callback, "__call__"):
                    await transport._start_websocket()

            # Verify URL format
            assert captured_url[0] is not None
            url = str(captured_url[0])
            assert url.startswith("wss://wsb-eu.dreo-tech.com/websocket")
            assert "accessToken=my_token_123" in url
            assert "timestamp=" in url

        with caplog.at_level(logging.DEBUG):
            asyncio.run(_test())

        assert "WebSocket connected" in caplog.text
        assert "my_token_123" not in caplog.text

    def test_send_message_with_lock(self):
        """Test that send_message uses the lock correctly."""
        callback = MagicMock()
        transport = CommandTransport(callback)
        transport._transport_enabled = True

        mock_ws = AsyncMock()
        mock_ws.closed = False
        transport._ws = mock_ws

        loop = asyncio.new_event_loop()
        transport._loop = loop
        transport._ws_send_lock = asyncio.Lock()

        def run_loop():
            loop.run_forever()

        t = threading.Thread(target=run_loop, daemon=True)
        t.start()
        try:
            transport.send_message({"test": "data"})
            mock_ws.send.assert_called_once_with({"test": "data"})
        finally:
            loop.call_soon_threadsafe(loop.stop)
            t.join(timeout=5)

    def test_multiple_messages_sequential(self):
        """Test sending multiple messages sequentially."""
        callback = MagicMock()
        transport = CommandTransport(callback)
        transport._transport_enabled = True

        mock_ws = AsyncMock()
        mock_ws.closed = False
        transport._ws = mock_ws

        loop = asyncio.new_event_loop()
        transport._loop = loop
        transport._ws_send_lock = asyncio.Lock()

        def run_loop():
            loop.run_forever()

        t = threading.Thread(target=run_loop, daemon=True)
        t.start()
        try:
            messages = [
                {"command": "power", "value": "on"},
                {"command": "speed", "value": 5},
                {"command": "oscillate", "value": True},
            ]

            for msg in messages:
                transport.send_message(msg)

            assert mock_ws.send.call_count == 3
            for i, msg in enumerate(messages):
                assert mock_ws.send.call_args_list[i] == call(msg)
        finally:
            loop.call_soon_threadsafe(loop.stop)
            t.join(timeout=5)

    def test_recv_callback_not_called_without_messages(self):
        """Test that recv_callback is not called when no messages are received."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        # Just creating the transport shouldn't call the callback
        callback.assert_not_called()

        # Other operations shouldn't call it either
        transport.auto_reconnect = False
        transport.stop_transport()

        callback.assert_not_called()

    def test_thread_name(self):
        """Test that the WebSocket thread has the correct name."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        with patch.object(threading, "Thread") as mock_thread:
            mock_thread_instance = MagicMock()
            mock_thread_instance.is_alive.return_value = False
            mock_thread.return_value = mock_thread_instance

            transport.start_transport("us", "token")

            # Verify thread was created with correct name
            args, kwargs = mock_thread.call_args
            assert kwargs["name"] == "DreoWebSocketStream"

    def test_send_message_different_data_types(self):
        """Test send_message with different data types in the dict."""
        callback = MagicMock()
        transport = CommandTransport(callback)
        transport._transport_enabled = True

        mock_ws = AsyncMock()
        mock_ws.closed = False
        transport._ws = mock_ws

        loop = asyncio.new_event_loop()
        transport._loop = loop
        transport._ws_send_lock = asyncio.Lock()

        def run_loop():
            loop.run_forever()

        t = threading.Thread(target=run_loop, daemon=True)
        t.start()
        try:
            messages = [
                {"string": "value", "int": 42, "float": 3.14},
                {"bool": True, "none": None},
                {"list": [1, 2, 3], "nested": {"a": {"b": "c"}}},
            ]

            for msg in messages:
                transport.send_message(msg)

            assert mock_ws.send.call_count == len(messages)
        finally:
            loop.call_soon_threadsafe(loop.stop)
            t.join(timeout=5)

    def test_update_token(self):
        """Test that update_token updates the stored token."""
        callback = MagicMock()
        transport = CommandTransport(callback)
        transport._token = "old_token"

        transport.update_token("new_token")
        assert transport._token == "new_token"

    def test_reconnect_uses_fresh_token(self):
        """Test that WebSocket reconnect picks up a new token."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._api_server_region = "us"
            transport._token = "token_v1"

            captured_urls = []
            call_count = [0]

            async def mock_connect(url, *, logger, **kwargs):
                captured_urls.append(url)
                call_count[0] += 1
                if call_count[0] == 1:
                    # After first connection, update token and yield a mock WS
                    transport._token = "token_v2"
                    mock_ws = AsyncMock()
                    mock_ws.__aiter__ = MagicMock(return_value=iter([]))
                    yield mock_ws
                elif call_count[0] == 2:
                    # Second connection should use new token; signal close
                    transport._signal_close = True
                    return
                    yield  # pylint: disable=unreachable

            with patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=mock_connect):
                transport._auto_reconnect = True
                await transport._start_websocket()

            assert len(captured_urls) == 2
            assert "accessToken=token_v1" in captured_urls[0]
            assert "accessToken=token_v2" in captured_urls[1]

        asyncio.run(_test())

    @pytest.mark.parametrize("status", [401, 403])
    def test_websocket_reauthenticates_after_handshake_rejection(self, status):
        """A rejected handshake refreshes the PyDreo token on a worker thread."""
        manager = PyDreo("test@example.com", "password", token="expired-token")
        transport = manager._transport
        transport.update_token(manager.token)
        event_loop_thread = threading.get_ident()
        tokens = []

        def login(*, raise_on_rejection):
            assert raise_on_rejection
            assert threading.get_ident() != event_loop_thread
            assert manager.token is None
            manager.token = "refreshed-token"
            return True

        async def connect(url, **kwargs):
            tokens.append(parse_qs(urlsplit(url).query)["accessToken"][0])
            if len(tokens) == 1:
                raise InvalidStatus(Response(status, "Rejected", Headers()))
            yield AsyncMock()

        async def handle(ws):
            transport._signal_close = True

        with (
            patch.object(manager, "login", side_effect=login) as mock_login,
            patch.object(transport, "_ws_handler", side_effect=handle),
            patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=connect),
            patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep,
        ):
            asyncio.run(transport._start_websocket())

        mock_login.assert_called_once_with(raise_on_rejection=True)
        assert tokens == ["expired-token", "refreshed-token"]
        mock_sleep.assert_awaited_once_with(5)

    def test_websocket_backoff_caps_and_resets(self, caplog):
        """Consecutive failures cap the delay, and a connection resets it."""
        transport = CommandTransport(MagicMock())
        outcomes = iter([502] + [500] * 8 + [200, 500, 200])
        delays = []
        transport.update_token("secret-token")

        async def connect(url, **kwargs):
            status = next(outcomes, None)
            if status is None:
                transport._signal_close = True
                return
            if status == 502:
                raise OSError(url)
            if status != 200:
                raise InvalidStatus(Response(status, "Server Error", Headers()))
            yield AsyncMock()

        async def sleep(delay):
            delays.append(delay)

        async def handle(ws):
            if delays[-1] == 5:
                transport._signal_close = True

        with (
            caplog.at_level(logging.DEBUG),
            patch.object(transport, "_ws_handler", side_effect=handle),
            patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=connect),
            patch("asyncio.sleep", side_effect=sleep),
        ):
            asyncio.run(transport._start_websocket())

        assert delays == [5, 10, 20, 40, 80, 160, 300, 300, 300, 5]
        failures = [record for record in caplog.records if "WebSocket connection failed" in record.message]
        assert [record.levelno for record in failures] == [logging.WARNING] + [logging.DEBUG] * 8 + [logging.WARNING]
        assert "secret-token" not in caplog.text

    @pytest.mark.parametrize(
        ("password", "response"),
        [
            ("password", (None, 401)),
            ("password", (None, 403)),
            ("password", ({"code": 1, "msg": "Invalid credentials"}, 200)),
            (None, None),
        ],
    )
    def test_websocket_stops_after_credential_rejection(self, password, response, caplog):
        """Rejected or missing credentials stop reconnect and command-triggered restart."""
        manager = PyDreo("test@example.com", password, token="expired-token")
        transport = manager._transport
        transport.update_token(manager.token)
        transport._transport_enabled = True

        async def connect(url, **kwargs):
            raise InvalidStatus(Response(401, "Unauthorized", Headers()))
            yield

        async def stop_if_retry(delay):
            transport._signal_close = True

        with (
            patch.object(manager, "call_dreo_api", return_value=response) as login_api,
            patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=connect) as mock_connect,
            patch("asyncio.sleep", side_effect=stop_if_retry) as mock_sleep,
        ):
            asyncio.run(transport._start_websocket())

        mock_connect.assert_called_once()
        assert login_api.call_count == (1 if password else 0)
        mock_sleep.assert_not_called()
        assert "WebSocket reconnect stopped" in caplog.text
        with pytest.raises(RuntimeError, match="Command transport disabled"):
            transport.send_message({})

    @pytest.mark.parametrize("failure", [(None, None), (None, 503), RuntimeError("secret-token")])
    def test_websocket_retries_transient_relogin_failures(self, failure, caplog):
        """Transient login errors use capped reconnect backoff until the service recovers."""
        manager = PyDreo("test@example.com", "password", token="expired-token")
        transport = manager._transport
        transport.update_token(manager.token)
        transport._transport_enabled = True
        attempts = []
        delays = []

        async def connect(url, **kwargs):
            attempts.append(parse_qs(urlsplit(url).query)["accessToken"][0])
            if len(attempts) <= 8:
                raise InvalidStatus(Response(401, "Unauthorized", Headers()))
            transport._signal_close = True
            yield AsyncMock()

        async def sleep(delay):
            delays.append(delay)

        success = ({"code": 0, "data": {"region": manager.auth_region, "access_token": "refreshed-token"}}, 200)
        with (
            patch.object(manager, "call_dreo_api", side_effect=[failure] * 7 + [success]) as login_api,
            patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=connect),
            patch("asyncio.sleep", side_effect=sleep),
        ):
            asyncio.run(transport._start_websocket())

        assert login_api.call_count == 8
        assert transport._transport_enabled
        assert attempts == ["expired-token"] * 8 + ["refreshed-token"]
        assert delays == [5, 10, 20, 40, 80, 160, 300, 300]
        assert "secret-token" not in caplog.text

    @pytest.mark.parametrize("phase", ["handshake", "backoff", "connected"])
    def test_stop_transport_interrupts_websocket_task(self, phase):
        """Stop the WebSocket thread from each of its long-running waits."""
        transport = CommandTransport(MagicMock())
        waiting = threading.Event()
        cleaned_up = threading.Event()
        socket_closed = threading.Event()

        async def wait_until_cancelled():
            waiting.set()
            try:
                await asyncio.Future()
            finally:
                cleaned_up.set()

        async def connect(url, **kwargs):
            if phase == "backoff":
                raise InvalidStatus(Response(503, "Unavailable", Headers()))
            if phase == "handshake":
                await wait_until_cancelled()
                return
            try:
                yield AsyncMock()
            finally:
                socket_closed.set()

        async def sleep(delay):
            if phase == "backoff":
                await wait_until_cancelled()

        async def consume(ws):
            await wait_until_cancelled()

        async def ping(ws):
            await asyncio.Future()

        with (
            patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=connect) as mock_connect,
            patch("asyncio.sleep", side_effect=sleep),
            patch.object(transport, "_ws_consumer_handler", side_effect=consume),
            patch.object(transport, "_ws_ping_handler", side_effect=ping),
        ):
            transport.start_transport("us", "test-token")
            try:
                assert waiting.wait(timeout=2)
            finally:
                start = time.monotonic()
                transport.stop_transport()

            assert time.monotonic() - start < 2
            assert cleaned_up.is_set()
            assert socket_closed.is_set() == (phase == "connected")
            assert not transport._event_thread.is_alive()
            assert transport._websocket_task is None
            mock_connect.assert_called_once()

    def test_start_websocket_clears_loop_on_normal_exit(self):
        """Test that _start_websocket clears _loop via finally block on normal exit."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._api_server_region = "us"
            transport._token = "test_token"
            transport._signal_close = True  # Exit immediately

            async def mock_connect(url, *, logger, **kwargs):
                yield AsyncMock()

            with patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=mock_connect):
                await transport._start_websocket()

            # Loop must be None after _start_websocket exits
            assert transport._loop is None

        asyncio.run(_test())

    def test_start_websocket_clears_loop_on_unhandled_exception(self):
        """Test that _start_websocket clears _loop even when a BaseException escapes."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)
            transport._api_server_region = "us"
            transport._token = "test_token"
            transport._auto_reconnect = True

            # Simulate an unhandled BaseException (not caught by except Exception)
            async def mock_connect(url, *, logger, **kwargs):
                raise BaseException("simulated crash")  # noqa: TRY301 - intentional
                yield  # pylint: disable=unreachable

            with patch("custom_components.dreo.pydreo.commandtransport.websockets.connect", side_effect=mock_connect):
                with pytest.raises(BaseException, match="simulated crash"):
                    await transport._start_websocket()

            # Loop must still be cleared by the finally block
            assert transport._loop is None
            assert transport._ws is None

        asyncio.run(_test())

    def test_ws_handler_done_task_cancelled_does_not_raise(self):
        """Test that _ws_handler handles CancelledError from task.exception() gracefully."""

        async def _test():
            callback = MagicMock()
            transport = CommandTransport(callback)

            mock_ws = AsyncMock()

            # Create a real task that gets cancelled so task.exception() raises CancelledError
            async def long_running():
                await asyncio.sleep(100)

            async def quick_consumer(ws):
                pass

            async def mock_ping_handler(ws):
                # This task will end up in "done" but in a cancelled state.
                # We simulate this by cancelling the task from the outside.
                await asyncio.sleep(100)

            with patch.object(transport, "_ws_consumer_handler", side_effect=quick_consumer):
                with patch.object(transport, "_ws_ping_handler", side_effect=mock_ping_handler):
                    # Should complete without raising CancelledError
                    await transport._ws_handler(mock_ws)

        asyncio.run(_test())

    def test_send_message_restarts_dead_thread(self):
        """Test that send_message auto-restarts transport when thread has died."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        # Simulate a dead thread (transport enabled but thread is not alive)
        transport._transport_enabled = True
        transport._api_server_region = "us"
        transport._token = "test_token"

        dead_thread = MagicMock()
        dead_thread.is_alive.return_value = False
        transport._event_thread = dead_thread

        # _loop is None (as it would be after thread death with finally block)
        transport._loop = None

        mock_ws = AsyncMock()
        mock_ws.closed = False

        restart_called = [False]

        def fake_start_transport(region, token):
            restart_called[0] = True
            # Simulate the new thread starting and setting up the loop
            loop = asyncio.new_event_loop()
            transport._loop = loop
            transport._ws_send_lock = asyncio.Lock()
            transport._ws = mock_ws

            def run_loop():
                loop.run_forever()

            t = threading.Thread(target=run_loop, daemon=True)
            t.start()
            transport._event_thread = t

        try:
            with patch.object(transport, "start_transport", side_effect=fake_start_transport):
                transport.send_message({"command": "test"})

            assert restart_called[0] is True
            mock_ws.send.assert_called_once_with({"command": "test"})
        finally:
            if transport._loop:
                transport._loop.call_soon_threadsafe(transport._loop.stop)
                transport._event_thread.join(timeout=5)
                transport._loop.close()

    def test_send_message_no_restart_when_transport_disabled(self):
        """Test that send_message does not try to restart when transport is disabled."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        transport._transport_enabled = False
        transport._loop = None

        dead_thread = MagicMock()
        dead_thread.is_alive.return_value = False
        transport._event_thread = dead_thread

        with patch.object(transport, "start_transport") as mock_start:
            with pytest.raises(RuntimeError, match="Command transport disabled"):
                transport.send_message({"command": "test"})

        # start_transport should NOT be called when transport is disabled
        mock_start.assert_not_called()

    def test_send_message_raises_if_restart_fails(self):
        """Test that send_message raises if loop is still unavailable after restart attempt."""
        callback = MagicMock()
        transport = CommandTransport(callback)

        transport._transport_enabled = True
        transport._api_server_region = "us"
        transport._token = "test_token"
        transport._loop = None

        dead_thread = MagicMock()
        dead_thread.is_alive.return_value = False
        transport._event_thread = dead_thread

        def fake_start_transport(region, token):
            # Simulate start_transport that doesn't actually initialize the loop
            pass

        with (
            patch.object(transport, "start_transport", side_effect=fake_start_transport),
            patch.object(commandtransport, "time") as clock,
        ):
            clock.monotonic.side_effect = [0, 10]
            with pytest.raises(RuntimeError, match="WebSocket event loop not available"):
                transport.send_message({"command": "test"})

    def test_send_message_cannot_restart_after_stop(self):
        """A send that observed a dead thread must respect a concurrent stop."""
        transport = CommandTransport(MagicMock())
        transport._transport_enabled = True
        dead_thread = MagicMock()
        transport._event_thread = dead_thread

        def is_alive():
            dead_thread.is_alive.side_effect = None
            dead_thread.is_alive.return_value = False
            transport.stop_transport()
            return False

        # Stop after send_message's initial enabled check and before it restarts.
        dead_thread.is_alive.side_effect = is_alive
        with patch.object(transport, "start_transport", side_effect=RuntimeError("Unexpected restart")) as start:
            with pytest.raises(RuntimeError, match="Command transport disabled"):
                transport.send_message({"command": "test"})

        start.assert_not_called()
        assert transport._signal_close
