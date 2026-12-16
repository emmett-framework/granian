from __future__ import annotations

import time
from collections.abc import Generator, Iterator
from typing import Any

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
    import tonio

    _TonioCancelled = tonio.exceptions.CancelledError
except Exception:
    tonio = None
    _TonioCancelled = None


class TonioGenRSGIApp(_App):
    __slots__ = ['_inner', '_log']

    def __init__(self, app, access_log_fmt=False):
        self._inner = app
        self._log = _build_access_logger(access_log_fmt)

    def _http(self, proto: HTTPProtocol, scope: Scope):
        try:
            yield self._inner(scope, TonioGenRSGIHTTPProtocol(proto))
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto.close()

    def _ws(self, proto: WebsocketProtocol, scope: Scope):
        try:
            yield self._inner(scope, TonioGenRSGIWebsocketProtocol(proto))
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto.close()

    def _http_wlog(self, proto: HTTPProtocol, scope: Scope):
        rt, mt = time.time(), time.perf_counter()
        lproto = _HTTPProtocolLoggingWrapper(proto)
        try:
            yield self._inner(scope, TonioGenRSGIHTTPProtocol(lproto))
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto.close()
            tonio.spawn.without_tracking(
                tonio.spawn_blocking(self._log, rt, time.perf_counter() - mt, scope, lproto._status)
            )

    def _ws_wlog(self, proto: WebsocketProtocol, scope: Scope):
        tonio.spawn.without_tracking(tonio.spawn_blocking(self._log, time.time(), 0, scope, 101))
        return self._ws(proto, scope)

    def on_request(self, proto: HTTPProtocol, scope: Scope):
        tonio.spawn.without_tracking(self._http(proto, scope))

    def on_websocket(self, proto: WebsocketProtocol, scope: Scope):
        tonio.spawn.without_tracking(self._ws(proto, scope))

    def on_request_wlog(self, proto: HTTPProtocol, scope: Scope):
        tonio.spawn.without_tracking(self._http_wlog(proto, scope))

    def on_websocket_wlog(self, proto: WebsocketProtocol, scope: Scope):
        tonio.spawn.without_tracking(self._ws_wlog(proto, scope))


class TonioGenRSGIHTTPProtocol(_HTTPProtocolWrapper):
    __slots__ = []

    def watch(self) -> Generator[Any, Any, None]:
        event = tonio.Event()
        if (cancel := self._inner.watch(event.set)) is None:
            return
        try:
            yield event.wait()
        except _TonioCancelled:
            cancel()
            raise

    def read(self) -> Generator[Any, Any, bytes]:
        event = tonio.Event()
        ret = tonio.Result()

        def _ok(data):
            ret.store(data)
            event.set()

        def _err():
            event.set()

        if (cancel := self._inner.read(_ok, _err)) is None:
            raise RSGIProtocolError
        try:
            yield event.wait()
        except _TonioCancelled:
            cancel()
            raise

        if (res := ret.fetch()) is None:
            raise RSGIReadError
        return res

    def reader(self) -> TonioGenRSGIHTTPReader:
        return TonioGenRSGIHTTPReader(self._inner.reader())

    def writer(self, *args, **kwargs) -> TonioGenRSGIHTTPWriter:
        return TonioGenRSGIHTTPWriter(self._inner.writer(*args, **kwargs))


class TonioGenRSGIHTTPReader:
    __slots__ = ['_inner']

    def __init__(self, inner: HTTPReader):
        self._inner = inner

    def read(self) -> Generator[Any, Any, tuple[bytes, bool]]:
        event = tonio.Event()
        ret = tonio.Result()

        def _ok(*vals):
            ret.store(vals)
            event.set()

        def _err():
            event.set()

        cancel = self._inner.read(_ok, _err)
        try:
            yield event.wait()
        except _TonioCancelled:
            cancel()
            raise

        if (res := ret.fetch()) is None:
            raise RSGIReadError
        return res

    def __iter__(self) -> Iterator[Generator[Any, Any, bytes]]:
        event = tonio.Event()
        ret = []
        eof = False

        def _ok(*vals):
            ret.append(vals)
            event.set()

        def _err():
            ret.append(None)
            event.set()

        def _next():
            nonlocal eof
            cancel = self._inner.read(_ok, _err)
            try:
                yield event.wait()
            except _TonioCancelled:
                cancel()
                raise
            event.clear()

            if (res := ret.pop()) is None:
                raise RSGIReadError
            data, eof = res
            return data

        while not eof:
            yield _next()


class TonioGenRSGIHTTPWriter(_HTTPWriterWrapper):
    __slots__ = []

    def _write(self, method, data):
        event = tonio.Event()
        ret = tonio.Result()

        def _err():
            ret.store(True)
            event.set()

        if (cancel := method(data, event.set, _err)) is not None:
            try:
                yield event.wait()
            except _TonioCancelled:
                cancel()
                raise

        if ret.fetch():
            raise RSGIProtocolClosed

    def write_bytes(self, data) -> Generator[Any, Any, None]:
        return self._write(self._inner.write_bytes, data)

    def write_str(self, data) -> Generator[Any, Any, None]:
        return self._write(self._inner.write_str, data)


class TonioGenRSGIWebsocketProtocol(_WebsocketProtocolWrapper):
    __slots__ = []

    def accept(self) -> Generator[Any, Any, tuple[TonioGenRSGIWebsocketReader, TonioGenRSGIWebsocketWriter]]:
        event = tonio.Event()
        ret = tonio.Result()

        def _ok(*vals):
            ret.store(vals)
            event.set()

        def _err():
            event.set()

        cancel = self._inner.accept(_ok, _err)
        try:
            yield event.wait()
        except _TonioCancelled:
            cancel()
            raise

        if (res := ret.fetch()) is None:
            raise RSGIProtocolError
        return TonioGenRSGIWebsocketReader(res[0]), TonioGenRSGIWebsocketWriter(res[1])


class TonioGenRSGIWebsocketReader:
    __slots__ = ['_inner']

    def __init__(self, inner: WebsocketReader):
        self._inner = inner

    def read(self) -> Generator[Any, Any, WebsocketMessage]:
        event = tonio.Event()
        ret = tonio.Result()

        def _ok(data):
            ret.store(data)
            event.set()

        def _err():
            event.set()

        cancel = self._inner.read(_ok, _err)
        try:
            yield event.wait()
        except _TonioCancelled:
            cancel()
            raise

        if (res := ret.fetch()) is None:
            raise RSGIProtocolClosed
        return res


class TonioGenRSGIWebsocketWriter(_WebsocketWriterWrapper):
    __slots__ = []

    def _write(self, method, data):
        event = tonio.Event()
        ret = tonio.Result()

        def _ok():
            event.set()

        def _err():
            ret.store(True)
            event.set()

        cancel = method(data, _ok, _err)
        try:
            yield event.wait()
        except _TonioCancelled:
            cancel()
            raise

        if ret.fetch():
            raise RSGIProtocolClosed

    def write_bytes(self, data) -> Generator[Any, Any, None]:
        return self._write(self._inner.write_bytes, data)

    def write_str(self, data) -> Generator[Any, Any, None]:
        return self._write(self._inner.write_str, data)
