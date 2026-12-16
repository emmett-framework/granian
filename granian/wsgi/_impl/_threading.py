import time

from ..._interop import App as _App
from . import Response, _build_access_logger, _build_basic_environ


class ResponseIterWrap:
    __slots__ = ['inner', '__next__']

    def __init__(self, inner):
        self.inner = inner
        self.__next__ = iter(inner).__next__

    def close(self):
        self.inner.close()


class ThreadingWSGIApp(_App):
    __slots__ = ['_inner', '_log', '_environ', '_prefix_len']

    def __init__(self, app, scope_opts=None, access_log_fmt=None):
        self._inner = app
        self._log = _build_access_logger(access_log_fmt)
        self._environ = _build_basic_environ(scope_opts or {})
        self._prefix_len = len(self._environ['SCRIPT_NAME'])

    def on_request(self, proto, scope):
        resp = Response()
        environ = self._environ | scope
        if self._environ['SCRIPT_NAME']:
            environ['PATH_INFO'] = scope['PATH_INFO'][self._prefix_len :] or '/'

        try:
            rv = self._inner(environ, resp)
            if isinstance(rv, list):
                proto.response_bytes(resp.status, resp.headers, b''.join(rv))
            else:
                proto.response_iter(resp.status, resp.headers, ResponseIterWrap(rv))
        finally:
            proto._close()

    def on_request_wlog(self, proto, scope):
        rt, mt = time.time(), time.perf_counter()
        resp = Response()
        environ = self._environ | scope
        if self._environ['SCRIPT_NAME']:
            environ['PATH_INFO'] = scope['PATH_INFO'][self._prefix_len :] or '/'

        try:
            rv = self._inner(environ, resp)
            if isinstance(rv, list):
                proto.response_bytes(resp.status, resp.headers, b''.join(rv))
            else:
                proto.response_iter(resp.status, resp.headers, ResponseIterWrap(rv))
            self._log(rt, time.perf_counter() - mt, scope, resp.status)
        except BaseException:
            self._log(rt, time.perf_counter() - mt, scope, 500)
            raise
        finally:
            proto._close()

    def on_websocket(self, proto, scope):
        raise NotImplementedError

    def on_websocket_wlog(self, proto, scope):
        raise NotImplementedError
