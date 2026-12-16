from __future__ import annotations

import time
from collections.abc import AsyncIterator, Awaitable
from functools import partial

from ..._interop import App as _App
from ...log import logger
from ..types import (
    HTTPProtocol,
    RSGIProtocolClosed,
    RSGIProtocolError,
    RSGIReadError,
    Scope,
    WebsocketMessage,
    WebsocketProtocol,
)
from . import (
    HTTPReader,
    WebsocketReader,
    _build_access_logger,
    _HTTPProtocolLoggingWrapper,
    _HTTPProtocolWrapper,
    _HTTPWriterWrapper,
    _WebsocketProtocolWrapper,
    _WebsocketWriterWrapper,
)


try:
    from trio import lowlevel as _trio
except ImportError:
    _trio = None


def _waiter():
    task = _trio.current_task()
    waiting = False

    # NOTE: the callback might run before the task waits (and thus it won't), or after it got cancelled
    def _wake():
        if waiting:
            _trio.reschedule(task)

    def wait(cancel):
        nonlocal waiting
        waiting = True

        def _abort(_):
            nonlocal waiting
            waiting = False
            cancel()
            return _trio.Abort.SUCCEEDED

        return _trio.wait_task_rescheduled(_abort)

    return partial(_trio.current_trio_token().run_sync_soon, _wake), wait


class TrioRSGIApp(_App):
    __slots__ = ['_inner', '_log', '_run_sync_soon']

    def __init__(self, app, access_log_fmt=False):
        self._inner = app
        self._log = _build_access_logger(access_log_fmt)

    async def _http(self, proto: HTTPProtocol, scope: Scope):
        try:
            await self._inner(scope, TrioRSGIHTTPProtocol(proto))
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto.close()

    async def _ws(self, proto: WebsocketProtocol, scope: Scope):
        try:
            await self._inner(scope, TrioRSGIWebsocketProtocol(proto))
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto.close()

    async def _http_wlog(self, proto: HTTPProtocol, scope: Scope):
        rt, mt = time.time(), time.perf_counter()
        lproto = _HTTPProtocolLoggingWrapper(proto)
        try:
            await self._inner(scope, TrioRSGIHTTPProtocol(lproto))
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto.close()
            self._log(rt, time.perf_counter() - mt, scope, lproto._status)

    def _ws_wlog(self, proto: WebsocketProtocol, scope: Scope):
        self._log(time.time(), 0, scope, 101)
        return self._ws(proto, scope)

    def build(self, access_log=False):
        self._run_sync_soon = _trio.current_trio_token().run_sync_soon
        return super().build(access_log)

    def on_request(self, proto: HTTPProtocol, scope: Scope):
        self._run_sync_soon(_trio.spawn_system_task, self._http, proto, scope)

    def on_websocket(self, proto: WebsocketProtocol, scope: Scope):
        self._run_sync_soon(_trio.spawn_system_task, self._ws, proto, scope)

    def on_request_wlog(self, proto: HTTPProtocol, scope: Scope):
        self._run_sync_soon(_trio.spawn_system_task, self._http_wlog, proto, scope)

    def on_websocket_wlog(self, proto: WebsocketProtocol, scope: Scope):
        self._run_sync_soon(_trio.spawn_system_task, self._ws_wlog, proto, scope)


class TrioRSGIHTTPProtocol(_HTTPProtocolWrapper):
    __slots__ = []

    async def watch(self) -> None:
        wake, wait = _waiter()
        if (cancel := self._inner.watch(wake)) is None:
            return
        await wait(cancel)

    async def read(self) -> bytes:
        wake, wait = _waiter()
        ret = []

        def _ok(data):
            ret.append(data)
            wake()

        if (cancel := self._inner.read(_ok, wake)) is None:
            raise RSGIProtocolError
        await wait(cancel)

        if not ret:
            raise RSGIReadError
        return ret[0]

    def reader(self) -> TrioRSGIHTTPReader:
        return TrioRSGIHTTPReader(self._inner.reader())

    def writer(self, *args, **kwargs) -> TrioRSGIHTTPWriter:
        return TrioRSGIHTTPWriter(self._inner.writer(*args, **kwargs))


class TrioRSGIHTTPReader:
    __slots__ = ['_inner']

    def __init__(self, inner: HTTPReader):
        self._inner = inner

    async def read(self) -> tuple[bytes, bool]:
        wake, wait = _waiter()
        ret = []

        def _ok(*vals):
            ret.append(vals)
            wake()

        await wait(self._inner.read(_ok, wake))

        if not ret:
            raise RSGIReadError
        return ret[0]

    async def __aiter__(self) -> AsyncIterator[bytes]:
        ret = []

        def _ok(*vals):
            ret.append(vals)
            wake()

        while True:
            wake, wait = _waiter()
            await wait(self._inner.read(_ok, wake))

            if not ret:
                raise RSGIReadError
            data, eof = ret.pop()
            yield data

            if eof:
                break


class TrioRSGIHTTPWriter(_HTTPWriterWrapper):
    __slots__ = []

    async def _write(self, method, data) -> None:
        wake, wait = _waiter()
        failed = False

        def _err():
            nonlocal failed
            failed = True
            wake()

        if (cancel := method(data, wake, _err)) is not None:
            await wait(cancel)
        if failed:
            raise RSGIProtocolClosed

    def write_bytes(self, data) -> Awaitable[None]:
        return self._write(self._inner.write_bytes, data)

    def write_str(self, data) -> Awaitable[None]:
        return self._write(self._inner.write_str, data)


class TrioRSGIWebsocketProtocol(_WebsocketProtocolWrapper):
    __slots__ = []

    async def accept(self) -> tuple[TrioRSGIWebsocketReader, TrioRSGIWebsocketWriter]:
        wake, wait = _waiter()
        ret = []

        def _ok(*vals):
            ret.append(vals)
            wake()

        await wait(self._inner.accept(_ok, wake))

        if not ret:
            raise RSGIProtocolError
        reader, writer = ret[0]
        return TrioRSGIWebsocketReader(reader), TrioRSGIWebsocketWriter(writer)


class TrioRSGIWebsocketReader:
    __slots__ = ['_inner']

    def __init__(self, inner: WebsocketReader):
        self._inner = inner

    async def read(self) -> WebsocketMessage:
        wake, wait = _waiter()
        ret = []

        def _ok(message):
            ret.append(message)
            wake()

        await wait(self._inner.read(_ok, wake))

        if not ret:
            raise RSGIProtocolClosed
        return ret[0]


class TrioRSGIWebsocketWriter(_WebsocketWriterWrapper):
    __slots__ = []

    async def _write(self, method, data) -> None:
        wake, wait = _waiter()
        failed = False

        def _err():
            nonlocal failed
            failed = True
            wake()

        await wait(method(data, wake, _err))
        if failed:
            raise RSGIProtocolClosed

    def write_bytes(self, data) -> Awaitable[None]:
        return self._write(self._inner.write_bytes, data)

    def write_str(self, data) -> Awaitable[None]:
        return self._write(self._inner.write_str, data)
