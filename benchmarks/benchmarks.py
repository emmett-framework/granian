import datetime
import json
import multiprocessing
import os
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager


CPU = multiprocessing.cpu_count()
WRK_CONCURRENCIES = [64, 128, 256, 512]
WRK_THREADS = 4
WS_CONCURRENCIES = [(16, 8192), (32, 2048), (64, 512)]

APPS = {
    'asgi': (
        'granian --interface asgi --log-level warning --backlog 2048 '
        '{wsmode}--http {http} --loop {loop}{pyrt} '
        '--workers {procs} --runtime-threads {threads}{bthreads} '
        '--runtime-mode {thmode} {app}.{module}:app'
    ),
    'rsgi': (
        'granian --interface rsgi --log-level warning --backlog 2048 '
        '{wsmode}--http {http} --loop {loop}{pyrt} '
        '--workers {procs} --runtime-threads {threads}{bthreads} '
        '--runtime-mode {thmode} {app}.{module}:app'
    ),
    'wsgi': (
        'granian --interface wsgi --log-level warning --backlog 2048 '
        '{wsmode}--http {http}{pyrt} '
        '--workers {procs} --runtime-threads {threads}{bthreads} '
        '--runtime-mode {thmode} {app}.{module}:app'
    ),
    'uvicorn_h11': (
        'uvicorn --interface asgi3 --no-access-log --log-level warning '
        '--loop uvloop --http h11 --workers {procs} {app}.asgi:app'
    ),
    'uvicorn_httptools': (
        'uvicorn --interface asgi3 '
        '--no-access-log --log-level warning '
        '--loop uvloop --http httptools --workers {procs} {app}.asgi:app'
    ),
    'uvicorn_zttp': (
        'uvicorn --interface asgi3 --no-access-log --log-level warning '
        '--loop uvloop --http zttp{h2} --workers {procs} {app}.asgi:app'
    ),
    'hypercorn': (
        'hypercorn -b localhost:8000 -k uvloop --log-level warning --backlog 2048 '
        '--workers {procs} asgi:{app}.asgi:async_app'
    ),
    'gunicorn_asgi': (
        'gunicorn --workers {procs} --http-protocols h{http}{h2} -k asgi --asgi-loop uvloop {app}.asgi:app'
    ),
    'gunicorn_gthread': 'gunicorn --workers {procs} --http-protocols h{http} -k gthread app.wsgi:app',
    'gunicorn_gevent': 'gunicorn --workers {procs} --http-protocols h{http} -k gevent app.wsgi:app',
    'uwsgi': (
        'uwsgi --http :8000 --master --processes {procs} --enable-threads '
        '--disable-logging --die-on-term --single-interpreter --lazy-apps '
        '--wsgi-file app/wsgi.py --callable app'
    ),
}
MODULES = {'asgi': 'asgi', 'rsgi': 'rsgi_asyncio', 'wsgi': 'wsgi'}
H2_FLAGS = {
    'gunicorn_asgi': ' --http2-cleartext prior-knowledge',
    'uvicorn_zttp': ' --http2',
}


@contextmanager
def app(
    name,
    procs=None,
    threads=None,
    bthreads=None,
    thmode=None,
    pyrt=None,
    pyrt_threads=None,
    module=None,
    loop='uvloop',
    http='1',
    ws=False,
    app_path='app',
):
    procs = procs or 1
    threads = threads or 2
    bthreads_flag = 'blocking-threads' if name == 'wsgi' else 'runtime-blocking-threads'
    bthreads = f' --{bthreads_flag} {bthreads}' if bthreads else ''
    thmode = thmode or 'auto'
    pyrt = f' --py-runtime {pyrt}' if pyrt else ''
    if pyrt_threads:
        pyrt = f'{pyrt} --py-runtime-threads {pyrt_threads}'
    wsmode = '--no-ws ' if not ws else ''
    exc_prefix = os.environ.get('BENCHMARK_EXC_PREFIX')
    proc_cmd = APPS[name].format(
        app=app_path,
        procs=procs,
        threads=threads,
        bthreads=bthreads,
        thmode=thmode,
        pyrt=pyrt,
        module=module or MODULES.get(name),
        loop=loop,
        http=http,
        h2=H2_FLAGS.get(name, '') if http == '2' else '',
        wsmode=wsmode,
    )
    if exc_prefix:
        proc_cmd = f'{exc_prefix}/{proc_cmd}'
    proc = subprocess.Popen(proc_cmd, shell=True, preexec_fn=os.setsid)  # noqa: S602
    time.sleep(2)
    yield proc
    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)


def wrk(duration, concurrency, endpoint, post=None, h2=False):
    cmd_parts = [
        'oha',
        '--no-tui',
        f'-c {concurrency}',
        f'-z {duration}s',
        f'--worker-threads {WRK_THREADS}',
        '--output-format json',
    ]
    if h2:
        cmd_parts.append('--http2')
        cmd_parts.append('-p 4')
    tfile = None
    if post:
        tfile = tempfile.NamedTemporaryFile(delete=False)
        post_body = b'x' * post
        tfile.write(post_body)
        tfile.close()
        cmd_parts.append('-m POST')
        cmd_parts.append(f'-D "{tfile.name}"')
    cmd_parts.append(f'http://127.0.0.1:8000/{endpoint}')
    try:
        proc = subprocess.run(  # noqa: S602
            ' '.join(cmd_parts),
            shell=True,
            check=True,
            capture_output=True,
        )
        data = json.loads(proc.stdout.decode('utf8'))
        return {
            'requests': {'total': data['statusCodeDistribution']['200'], 'rps': round(data['summary']['requestsPerSec'] or 0)},
            'latency': {'avg': data['summary']['average'] * 1000, 'max': data['summary']['slowest'] * 1000, 'p99': data['latencyPercentiles']['p99'] * 1000},
        }
    except Exception as e:
        print(f'WARN: got exception {e} while loading oha data')
        return {
            'requests': {'total': 0, 'rps': 0},
            'latency': {'avg': None, 'max': None, 'p99': None},
        }
    finally:
        if tfile:
            os.unlink(tfile.name)


def wsb(concurrency, msgs):
    exc_prefix = os.environ.get('BENCHMARK_EXC_PREFIX')
    cmd_parts = [
        f'{exc_prefix}/python' if exc_prefix else 'python',
        os.path.join(os.path.dirname(__file__), 'ws/benchmark.py'),
    ]
    env = dict(os.environ)
    try:
        proc = subprocess.run(  # noqa: S602
            ' '.join(cmd_parts),
            shell=True,
            check=True,
            capture_output=True,
            env={'BENCHMARK_CONCURRENCY': str(concurrency), 'BENCHMARK_MSGNO': str(msgs), **env},
        )
        return json.loads(proc.stdout.decode('utf8'))
    except Exception as e:
        print(f'WARN: got exception {e} while loading wsbench data')
        return {
            'timings': {
                'recv': {'avg': 0, 'max': 0, 'min': 0},
                'send': {'avg': 0, 'max': 0, 'min': 0},
                'sum': {'avg': 0, 'max': 0, 'min': 0},
                'all': {'avg': 0, 'max': 0, 'min': 0},
            },
            'throughput': {
                'recv': 0,
                'send': 0,
                'all': 0,
                'sum': 0,
            },
        }


def benchmark(endpoint, post=False, h2=False, concurrencies=None):
    concurrencies = concurrencies or WRK_CONCURRENCIES
    results = {}
    # primer
    wrk(4, 8, endpoint, post=post, h2=h2)
    time.sleep(1)
    # warm up
    wrk(3, max(concurrencies), endpoint, post=post, h2=h2)
    time.sleep(2)
    # bench
    for concurrency in concurrencies:
        res = wrk(10, concurrency, endpoint, post=post, h2=h2)
        results[concurrency] = res
        time.sleep(3)
    time.sleep(1)
    return results


def benchmark_ws(concurrencies=None):
    concurrencies = concurrencies or WS_CONCURRENCIES
    results = {}
    # bench
    for concurrency, msgs in concurrencies:
        res = wsb(concurrency, msgs)
        results[concurrency] = res
        time.sleep(2)
    return results


def concurrency_proc():
    results = {}
    runs = [(1, 128), (2, 256), (4, 512)]
    for interface in ['asgi', 'rsgi', 'wsgi']:
        results[interface] = {}
        for nproc, conc in runs:
            with app(interface, procs=nproc, bthreads=1):
                results[interface][f'P{nproc}'] = {
                    'p': nproc,
                    'c': conc,
                    'res': benchmark('b1k', concurrencies=[conc])
                }
    return results


def concurrency_threads():
    results = {}
    runs = [1, 2, 4]
    for interface in ['asgi', 'rsgi', 'wsgi']:
        results[interface] = {}
        for nth in runs:
            for thmode in ['st', 'mt']:
                with app(interface, threads=nth, thmode=thmode, bthreads=1):
                    results[interface][f'T{nth} M{thmode}'] = {
                        't': nth,
                        'm': thmode,
                        'res': benchmark('b1k', concurrencies=[256])
                    }
    return results


def concurrency_tonio():
    results = {}
    runs = [(1, 2), (1, 4), (2, 2), (2, 4), (2, 6), (4, 4), (4, 6)]
    for interface, module in [('asgi', 'asgi_tonio'), ('rsgi', 'rsgi_tonio')]:
        results[interface] = {}
        for nth, npyth in runs:
            with app(
                interface,
                threads=nth,
                thmode='mt',
                bthreads=1,
                pyrt='tonio-colored',
                pyrt_threads=npyth,
                module=module,
            ):
                results[interface][f'T{nth} P{npyth}'] = {
                    't': nth,
                    'pt': npyth,
                    'res': benchmark('b1k', concurrencies=[256]),
                }
    return results


def rsgi_body_type():
    results = {}
    benches = {'bytes 10B': 'b10', 'str 10B': 's10', 'bytes 100KB': 'b100k', 'str 100KB': 's100k'}
    for title, route in benches.items():
        with app('rsgi'):
            results[title] = benchmark(route, concurrencies=[64])
    return results


def interfaces():
    results = {}
    benches = {
        'get 1KB': ('b1k', {'concurrencies': [128]}, {'bthreads': 1}),
        'echo 1KB': ('echo', {'concurrencies': [128], 'post': 1024}, {'bthreads': 1}),
        'get 32KB (stream)': ('stream', {'concurrencies': [128]}, {'bthreads': 1}),
    }
    for interface, iopts in [('rsgi', {}), ('asgi', {}), ('wsgi', {'concurrencies': [64]})]:
        for key, bench_data in benches.items():
            route, opts, run_opts = bench_data
            if iopts:
                opts.update(iopts)
            with app(interface, **run_opts):
                results[f'{interface.upper()} {key}'] = benchmark(route, **opts)
    return results


def http2():
    results = {}
    benches = {'get 1KB': ('b1k', {}), 'echo 1KB': ('echo', {'post': 1024})}
    for http2 in [False, True]:
        for key, bench_data in benches.items():
            route, opts = bench_data
            opts['concurrencies'] = [128]
            h = '2' if http2 else '1'
            with app('rsgi', http=h):
                results[f'HTTP/{h} {key}'] = benchmark(route, h2=http2, **opts)
    return results


def files():
    results = {}
    with app('rsgi', bthreads=1):
        results['RSGI'] = benchmark('fp', concurrencies=[128])
    with app('asgi', bthreads=1):
        results['ASGI'] = benchmark('fb', concurrencies=[128])
        results['ASGI pathsend'] = benchmark('fp', concurrencies=[128])
    return results


def loops():
    results = {'asgi': {}, 'rsgi': {}}
    for interface in ['asgi', 'rsgi']:
        for loop in ['asyncio', 'rloop', 'uvloop', 'zuvloop']:
            with app(interface, loop=loop):
                results[interface][f'{loop} get 10KB'] = benchmark('b10k', concurrencies=[128])
                results[interface][f'{loop} echo 10KB (iter)'] = benchmark('echoi', concurrencies=[128], post=10 * 1024)
                results[interface][f'{loop} io 10ms'] = benchmark('io10', concurrencies=[960])
    return results


def _runtimes(runs):
    results = {}
    for title, name, run_opts in runs:
        with app(name, **run_opts):
            results[f'{title} get 10KB'] = benchmark('b10k', concurrencies=[128])
            results[f'{title} echo 10KB (iter)'] = benchmark('echoi', concurrencies=[128], post=10 * 1024)
            results[f'{title} io 10ms'] = benchmark('io10', concurrencies=[960])
    return results


def runtimes_gil():
    wsgi_threading = _runtimes([('WSGI threading', 'wsgi', {})])
    return {
        'asgi': _runtimes(
            [
                ('ASGI asyncio', 'asgi', {'loop': 'asyncio'}),
                ('ASGI trio', 'asgi', {'pyrt': 'trio', 'module': 'asgi_trio'}),
            ]
        ),
        'rsgi': _runtimes(
            [
                ('RSGI asyncio', 'rsgi', {'loop': 'asyncio'}),
                ('RSGI trio', 'rsgi', {'pyrt': 'trio', 'module': 'rsgi_trio'}),
            ]
        ),
        'wsgi': {
            **wsgi_threading,
            **_runtimes([('WSGI gevent', 'wsgi', {'pyrt': 'gevent', 'module': 'wsgi_gevent'})]),
        },
        'sync': {
            **_runtimes([('RSGI threading', 'rsgi', {'pyrt': 'threading', 'module': 'rsgi_sync'})]),
            **wsgi_threading,
        },
    }


def runtimes_ft():
    asyncio_opts = {'loop': 'asyncio', 'procs': 2}
    tonio_opts = {'threads': 4, 'pyrt_threads': 2}
    return {
        'asgi': _runtimes(
            [
                ('ASGI asyncio', 'asgi', asyncio_opts),
                ('ASGI tonio', 'asgi', {'pyrt': 'tonio-colored', 'module': 'asgi_tonio', **tonio_opts}),
            ]
        ),
        'rsgi': _runtimes(
            [
                ('RSGI asyncio', 'rsgi', asyncio_opts),
                ('RSGI tonio-colored', 'rsgi', {'pyrt': 'tonio-colored', 'module': 'rsgi_tonio', **tonio_opts}),
                ('RSGI tonio-gen', 'rsgi', {'pyrt': 'tonio-gen', 'module': 'rsgi_tonio_gen', **tonio_opts}),
            ]
        ),
    }


def vs_asgi():
    results = {}
    benches = {'get 10KB': ('b10k', {}), 'echo 10KB (iter)': ('echoi', {'post': 10 * 1024})}
    for fw in ['granian_asgi', 'gunicorn_asgi', 'uvicorn_h11', 'uvicorn_httptools', 'uvicorn_zttp', 'hypercorn']:
        for key, bench_data in benches.items():
            route, opts = bench_data
            opts['concurrencies'] = [128]
            fw_app = fw.split('_')[1] if fw.startswith('granian') else fw
            title = ' '.join(item.title() for item in fw.split('_'))
            with app(fw_app):
                results[f'{title} {key}'] = benchmark(route, **opts)
    return results


def vs_wsgi():
    results = {}
    benches = {'get 10KB': ('b10k', {}), 'echo 10KB (iter)': ('echoi', {'post': 10 * 1024})}
    for fw in ['granian_wsgi', 'gunicorn_gthread', 'gunicorn_gevent', 'uwsgi']:
        for key, bench_data in benches.items():
            route, opts = bench_data
            opts['concurrencies'] = [64]
            fw_app = fw.split('_')[1] if fw.startswith('granian') else fw
            title = ' '.join(item.title() for item in fw.split('_'))
            with app(fw_app, bthreads=1):
                results[f'{title} {key}'] = benchmark(route, **opts)
    return results


def vs_http2():
    results = {}
    benches = {'get 10KB': ('b10k', {}), 'echo 10KB (iter)': ('echoi', {'post': 10 * 1024})}
    for fw in ['granian_asgi', 'gunicorn_asgi', 'uvicorn_zttp', 'hypercorn']:
        for key, bench_data in benches.items():
            route, opts = bench_data
            opts['concurrencies'] = [128]
            fw_app = fw.split('_')[1] if fw.startswith('granian') else fw
            title = ' '.join(item.title() for item in fw.split('_'))
            with app(fw_app, http='2'):
                results[f'{title} {key}'] = benchmark(route, h2=True, **opts)
    return results


def vs_files():
    results = {}
    with app('asgi', bthreads=1):
        results['Granian (pathsend)'] = benchmark('fp', concurrencies=[128])
    for fw in ['gunicorn_asgi', 'uvicorn_h11', 'uvicorn_httptools', 'hypercorn']:
        title = ' '.join(item.title() for item in fw.split('_'))
        with app(fw):
            results[title] = benchmark('fb', concurrencies=[128])
    return results


def vs_io():
    results = {}
    benches = {'10ms': ('io10', {}), '100ms': ('io100', {})}
    for fw in [
        'granian_rsgi',
        'granian_asgi',
        'granian_wsgi',
        'gunicorn_asgi',
        'uvicorn_httptools',
        'hypercorn',
        'gunicorn_gevent',
        'uwsgi',
    ]:
        for key, bench_data in benches.items():
            route, opts = bench_data
            opts['concurrencies'] = [512]
            fw_app = fw.split('_')[1] if fw.startswith('granian') else fw
            title = ' '.join(item.title() for item in fw.split('_'))
            with app(fw_app):
                results[f'{title} {key}'] = benchmark(route, **opts)
    return results


def vs_ws():
    results = {}
    for fw in [
        'granian_rsgi',
        'granian_asgi',
        'gunicorn_asgi',
        'uvicorn_h11',
        'hypercorn',
    ]:
        fw_app = fw.split('_')[1] if fw.startswith('granian') else fw
        title = ' '.join(item.title() for item in fw.split('_'))
        with app(fw_app, ws=True, app_path='ws.app'):
            results[title] = benchmark_ws()
    return results


def _granian_version():
    import granian

    return granian.__version__


def run():
    all_benchmarks = {
        'rsgi_body': rsgi_body_type,
        'interfaces': interfaces,
        'http2': http2,
        'files': files,
        'loops': loops,
        'concurrency_p': concurrency_proc,
        'concurrency_t': concurrency_threads,
        'concurrency_tonio': concurrency_tonio,
        'runtimes_gil': runtimes_gil,
        'runtimes_ft': runtimes_ft,
        'vs_asgi': vs_asgi,
        'vs_wsgi': vs_wsgi,
        'vs_http2': vs_http2,
        'vs_files': vs_files,
        'vs_io': vs_io,
        'vs_ws': vs_ws,
    }
    inp_benchmarks = sys.argv[1:] or ['base']
    if 'base' in inp_benchmarks:
        inp_benchmarks.remove('base')
        inp_benchmarks.extend(['rsgi_body', 'interfaces', 'http2', 'files'])
    if 'concurrency' in inp_benchmarks:
        inp_benchmarks.remove('concurrency')
        inp_benchmarks.extend(['concurrency_p', 'concurrency_t'])
    if 'asyncio' in inp_benchmarks:
        inp_benchmarks.remove('asyncio')
        inp_benchmarks.extend(['loops'])
    if 'vs' in inp_benchmarks:
        inp_benchmarks.remove('vs')
        inp_benchmarks.extend(['vs_asgi', 'vs_wsgi', 'vs_http2', 'vs_files', 'vs_io'])
    run_benchmarks = set(inp_benchmarks) & set(all_benchmarks.keys())

    now = datetime.datetime.utcnow()
    results = {}
    for benchmark_key in run_benchmarks:
        runner = all_benchmarks[benchmark_key]
        results[benchmark_key] = runner()

    with open('results/data.json', 'w') as f:
        pyver = sys.version_info
        f.write(
            json.dumps(
                {
                    'cpu': CPU,
                    'run_at': int(now.timestamp()),
                    'pyver': f'{pyver.major}.{pyver.minor}',
                    'results': results,
                    'granian': _granian_version(),
                }
            )
        )


if __name__ == '__main__':
    run()
