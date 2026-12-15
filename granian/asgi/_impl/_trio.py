import math
import time
from functools import partial

from ..._interop import App as _App
from ...log import logger
from . import _build_access_logger, _LifespanProtocol


try:
    from trio import (
        Event as _TrioEvent,
        from_thread as _trio_from_thread,
        lowlevel as _trio,
        open_memory_channel as _trio_channel,
    )
except ImportError:
    _TrioEvent = None
    _trio_from_thread = None
    _trio = None
    _trio_channel = None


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


class TrioLifespanProtocol(_LifespanProtocol):
    def __init__(self, callable):
        super().__init__(callable)
        self.event_queue_tx, event_queue_rx = _trio_channel(math.inf)
        self.receive = event_queue_rx.receive
        self.event_startup = _TrioEvent()
        self.event_shutdown = _TrioEvent()

    async def _startup(self):
        _trio.spawn_system_task(self.handle)

        self.event_queue_tx.send_nowait({'type': 'lifespan.startup'})
        await self.event_startup.wait()

        if self.failure_startup or (self.errored and not self.unsupported):
            self.interrupt = True

    async def _shutdown(self):
        self.state.clear()

        if self.errored:
            return

        self.event_queue_tx.send_nowait({'type': 'lifespan.shutdown'})
        await self.event_shutdown.wait()

        if self.failure_shutdown or (self.errored and not self.unsupported):
            self.interrupt = True

    def startup(self):
        _trio_from_thread.run(self._startup)

    def shutdown(self):
        _trio_from_thread.run(self._shutdown)


class TrioASGIApp(_App):
    __slots__ = ['_inner', '_state', '_log', '_root_path', '_run_sync_soon']

    def __init__(self, app, state, scope_opts=None, access_log_fmt=None):
        self._inner = app
        self._log = _build_access_logger(access_log_fmt)
        self._state = state
        self._root_path = (scope_opts or {}).get('url_path_prefix') or ''

    async def _asgi(self, proto, scope):
        scope.update(root_path=self._root_path, state=self._state.copy())
        wproto = TrioASGIProtocol(proto)
        try:
            await self._inner(scope, wproto.receive, wproto.send)
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto._close()

    async def _http_wlog(self, proto, scope):
        scope.update(root_path=self._root_path, state=self._state.copy())
        rt, mt = time.time(), time.perf_counter()
        wproto = TrioASGIProtocol(proto)
        try:
            await self._inner(scope, wproto.receive, wproto.send)
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto._close()
            self._log(rt, time.perf_counter() - mt, scope, proto.sent_response_code)

    def _ws_wlog(self, proto, scope):
        self._log(time.time(), 0, scope, 101)
        return self._asgi(proto, scope)

    def build(self, access_log=False):
        self._run_sync_soon = _trio.current_trio_token().run_sync_soon
        return super().build(access_log)

    def on_request(self, proto, scope):
        self._run_sync_soon(_trio.spawn_system_task, self._asgi, proto, scope)

    def on_websocket(self, proto, scope):
        self._run_sync_soon(_trio.spawn_system_task, self._asgi, proto, scope)

    def on_request_wlog(self, proto, scope):
        self._run_sync_soon(_trio.spawn_system_task, self._http_wlog, proto, scope)

    def on_websocket_wlog(self, proto, scope):
        self._run_sync_soon(_trio.spawn_system_task, self._ws_wlog, proto, scope)


class TrioASGIProtocol:
    __slots__ = ['_inner']

    def __init__(self, inner):
        self._inner = inner

    async def send(self, message):
        wake, wait = _waiter()
        if (cancel := self._inner._send_cb(message, wake)) is None:
            return
        await wait(cancel)

    async def receive(self):
        wake, wait = _waiter()
        ret = []

        def _cb(message):
            ret.append(message)
            wake()

        if (cancel := self._inner._receive_cb(_cb)) is not None:
            await wait(cancel)
        return ret[0]
