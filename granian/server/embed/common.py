import multiprocessing
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ..._granian import WorkerSignal
from ..._imports import dotenv
from ..._internal import load_env
from ...errors import ConfigurationError
from ..common import (
    WT,
    AbstractServer,
    HTTP1Settings,
    HTTP2Settings,
    HTTPModes,
    Interfaces,
    LogLevels,
    SSLCipherSuites,
    SSLProtocols,
    logger,
)


class AbstractEmbedServer(AbstractServer[WT]):
    def __init__(
        self,
        target: Any,
        address: str = '127.0.0.1',
        port: int = 8000,
        uds: Path | None = None,
        interface: Interfaces = Interfaces.RSGI,
        runtime_threads: int = 1,
        runtime_blocking_threads: int | None = None,
        http: HTTPModes = HTTPModes.auto,
        websockets: bool = True,
        backlog: int = 128,
        backpressure: int | None = None,
        backpressure_timeout: int = 1000,
        backpressure_response: int = 503,
        http1_settings: HTTP1Settings | None = None,
        http2_settings: HTTP2Settings | None = None,
        log_enabled: bool = True,
        log_level: LogLevels = LogLevels.info,
        log_dictconfig: dict[str, Any] | None = None,
        log_access: bool = False,
        log_access_format: str | None = None,
        ssl_cert: Path | None = None,
        ssl_key: Path | None = None,
        ssl_key_password: str | None = None,
        ssl_protocol_min: SSLProtocols = SSLProtocols.tls13,
        ssl_ciphers: Sequence[SSLCipherSuites | str] | None = None,
        ssl_ca: Path | None = None,
        ssl_crl: list[Path] | None = None,
        ssl_client_verify: bool = False,
        url_path_prefix: str | None = None,
        respawn_failed_workers: bool = False,
        factory: bool = False,
        static_path_route: Sequence[str] | None = None,
        static_path_mount: Sequence[Path] | None = None,
        static_path_dir_to_file: str | None = None,
        static_path_expires: int = 86400,
    ):
        super().__init__(
            target=target,
            address=address,
            port=port,
            uds=uds,
            interface=interface,
            runtime_threads=runtime_threads,
            runtime_blocking_threads=runtime_blocking_threads,
            http=http,
            websockets=websockets,
            backlog=backlog,
            backpressure=backpressure,
            backpressure_timeout=backpressure_timeout,
            backpressure_response=backpressure_response,
            http1_settings=http1_settings,
            http2_settings=http2_settings,
            log_enabled=log_enabled,
            log_level=log_level,
            log_dictconfig=log_dictconfig,
            log_access=log_access,
            log_access_format=log_access_format,
            ssl_cert=ssl_cert,
            ssl_key=ssl_key,
            ssl_key_password=ssl_key_password,
            ssl_protocol_min=ssl_protocol_min,
            ssl_ciphers=ssl_ciphers,
            ssl_ca=ssl_ca,
            ssl_crl=ssl_crl,
            ssl_client_verify=ssl_client_verify,
            url_path_prefix=url_path_prefix,
            respawn_failed_workers=respawn_failed_workers,
            factory=factory,
            static_path_route=static_path_route,
            static_path_mount=static_path_mount,
            static_path_dir_to_file=static_path_dir_to_file,
            static_path_expires=static_path_expires,
        )
        self.main_loop_interrupt = self._interrupt_cls()

    def _spawn_worker(self, idx, target, callback_loader) -> WT:
        sig = WorkerSignal()

        return self._worker_cls(
            parent=self,
            idx=idx,
            target=target,
            args=(
                idx + 1,
                sig,
                callback_loader,
                (self._ssp, self._shd),
                self.runtime_threads,
                self.runtime_blocking_threads,
                (self.backpressure, self.backpressure_timeout, self.backpressure_response),
                self.http,
                self.http1_settings,
                self.http2_settings,
                self.websockets,
                self.static_path,
                self.log_access_format if self.log_access else None,
                self.ssl_ctx,
                {'url_path_prefix': self.url_path_prefix},
            ),
            sig=sig,
        )

    def startup(self, spawn_target, target_loader):
        logger.info('Starting granian (embedded)')
        self._init_shared_socket()
        proto = 'https' if self.ssl_ctx[0] else 'http'
        logger.info(f'Listening at: {proto}://{self._bind_addr_fmt}')

        load_env(self.env_files)
        self._call_hooks(self.hooks_startup)
        self._spawn_workers(spawn_target, target_loader)

    def _load_target(self):
        if self.factory:
            return self.target()
        return self.target

    def _configure(self, spawn_target, default_spawners):
        logger.warning('Embedded server is experimental!')

        if not spawn_target:
            try:
                spawn_target = default_spawners[self.interface]
            except KeyError:
                logger.error(f'No implementation available for {self.interface} interface')
                raise ConfigurationError('interface')

        if self.bind_uds and sys.platform == 'win32':
            logger.error('Unix Domain sockets are not available on Windows')
            raise ConfigurationError('uds')

        if self.websockets:
            if self.http == HTTPModes.http2:
                logger.info('Websockets are not supported on HTTP/2 only, ignoring')

        if self.env_files and dotenv is None:
            logger.error('Environment file(s) usage requires the granian[dotenv] extra')
            raise ConfigurationError('env_files')

        if self.backpressure_timeout < 100 or self.backpressure_timeout > 10_000:
            logger.error('Backpressure timeout must be between 100 and 10000 milliseconds')
            raise ConfigurationError('backpressure_timeout')

        if self.backpressure_response not in {429, 503, 524}:
            logger.error('Backpressure response must be one of 429, 503, 524')
            raise ConfigurationError('backpressure_response')

        cpus = multiprocessing.cpu_count()
        if self.runtime_threads > cpus:
            logger.warning(
                'Configured number of Rust threads appears to be too high given the amount of CPU cores available. '
                'Mind that Rust threads are not involved in Python code execution, and they almost never be the '
                'limiting factor in scaling. Consider configuring the amount of blocking threads instead'
            )

        return spawn_target

    def _take_failed_workers(self):
        if not self.respawn_failed_workers:
            return None

        cycle = time.monotonic()
        if any(cycle - self.respawned_wrks.get(idx, 0) <= 5.5 for idx in self.interrupt_children):
            logger.error('Worker crash loop detected, exiting')
            return None

        workers = list(self.interrupt_children)
        self.interrupt_children.clear()
        self.respawned_wrks.clear()
        self.main_loop_interrupt.clear()
        return workers

    def stop(self):
        self.signal_handler_interrupt()

    def reload(self):
        self.signal_handler_reload()
