from __future__ import annotations

import threading
import time
from collections.abc import Iterator

from ..._interop import App as _App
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


class SyncRSGIApp(_App):
    __slots__ = ['_inner', '_log']

    def __init__(self, app, access_log_fmt=False):
        self._inner = app
        self._log = _build_access_logger(access_log_fmt)

    def on_request(self, proto: HTTPProtocol, scope: Scope):
        try:
            self._inner(scope, SyncRSGIHTTPProtocol(proto))
        finally:
            proto.close()

    def on_websocket(self, proto: WebsocketProtocol, scope: Scope):
        try:
            self._inner(scope, SyncRSGIWSProtocol(proto))
        finally:
            proto.close()

    def on_request_wlog(self, proto: HTTPProtocol, scope: Scope):
        rt, mt = time.time(), time.perf_counter()
        lproto = _HTTPProtocolLoggingWrapper(proto)
        try:
            self._inner(scope, SyncRSGIHTTPProtocol(lproto))
        finally:
            proto.close()
            self._log(rt, time.perf_counter() - mt, scope, lproto._status)

    def on_websocket_wlog(self, proto: WebsocketProtocol, scope: Scope):
        self._log(time.time(), 0, scope, 101)
        self.on_websocket(proto, scope)


class SyncRSGIHTTPProtocol(_HTTPProtocolWrapper):
    __slots__ = []

    def watch(self):
        flag = threading.Lock()
        flag.acquire()
        if self._inner.watch(flag.release) is None:
            return
        flag.acquire()

    def read(self):
        flag = threading.Lock()
        flag.acquire()
        ret = []

        def _ok(data):
            ret.append(data)
            flag.release()

        def _err():
            ret.append(None)
            flag.release()

        if self._inner.read(_ok, _err) is None:
            raise RSGIProtocolError
        flag.acquire()

        if (data := ret[0]) is None:
            raise RSGIReadError
        return data

    def reader(self) -> SyncRSGIHTTPReader:
        return SyncRSGIHTTPReader(self._inner.reader())

    def writer(self, *args, **kwargs) -> SyncRSGIHTTPWriter:
        return SyncRSGIHTTPWriter(self._inner.writer(*args, **kwargs))


class SyncRSGIHTTPReader:
    __slots__ = ['_inner']

    def __init__(self, inner: HTTPReader):
        self._inner = inner

    def read(self) -> tuple[bytes, bool]:
        flag = threading.Lock()
        flag.acquire()
        ret = []

        def _ok(*vals):
            ret.append(vals)
            flag.release()

        def _err():
            ret.append(None)
            flag.release()

        self._inner.read(_ok, _err)
        flag.acquire()

        if (res := ret[0]) is None:
            raise RSGIReadError
        return res

    def __iter__(self) -> Iterator[bytes]:
        flag = threading.Lock()
        flag.acquire()
        ret = []

        def _ok(*vals):
            ret.append(vals)
            flag.release()

        def _err():
            ret.append(None)
            flag.release()

        while True:
            self._inner.read(_ok, _err)
            flag.acquire()

            if (res := ret.pop()) is None:
                raise RSGIReadError
            data, eof = res
            yield data

            if eof:
                break


class SyncRSGIHTTPWriter(_HTTPWriterWrapper):
    __slots__ = []

    def _write(self, method, data) -> None:
        flag = threading.Lock()
        flag.acquire()
        failed = False

        def _err():
            nonlocal failed
            failed = True
            flag.release()

        if method(data, flag.release, _err) is not None:
            flag.acquire()
        if failed:
            raise RSGIProtocolClosed

    def write_bytes(self, data) -> None:
        return self._write(self._inner.write_bytes, data)

    def write_str(self, data) -> None:
        return self._write(self._inner.write_str, data)


class SyncRSGIWSProtocol(_WebsocketProtocolWrapper):
    __slots__ = []

    def accept(self):
        flag = threading.Lock()
        flag.acquire()
        ret = []

        def _ok(*vals):
            ret.append(vals)
            flag.release()

        def _err():
            ret.append(None)
            flag.release()

        self._inner.accept(_ok, _err)
        flag.acquire()

        if (res := ret[0]) is None:
            raise RSGIProtocolError
        return SyncRSGIWebsocketReader(res[0]), SyncRSGIWebsocketWriter(res[1])


class SyncRSGIWebsocketReader:
    __slots__ = ['_inner']

    def __init__(self, inner: WebsocketReader):
        self._inner = inner

    def read(self) -> WebsocketMessage:
        flag = threading.Lock()
        flag.acquire()
        ret = []

        def _ok(data):
            ret.append(data)
            flag.release()

        def _err():
            ret.append(None)
            flag.release()

        self._inner.read(_ok, _err)
        flag.acquire()

        if (res := ret[0]) is None:
            raise RSGIProtocolClosed
        return res


class SyncRSGIWebsocketWriter(_WebsocketWriterWrapper):
    __slots__ = []

    def _write(self, method, data):
        flag = threading.Lock()
        flag.acquire()
        ret = []

        def _ok():
            ret.append(False)
            flag.release()

        def _err():
            ret.append(True)
            flag.release()

        method(data, _ok, _err)
        flag.acquire()

        is_err = ret[0]
        if is_err:
            raise RSGIProtocolClosed

    def write_bytes(self, data):
        return self._write(self._inner.write_bytes, data)

    def write_str(self, data):
        return self._write(self._inner.write_str, data)
