import io
import time
from functools import partial

from ..._interop import App as _App
from ...log import logger
from . import Response, _build_access_logger, _build_basic_environ


try:
    from gevent import getcurrent as _getcurrent, spawn as _spawn
except ImportError:
    _getcurrent = None
    _spawn = None


class _Waiter:
    __slots__ = ['_hub', '_run_threadsafe', '_greenlet', '_parked', '_broken', 'value']

    def __init__(self, hub, run_threadsafe):
        self._hub = hub
        self._run_threadsafe = run_threadsafe
        self._greenlet = None
        self._parked = False
        self._broken = False
        self.value = None

    # NOTE: called in the request greenlet when the operation completes at once,
    #       from a Rust thread otherwise
    def cb(self, value):
        if _getcurrent() is self._greenlet:
            self.value = value
        else:
            self._run_threadsafe(self._resume, value)

    def _resume(self, value):
        if self._parked:
            self.value = value
            self._greenlet.switch()

    def wait(self, cancel):
        # NOTE: the callback of an interrupted wait might still be on its way,
        #       and the next wait would take it as its own
        if self._broken:
            cancel()
            raise RuntimeError('Request I/O was interrupted')
        self._parked = True
        try:
            self._hub.switch()
        except BaseException:
            self._broken = True
            cancel()
            raise
        finally:
            self._parked = False


class GeventWSGIInput:
    __slots__ = ['_inner', '_waiter']

    def __init__(self, inner, waiter):
        self._inner = inner
        self._waiter = waiter

    def __iter__(self):
        return self

    def __next__(self):
        if not (line := self.readline()):
            raise StopIteration
        return line

    def read(self, size=None):
        waiter = self._waiter
        if (cancel := self._inner._read_cb(size, waiter.cb)) is not None:
            waiter.wait(cancel)
        return waiter.value

    def readline(self, _size=None):
        waiter = self._waiter
        if (cancel := self._inner._readline_cb(waiter.cb)) is not None:
            waiter.wait(cancel)
        return waiter.value

    def readlines(self, _hint=None):
        return io.BytesIO(self.read()).readlines()


class GeventWSGIApp(_App):
    __slots__ = ['_inner', '_log', '_environ', '_prefix_len', '_hub', '_run_threadsafe']

    def __init__(self, app, hub, scope_opts=None, access_log_fmt=None):
        self._inner = app
        self._log = _build_access_logger(access_log_fmt)
        self._environ = _build_basic_environ(scope_opts or {})
        self._prefix_len = len(self._environ['SCRIPT_NAME'])
        self._hub = hub
        self._run_threadsafe = hub.loop.run_callback_threadsafe

    @staticmethod
    def _stream_response(proto, resp, rv, waiter):
        writer = proto._response_stream(resp.status, resp.headers)
        send, wait = writer.send, waiter.wait
        cb_ok, cb_err = partial(waiter.cb, True), partial(waiter.cb, False)
        try:
            for chunk in rv:
                if (cancel := send(chunk, cb_ok, cb_err)) is not None:
                    wait(cancel)
                if not waiter.value:
                    break
        except BaseException:
            writer.abort()
            raise
        else:
            writer.close()
        finally:
            if (close := getattr(rv, 'close', None)) is not None:
                close()

    def _handle(self, proto, scope, waiter):
        waiter._greenlet = _getcurrent()
        resp = Response()
        environ = self._environ | scope
        environ['wsgi.input'] = GeventWSGIInput(scope['wsgi.input'], waiter)
        if self._environ['SCRIPT_NAME']:
            environ['PATH_INFO'] = scope['PATH_INFO'][self._prefix_len :] or '/'

        try:
            rv = self._inner(environ, resp)
            if isinstance(rv, list):
                proto.response_bytes(resp.status, resp.headers, b''.join(rv))
            else:
                self._stream_response(proto, resp, rv, waiter)
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto._close()

    def _handle_wlog(self, proto, scope, waiter):
        rt, mt = time.time(), time.perf_counter()
        waiter._greenlet = _getcurrent()
        resp = Response()
        environ = self._environ | scope
        environ['wsgi.input'] = GeventWSGIInput(scope['wsgi.input'], waiter)
        if self._environ['SCRIPT_NAME']:
            environ['PATH_INFO'] = scope['PATH_INFO'][self._prefix_len :] or '/'

        status = 500
        try:
            rv = self._inner(environ, resp)
            if isinstance(rv, list):
                proto.response_bytes(resp.status, resp.headers, b''.join(rv))
            else:
                self._stream_response(proto, resp, rv, waiter)
            status = resp.status
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto._close()
            self._log(rt, time.perf_counter() - mt, scope, status)

    def on_request(self, proto, scope):
        self._run_threadsafe(_spawn, self._handle, proto, scope, _Waiter(self._hub, self._run_threadsafe))

    def on_request_wlog(self, proto, scope):
        self._run_threadsafe(_spawn, self._handle_wlog, proto, scope, _Waiter(self._hub, self._run_threadsafe))

    def on_websocket(self, proto, scope):
        raise NotImplementedError

    def on_websocket_wlog(self, proto, scope):
        raise NotImplementedError
