import time

from ..._interop import App as _App
from ...log import logger
from . import _build_access_logger, _LifespanProtocol


try:
    import tonio.colored as tonio
    from tonio.colored.sync import channel as _tonio_channel

    _TonioCancelled = tonio.exceptions.CancelledError
except Exception:
    tonio = None
    _tonio_channel = None
    _TonioCancelled = None


class TonioColoredLifespanProtocol(_LifespanProtocol):
    def __init__(self, callable):
        super().__init__(callable)
        self.event_queue_tx, event_queue_rx = _tonio_channel.unbounded()
        self.receive = event_queue_rx.receive
        self.event_startup = tonio.Event()
        self.event_shutdown = tonio.Event()

    async def _startup(self):
        tonio.spawn.without_tracking(self.handle())

        self.event_queue_tx.send({'type': 'lifespan.startup'})
        await self.event_startup.wait()

        if self.failure_startup or (self.errored and not self.unsupported):
            self.interrupt = True

    async def _shutdown(self):
        self.state.clear()

        if self.errored:
            return

        self.event_queue_tx.send({'type': 'lifespan.shutdown'})
        await self.event_shutdown.wait()

        if self.failure_shutdown or (self.errored and not self.unsupported):
            self.interrupt = True

    def startup(self):
        tonio.block_on(self._startup())

    def shutdown(self):
        tonio.block_on(self._shutdown())


class TonioColoredASGIApp(_App):
    __slots__ = ['_inner', '_state', '_log', '_root_path']

    def __init__(self, app, state, scope_opts=None, access_log_fmt=None):
        self._inner = app
        self._log = _build_access_logger(access_log_fmt)
        self._state = state
        self._root_path = (scope_opts or {}).get('url_path_prefix') or ''

    async def _asgi(self, proto, scope):
        scope.update(root_path=self._root_path, state=self._state.copy())
        wproto = TonioColoredASGIProtocol(proto)
        try:
            await self._inner(scope, wproto.receive, wproto.send)
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto._close()

    async def _http_wlog(self, proto, scope):
        scope.update(root_path=self._root_path, state=self._state.copy())
        rt, mt = time.time(), time.perf_counter()
        wproto = TonioColoredASGIProtocol(proto)
        try:
            await self._inner(scope, wproto.receive, wproto.send)
        except Exception:
            logger.error('Application callable raised an exception', exc_info=True)
        finally:
            proto._close()
            tonio.spawn.without_tracking(
                tonio.spawn_blocking(self._log, rt, time.perf_counter() - mt, scope, proto.sent_response_code)
            )

    def _ws_wlog(self, proto, scope):
        tonio.spawn.without_tracking(tonio.spawn_blocking(self._log, time.time(), 0, scope, 101))
        return self._asgi(proto, scope)

    def on_request(self, proto, scope):
        tonio.spawn.without_tracking(self._asgi(proto, scope))

    def on_websocket(self, proto, scope):
        tonio.spawn.without_tracking(self._asgi(proto, scope))

    def on_request_wlog(self, proto, scope):
        tonio.spawn.without_tracking(self._http_wlog(proto, scope))

    def on_websocket_wlog(self, proto, scope):
        tonio.spawn.without_tracking(self._ws_wlog(proto, scope))


class TonioColoredASGIProtocol:
    __slots__ = ['_inner']

    def __init__(self, inner):
        self._inner = inner

    async def send(self, message):
        event = tonio.Event()
        if (cancel := self._inner._send_cb(message, event.set)) is None:
            return
        try:
            await event.wait()
        except _TonioCancelled:
            cancel()
            raise

    async def receive(self):
        event = tonio.Event()
        ret = tonio.Result()

        def _cb(message):
            ret.store(message)
            event.set()

        if (cancel := self._inner._receive_cb(_cb)) is not None:
            try:
                await event.wait()
            except _TonioCancelled:
                cancel()
                raise
        return ret.fetch()
