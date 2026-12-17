import asyncio
import sys
import threading
from collections.abc import Callable
from functools import wraps
from typing import Any

from .._granian import ASGIWorker, RSGIWorker, WorkerSignal, WSGIWorker
from .._loops import close_active_loop, loops
from .._types import SSLCtx
from ..asgi import impl as _asgi_impl
from ..errors import ConfigurationError, FatalError
from ..rsgi import impl as _rsgi_impl
from ..rsgi._impl import _callbacks_from_target as _rsgi_cbs_from_target
from ..wsgi import impl as _wsgi_impl
from ._runtimes import _tonio_runtime_hook_post, _tonio_runtime_hook_pre, _trio_run
from .common import (
    WORKERS_METHODS,
    AbstractServer,
    AbstractWorker,
    HTTP1Settings,
    HTTP2Settings,
    HTTPModes,
    Interfaces,
    PyRuntimes,
    RuntimeModes,
    logger,
)


class WorkerThread(AbstractWorker):
    _idl = 'TID'

    def __init__(self, parent, idx, target, args, sig):
        self._sig = sig
        super().__init__(parent, idx, target, args)

    @staticmethod
    def wrap_target(target):
        @wraps(target)
        def wrapped(worker_id, sig, callback, sock, loop_impl, *args, **kwargs):
            loop = loops.get(loop_impl) if loop_impl else None
            try:
                return target(worker_id, sig, callback, sock, loop, *args, **kwargs)
            finally:
                if loop:
                    close_active_loop(loop)

        return wrapped

    def _spawn(self, target, args):
        self.inner = threading.Thread(name='granian-worker', target=target, args=args)
        self._alive = True

    def _id(self):
        return self.inner.native_id

    def _watcher(self):
        self.inner.join()
        self._alive = False
        if not self.interrupt_by_parent:
            logger.error(f'Unexpected exit from worker-{self.idx + 1}')
            self.parent.interrupt_children.append(self.idx)
            self.parent.main_loop_interrupt.set()

    def terminate(self):
        self._alive = False
        self.interrupt_by_parent = True
        self._sig.set()

    def is_alive(self):
        if not self._alive:
            return False
        return self.inner.is_alive()


class MTServer(AbstractServer[WorkerThread]):
    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_asgi_asyncio_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        app_builder = _asgi_impl.AsyncIOASGIApp(callback, loop, {}, scope_opts, log_access_fmt)
        evp = asyncio.Event()

        async def _main():
            await evp.wait()

        def shutdown_glue():
            def _inner():
                evp.set()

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
            metrics,
        )
        serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
        serve(app_builder.build(bool(log_access_fmt)), loop, shutdown_event)
        loop.run_until_complete(_main())

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_asgi_asyncio_lifespan_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        lifespan_handler = _asgi_impl.AsyncIOLifespanProtocol(callback)
        app_builder = _asgi_impl.AsyncIOASGIApp(callback, loop, lifespan_handler.state, scope_opts, log_access_fmt)
        evp = asyncio.Event()

        async def _main():
            await evp.wait()

        def shutdown_glue():
            def _inner():
                evp.set()

            loop.call_soon_threadsafe(_inner)

        shutdown_event.add_cb(shutdown_glue)

        loop.run_until_complete(lifespan_handler.startup())
        if lifespan_handler.interrupt:
            logger.error('ASGI lifespan startup failed', exc_info=lifespan_handler.exc)
            sys.exit(1)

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
            metrics,
        )
        serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
        serve(app_builder.build(bool(log_access_fmt)), loop, shutdown_event)
        loop.run_until_complete(_main())
        loop.run_until_complete(lifespan_handler.shutdown())

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_asgi_tonio_colored_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        app_builder = _asgi_impl.TonioColoredASGIApp(callback, {}, scope_opts, log_access_fmt)
        evp = threading.Event()

        def _main():
            evp.wait()

        def shutdown_glue():
            evp.set()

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
            metrics,
        )
        serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
        serve(app_builder.build(bool(log_access_fmt)), None, shutdown_event)
        _main()

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_asgi_tonio_colored_lifespan_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        lifespan_handler = _asgi_impl.TonioColoredLifespanProtocol(callback)
        app_builder = _asgi_impl.TonioColoredASGIApp(callback, lifespan_handler.state, scope_opts, log_access_fmt)
        evp = threading.Event()

        def _main():
            evp.wait()

        def shutdown_glue():
            evp.set()

        shutdown_event.add_cb(shutdown_glue)

        lifespan_handler.startup()
        if lifespan_handler.interrupt:
            logger.error('ASGI lifespan startup failed', exc_info=lifespan_handler.exc)
            sys.exit(1)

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
            metrics,
        )
        serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
        serve(app_builder.build(bool(log_access_fmt)), None, shutdown_event)
        _main()
        lifespan_handler.shutdown()

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_asgi_trio_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        app_builder = _asgi_impl.TrioASGIApp(callback, {}, scope_opts, log_access_fmt)

        def _noop():
            pass

        def _serve():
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
                metrics,
            )
            serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
            serve(app_builder.build(bool(log_access_fmt)), None, shutdown_event)

        _trio_run(shutdown_event, _noop, _serve, _noop)

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_asgi_trio_lifespan_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        lifespan_handler = _asgi_impl.TrioLifespanProtocol(callback)
        app_builder = _asgi_impl.TrioASGIApp(callback, lifespan_handler.state, scope_opts, log_access_fmt)

        def _init():
            lifespan_handler.startup()
            if lifespan_handler.interrupt:
                logger.error('ASGI lifespan startup failed', exc_info=lifespan_handler.exc)
                sys.exit(1)

        def _serve():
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
                metrics,
            )
            serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
            serve(app_builder.build(bool(log_access_fmt)), None, shutdown_event)

        _trio_run(shutdown_event, _init, _serve, lifespan_handler.shutdown)

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_rsgi_asyncio_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        callback, callback_init, callback_del = _rsgi_cbs_from_target(callback)
        app_builder = _rsgi_impl.AsyncIORSGIApp(callback, loop, log_access_fmt)
        evp = asyncio.Event()

        async def _main():
            await evp.wait()

        def shutdown_glue():
            def _inner():
                evp.set()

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
            metrics,
        )
        serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
        serve(app_builder.build(bool(log_access_fmt)), loop, shutdown_event)
        loop.run_until_complete(_main())
        callback_del()

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_rsgi_tonio_colored_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        callback, callback_init, callback_del = _rsgi_cbs_from_target(callback)
        app_builder = _rsgi_impl.TonioColoredRSGIApp(callback, log_access_fmt)
        evp = threading.Event()

        def _main():
            evp.wait()

        def shutdown_glue():
            evp.set()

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
            metrics,
        )
        serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
        serve(app_builder.build(bool(log_access_fmt)), None, shutdown_event)
        _main()
        callback_del()

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_rsgi_tonio_gen_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        callback, callback_init, callback_del = _rsgi_cbs_from_target(callback)
        app_builder = _rsgi_impl.TonioGenRSGIApp(callback, log_access_fmt)
        evp = threading.Event()

        def _main():
            evp.wait()

        def shutdown_glue():
            evp.set()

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
            metrics,
        )
        serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
        serve(app_builder.build(bool(log_access_fmt)), None, shutdown_event)
        _main()
        callback_del()

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_rsgi_sync_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        callback, callback_init, callback_del = _rsgi_cbs_from_target(callback)
        app_builder = _rsgi_impl.SyncRSGIApp(callback, log_access_fmt)
        evp = threading.Event()

        def _main():
            evp.wait()

        def shutdown_glue():
            evp.set()

        shutdown_event.add_cb(shutdown_glue)

        callback_init()

        worker = RSGIWorker(
            worker_id,
            sock,
            None,
            runtime_threads,
            runtime_blocking_threads,
            blocking_threads,
            blocking_threads_idle_timeout,
            True,
            backpressure,
            http_mode,
            http1_settings,
            http2_settings,
            websockets,
            static_path,
            *ssl_ctx,
            metrics,
        )
        serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
        serve(app_builder.build(bool(log_access_fmt)), None, shutdown_event)
        _main()
        callback_del()

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_rsgi_trio_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        callback, callback_init, callback_del = _rsgi_cbs_from_target(callback)
        app_builder = _rsgi_impl.TrioRSGIApp(callback, log_access_fmt)

        def _serve():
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
                metrics,
            )
            serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
            serve(app_builder.build(bool(log_access_fmt)), None, shutdown_event)

        _trio_run(shutdown_event, callback_init, _serve, callback_del)

    @staticmethod
    @WorkerThread.wrap_target
    def _spawn_wsgi_worker(
        worker_id: int,
        shutdown_event: Any,
        callback: Any,
        sock: Any,
        loop: Any,
        runtime_mode: RuntimeModes,
        runtime_threads: int,
        runtime_blocking_threads: int | None,
        blocking_threads: int,
        blocking_threads_idle_timeout: int,
        pyruntime_threads: int,
        backpressure: tuple[int, int, int],
        http_mode: HTTPModes,
        http1_settings: HTTP1Settings | None,
        http2_settings: HTTP2Settings | None,
        websockets: bool,
        static_path: tuple[str, str, str | None] | None,
        log_access_fmt: str | None,
        ssl_ctx: SSLCtx,
        scope_opts: dict[str, Any],
        metrics: Any,
    ):
        app_builder = _wsgi_impl.ThreadingWSGIApp(callback, scope_opts, log_access_fmt)
        evp = threading.Event()

        def _main():
            evp.wait()

        def shutdown_glue():
            evp.set()

        shutdown_event.add_cb(shutdown_glue)

        worker = WSGIWorker(
            worker_id,
            sock,
            None,
            runtime_threads,
            runtime_blocking_threads,
            blocking_threads,
            blocking_threads_idle_timeout,
            backpressure,
            http_mode,
            http1_settings,
            http2_settings,
            static_path,
            *ssl_ctx,
            metrics,
        )
        serve = getattr(worker, WORKERS_METHODS[runtime_mode][(sock[0] or sock[1]).is_uds()])
        serve(app_builder.build(bool(log_access_fmt)), loop, shutdown_event)
        _main()

    def _spawn_worker(self, idx, target, callback_loader) -> WorkerThread:
        sig = WorkerSignal()

        return WorkerThread(
            parent=self,
            idx=idx,
            target=target,
            args=(
                idx + 1,
                sig,
                callback_loader,
                (self._ssp, self._shd),
                self.loop if self.pyruntime == PyRuntimes.asyncio else None,
                self.runtime_mode,
                self.runtime_threads,
                self.runtime_blocking_threads,
                self.blocking_threads,
                self.blocking_threads_idle_timeout,
                self.pyruntime_threads,
                (self.backpressure, self.backpressure_timeout, self.backpressure_response),
                self.http,
                self.http1_settings,
                self.http2_settings,
                self.websockets,
                self.static_path,
                self.log_access_format if self.log_access else None,
                self.ssl_ctx,
                {'url_path_prefix': self.url_path_prefix},
                (self.metrics_scrape_interval if self.metrics_enabled else None, self._metrics),
            ),
            sig=sig,
        )

    def _handoff_metrics(self, idx):
        self._metrics.handoff(idx)

    def _check_gil(self):
        try:
            assert sys._is_gil_enabled() is False
        except Exception:
            logger.error('Cannot run a free-threaded Granian build with GIL enabled')
            raise FatalError('gil')

    def _serve(self, spawn_target, target_loader):
        target = target_loader()
        self._check_gil()
        self.startup(spawn_target, target)
        self._serve_loop(spawn_target, target)
        self.shutdown()

    def _serve_with_reloader(self, spawn_target, target_loader):
        raise NotImplementedError

    def serve(
        self,
        spawn_target: Callable[..., None] | None = None,
        target_loader: Callable[..., Callable[..., Any]] | None = None,
        wrap_loader: bool = True,
    ):
        if self.reload_on_changes:
            logger.error('The changes reloader is not supported on the free-threaded build')
            raise ConfigurationError('reload')

        if self.workers_rss:
            logger.error('The resource monitor is not supported on the free-threaded build')
            raise ConfigurationError('workers_max_rss')

        if self.workers_kill_timeout:
            logger.error('The workers kill timeout is not supported on the free-threaded build')
            raise ConfigurationError('workers_kill_timeout')

        super().serve(
            spawn_target,
            target_loader,
            wrap_loader,
            {
                Interfaces.ASGI: {
                    PyRuntimes.asyncio: (self._spawn_asgi_asyncio_lifespan_worker, None),
                    PyRuntimes.tonio_colored: (
                        self._spawn_asgi_tonio_colored_lifespan_worker,
                        (_tonio_runtime_hook_pre, _tonio_runtime_hook_post),
                    ),
                    PyRuntimes.trio: (self._spawn_asgi_trio_lifespan_worker, None),
                },
                Interfaces.ASGINL: {
                    PyRuntimes.asyncio: (self._spawn_asgi_asyncio_worker, None),
                    PyRuntimes.tonio_colored: (
                        self._spawn_asgi_tonio_colored_worker,
                        (_tonio_runtime_hook_pre, _tonio_runtime_hook_post),
                    ),
                    PyRuntimes.trio: (self._spawn_asgi_trio_worker, None),
                },
                Interfaces.RSGI: {
                    PyRuntimes.asyncio: (self._spawn_rsgi_asyncio_worker, None),
                    PyRuntimes.threading: (self._spawn_rsgi_sync_worker, None),
                    PyRuntimes.tonio_colored: (
                        self._spawn_rsgi_tonio_colored_worker,
                        (_tonio_runtime_hook_pre, _tonio_runtime_hook_post),
                    ),
                    PyRuntimes.tonio_gen: (
                        self._spawn_rsgi_tonio_gen_worker,
                        (_tonio_runtime_hook_pre, _tonio_runtime_hook_post),
                    ),
                    PyRuntimes.trio: (self._spawn_rsgi_trio_worker, None),
                },
                Interfaces.WSGI: {
                    PyRuntimes.threading: (self._spawn_wsgi_worker, None),
                },
            },
        )
