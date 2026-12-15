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
    from outcome import Value as _Value
    from trio import lowlevel as _trio
except ImportError:
    _Value = None
    _trio = None


def _waiter():
    task = _trio.current_task()
    run_sync_soon = _trio.current_trio_token().run_sync_soon
    aborted = False

    # NOTE: aborting the operation doesn't retract a callback that was already scheduled
    def _wake(ok, *vals):
        if not aborted:
            _trio.reschedule(task, _Value(vals if ok else None))

    def wait(cancel):
        def _abort(_):
            nonlocal aborted
            aborted = True
            cancel()
            return _trio.Abort.SUCCEEDED

        return _trio.wait_task_rescheduled(_abort)

    return partial(run_sync_soon, _wake, True), partial(run_sync_soon, _wake, False), wait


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
        ok, _, wait = _waiter()
        if (cancel := self._inner.watch(ok)) is None:
            return
        await wait(cancel)

    async def read(self) -> bytes:
        ok, err, wait = _waiter()
        if (cancel := self._inner.read(ok, err)) is None:
            raise RSGIProtocolError
        if (res := await wait(cancel)) is None:
            raise RSGIReadError
        return res[0]

    def reader(self) -> TrioRSGIHTTPReader:
        return TrioRSGIHTTPReader(self._inner.reader())

    def writer(self, *args, **kwargs) -> TrioRSGIHTTPWriter:
        return TrioRSGIHTTPWriter(self._inner.writer(*args, **kwargs))


class TrioRSGIHTTPReader:
    __slots__ = ['_inner']

    def __init__(self, inner: HTTPReader):
        self._inner = inner

    async def read(self) -> tuple[bytes, bool]:
        ok, err, wait = _waiter()
        if (res := await wait(self._inner.read(ok, err))) is None:
            raise RSGIReadError
        return res

    async def __aiter__(self) -> AsyncIterator[bytes]:
        while True:
            ok, err, wait = _waiter()
            if (res := await wait(self._inner.read(ok, err))) is None:
                raise RSGIReadError
            data, eof = res
            yield data

            if eof:
                break


class TrioRSGIHTTPWriter(_HTTPWriterWrapper):
    __slots__ = []

    async def _write(self, method, data) -> None:
        ok, err, wait = _waiter()
        if await wait(method(data, ok, err)) is None:
            raise RSGIProtocolClosed

    def write_bytes(self, data) -> Awaitable[None]:
        return self._write(self._inner.write_bytes, data)

    def write_str(self, data) -> Awaitable[None]:
        return self._write(self._inner.write_str, data)


class TrioRSGIWebsocketProtocol(_WebsocketProtocolWrapper):
    __slots__ = []

    async def accept(self) -> tuple[TrioRSGIWebsocketReader, TrioRSGIWebsocketWriter]:
        ok, err, wait = _waiter()
        if (res := await wait(self._inner.accept(ok, err))) is None:
            raise RSGIProtocolError
        return TrioRSGIWebsocketReader(res[0]), TrioRSGIWebsocketWriter(res[1])


class TrioRSGIWebsocketReader:
    __slots__ = ['_inner']

    def __init__(self, inner: WebsocketReader):
        self._inner = inner

    async def read(self) -> WebsocketMessage:
        ok, err, wait = _waiter()
        if (res := await wait(self._inner.read(ok, err))) is None:
            raise RSGIProtocolClosed
        return res[0]


class TrioRSGIWebsocketWriter(_WebsocketWriterWrapper):
    __slots__ = []

    async def _write(self, method, data) -> None:
        ok, err, wait = _waiter()
        if await wait(method(data, ok, err)) is None:
            raise RSGIProtocolClosed

    def write_bytes(self, data) -> Awaitable[None]:
        return self._write(self._inner.write_bytes, data)

    def write_str(self, data) -> Awaitable[None]:
        return self._write(self._inner.write_str, data)
