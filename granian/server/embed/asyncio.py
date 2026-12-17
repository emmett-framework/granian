import asyncio
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from ..._granian import ASGIWorker, RSGIWorker
from ..._types import SSLCtx
from ...asgi import impl as _asgi_impl
from ...errors import FatalError
from ...rsgi import impl as _rsgi_impl
from ...rsgi._impl import _callbacks_from_target as _rsgi_cbs_from_target
from ..common import AbstractWorker, HTTP1Settings, HTTP2Settings, HTTPModes, Interfaces, logger
from .common import AbstractEmbedServer


class AsyncWorker(AbstractWorker):
    def __init__(self, parent, idx, target, args, sig):
        self._sig = sig
        self._loop = asyncio.get_event_loop()
        self._task = None
        self._wtask = None
        super().__init__(parent, idx, target, args)

    @staticmethod
    def wrap_target(target):
        @wraps(target)
        def wrapped(worker_id, sig, callback, sock, *args, **kwargs):
            loop = asyncio.get_event_loop()
            return target(worker_id, sig, callback, sock, loop, *args, **kwargs)

        return wrapped

    def _spawn(self, target, args):
        self._task = self._loop.create_task(target(*args))

    def _id(self):
        return id(self._task)

    async def _watcher(self):
        try:
            await self._task
        except Exception:
            logger.error(f'Exception in worker-{self.idx + 1}', exc_info=True)
        except BaseException:
            pass
        if not self.interrupt_by_parent:
            logger.error(f'Unexpected exit from worker-{self.idx + 1}')
            self.parent.interrupt_children.append(self.idx)
            self.parent.main_loop_interrupt.set()

    def _watch(self):
        self._wtask = self._loop.create_task(self._watcher())

    def start(self):
        logger.info(f'Spawning worker-{self.idx + 1} with {self._idl}: {self._id()}')
        self._watch()

    def terminate(self):
        self.interrupt_by_parent = True
        self._sig.set()

    def join(self):
        return self._wtask


class Server(AbstractEmbedServer[AsyncWorker]):
    _worker_cls = AsyncWorker
    _interrupt_cls = asyncio.Event

    @staticmethod
    @AsyncWorker.wrap_target
    async def _spawn_asgi_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
    ):
        app_builder = _asgi_impl.AsyncIOASGIApp(callback, loop, {}, scope_opts, log_access_fmt)
        fut = loop.create_future()

        def shutdown_glue():
            def _inner():
                fut.set_result(None)

            loop.call_soon_threadsafe(_inner)

        shutdown_event.add_cb(shutdown_glue)

        worker = ASGIWorker(
            worker_id,
            sock,
            None,
            runtime_threads,
            runtime_blocking_threads,
            1,
            0,
            backpressure,
            http_mode,
            http1_settings,
            http2_settings,
            websockets,
            static_path,
            *ssl_ctx,
            (None, None),
        )
        serve = worker.serve_async_uds if (sock[0] or sock[1]).is_uds() else worker.serve_async
        serve(app_builder.build(bool(log_access_fmt)), loop, shutdown_event)
        await fut

    @staticmethod
    @AsyncWorker.wrap_target
    async def _spawn_asgi_lifespan_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
    ):
        lifespan_handler = _asgi_impl.AsyncIOLifespanProtocol(callback)
        app_builder = _asgi_impl.AsyncIOASGIApp(callback, loop, lifespan_handler.state, scope_opts, log_access_fmt)

        await lifespan_handler.startup()
        if lifespan_handler.interrupt:
            logger.error('ASGI lifespan startup failed', exc_info=lifespan_handler.exc)
            raise FatalError('ASGI lifespan startup')

        fut = loop.create_future()

        def shutdown_glue():
            def _inner():
                fut.set_result(None)

            loop.call_soon_threadsafe(_inner)

        shutdown_event.add_cb(shutdown_glue)

        worker = ASGIWorker(
            worker_id,
            sock,
            None,
            runtime_threads,
            runtime_blocking_threads,
            1,
            0,
            backpressure,
            http_mode,
            http1_settings,
            http2_settings,
            websockets,
            static_path,
            *ssl_ctx,
            (None, None),
        )
        serve = worker.serve_async_uds if (sock[0] or sock[1]).is_uds() else worker.serve_async
        serve(app_builder.build(bool(log_access_fmt)), loop, shutdown_event)
        await fut
        await lifespan_handler.shutdown()

    @staticmethod
    @AsyncWorker.wrap_target
    async def _spawn_rsgi_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
    ):
        callback, callback_init, callback_del = _rsgi_cbs_from_target(callback)
        rsgi_app = _rsgi_impl.AsyncIORSGIApp(callback, loop, log_access_fmt)
        fut = loop.create_future()

        def shutdown_glue():
            def _inner():
                fut.set_result(None)

            loop.call_soon_threadsafe(_inner)

        shutdown_event.add_cb(shutdown_glue)

        callback_init()

        worker = RSGIWorker(
            worker_id,
            sock,
            None,
            runtime_threads,
            runtime_blocking_threads,
            1,
            0,
            False,
            backpressure,
            http_mode,
            http1_settings,
            http2_settings,
            websockets,
            static_path,
            *ssl_ctx,
            (None, None),
        )
        serve = worker.serve_async_uds if (sock[0] or sock[1]).is_uds() else worker.serve_async
        serve(rsgi_app.build(bool(log_access_fmt)), loop, shutdown_event)
        await fut
        callback_del()

    async def _respawn_workers(self, workers, spawn_target, target_loader, delay: float = 0):
        for idx in workers:
            self.respawned_wrks[idx] = time.monotonic()
            logger.info(f'Respawning worker-{idx + 1}')
            old_wrk = self.wrks.pop(idx)
            wrk = self._spawn_worker(idx=idx, target=spawn_target, callback_loader=target_loader)
            wrk.start()
            self.wrks.insert(idx, wrk)
            await asyncio.sleep(delay)
            logger.info(f'Stopping old worker-{idx + 1}')
            old_wrk.terminate()
            await old_wrk.join()

    async def _stop_workers(self):
        for wrk in self.wrks:
            wrk.terminate()

        for wrk in self.wrks:
            await wrk.join()

        self.wrks.clear()

    async def _serve_loop(self, spawn_target, target_loader):
        while True:
            await self.main_loop_interrupt.wait()
            if self.interrupt_signal:
                break

            if self.interrupt_children:
                workers = self._take_failed_workers()
                if not workers:
                    break
                await self._respawn_workers(workers, spawn_target, target_loader)

            if self.reload_signal:
                await self._reload(spawn_target, target_loader)

    async def shutdown(self, exit_code=0):
        logger.info('Shutting down granian')
        await self._stop_workers()
        self._call_hooks(self.hooks_shutdown)
        if self.bind_uds and self.bind_uds.exists():
            self.bind_uds.unlink()

    async def _serve(self, spawn_target, target_loader):
        target = target_loader()
        self.startup(spawn_target, target)
        await self._serve_loop(spawn_target, target)
        await self.shutdown()
        if self.interrupt_children:
            raise FatalError('worker crash')

    async def serve(self, spawn_target: Callable[..., None] | None = None):
        spawn_target = self._configure(
            spawn_target,
            {
                Interfaces.ASGI: self._spawn_asgi_lifespan_worker,
                Interfaces.ASGINL: self._spawn_asgi_worker,
                Interfaces.RSGI: self._spawn_rsgi_worker,
            },
        )
        await self._serve(spawn_target, self._load_target)
