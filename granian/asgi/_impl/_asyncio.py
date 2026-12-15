import asyncio
import contextvars
import time

from ..._interop import App as _App
from ...log import logger
from . import _build_access_logger, _LifespanProtocol


class AsyncIOLifespanProtocol(_LifespanProtocol):
    def __init__(self, callable):
        super().__init__(callable)
        self.event_queue = asyncio.Queue()
        self.event_startup = asyncio.Event()
        self.event_shutdown = asyncio.Event()

    async def startup(self):
        loop = asyncio.get_event_loop()
        _handler_task = loop.create_task(self.handle())

        await self.event_queue.put({'type': 'lifespan.startup'})
        await self.event_startup.wait()

        if self.failure_startup or (self.errored and not self.unsupported):
            self.interrupt = True

    async def shutdown(self):
        self.state.clear()

        if self.errored:
            return

        await self.event_queue.put({'type': 'lifespan.shutdown'})
        await self.event_shutdown.wait()

        if self.failure_shutdown or (self.errored and not self.unsupported):
            self.interrupt = True

    async def receive(self):
        return await self.event_queue.get()


class AsyncIOASGIApp(_App):
    __slots__ = ['_inner', '_loop', '_ctx', '_tasks', '_state', '_log', '_root_path']

    def __init__(self, app, loop, state, scope_opts=None, access_log_fmt=None):
        self._inner = app
        self._loop = loop
        self._tasks = set()
        self._log = _build_access_logger(access_log_fmt)
        self._state = state
        self._root_path = (scope_opts or {}).get('url_path_prefix') or ''

    async def _asgi(self, proto, scope):
        scope.update(root_path=self._root_path, state=self._state.copy())
        try:
            await self._inner(scope, proto.receive, proto.send)
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto._close()

    async def _http_wlog(self, proto, scope):
        scope.update(root_path=self._root_path, state=self._state.copy())
        rt, mt = time.time(), time.perf_counter()
        try:
            await self._inner(scope, proto.receive, proto.send)
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto._close()
            self._log(rt, time.perf_counter() - mt, scope, proto.sent_response_code)

    def _ws_wlog(self, proto, scope):
        self._log(time.time(), 0, scope, 101)
        return self._asgi(proto, scope)

    def _create_task(self, method, proto, scope):
        task = self._loop.create_task(method(proto, scope))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def build(self, access_log=False):
        self._ctx = contextvars.copy_context()
        return super().build(access_log)

    def on_request(self, proto, scope):
        self._loop.call_soon_threadsafe(self._create_task, self._asgi, proto, scope, context=self._ctx)

    def on_websocket(self, proto, scope):
        self._loop.call_soon_threadsafe(self._create_task, self._asgi, proto, scope, context=self._ctx)

    def on_request_wlog(self, proto, scope):
        self._loop.call_soon_threadsafe(self._create_task, self._http_wlog, proto, scope, context=self._ctx)

    def on_websocket_wlog(self, proto, scope):
        self._loop.call_soon_threadsafe(self._create_task, self._ws_wlog, proto, scope, context=self._ctx)
