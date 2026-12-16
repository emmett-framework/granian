import os
import sys
from typing import Any

from ...log import log_request_builder


class Response:
    __slots__ = ['status', 'headers']

    def __init__(self):
        self.status = 200
        self.headers = []

    def __call__(self, status: str, headers: list[tuple[str, str]], exc_info: Any = None):
        self.status = int(status.split(' ', 1)[0])
        self.headers = headers


def _build_access_logger(fmt):
    logger = log_request_builder(fmt)

    def _log_dict(scope):
        return {
            'addr_remote': scope['REMOTE_ADDR'],
            'protocol': scope['SERVER_PROTOCOL'],
            'path': scope['PATH_INFO'],
            'qs': scope['QUERY_STRING'],
            'method': scope['REQUEST_METHOD'],
            'scheme': scope['wsgi.url_scheme'],
        }

    def _access_log(rt, dt, scope, resp_code):
        logger(rt, dt, _log_dict(scope), resp_code)

    def _access_log_with_headers(rt, dt, scope, resp_code):
        data = _log_dict(scope)
        data['headers'] = lambda key: scope.get('HTTP_' + key.upper().replace('-', '_'))
        logger(rt, dt, data, resp_code)

    return _access_log_with_headers if logger.parse_headers else _access_log


def _build_basic_environ(scope_opts):
    basic_env: dict[str, Any] = dict(os.environ)
    basic_env.update(
        {
            'GATEWAY_INTERFACE': 'CGI/1.1',
            'SCRIPT_NAME': scope_opts.get('url_path_prefix') or '',
            'SERVER_SOFTWARE': 'Granian',
            'wsgi.errors': sys.stderr,
            #: this is not in PEP333, but you know, werkzeug..
            'wsgi.input_terminated': True,
            'wsgi.multiprocess': False,
            'wsgi.multithread': True,
            'wsgi.run_once': False,
            'wsgi.version': (1, 0),
        }
    )
    return basic_env
