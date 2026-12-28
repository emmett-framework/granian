# Granian benchmarks



## VS 3rd party comparison

Run at: Mon 28 Dec 2026, 19:58    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0

### Methodology

Unless otherwise specified in the specific benchmark section, Granian is run:

- Using default configuration, thus:
  - 1 worker
  - `auto` runtime mode
- With `--runtime-threads 2`
- With `--http 1` flag
- With `--no-ws` flag

Tests are peformed using `oha` utility, with the concurrency specified in the specific test. The test run for 10 seconds, preceeded by a *primer* run at concurrency 8 for 4 seconds, and a *warmup* run at the maximum configured concurrency for the test for 3 seconds.

All the async servers – including Granian – are using `uvloop` for the asyncio event-loop implementation.

All the reported 3rd party servers were installed using the latest available version at the time of the run.

The *get* benchmark consists of an HTTP GET request returning a 10KB plain-text response (the response is a single static byte string).

The *echo* benchmark consists of an HTTP POST request with a 10KB plain-text body, which will be *streamed* back (the iteration happens in chunks with a dimension depending on the underlying protocol).

### ASGI

![ASGI chart](./charts/vs_asgi_rps.png)

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Asgi get 10KB (c128) | 1533333 | 153286 | 0.834ms | 1.206ms |
| Granian Asgi echo 10KB (iter) (c128) | 774396 | 77428 | 1.652ms | 2.423ms |
| Gunicorn Asgi get 10KB (c128) | 346440 | 34647 | 3.693ms | 5.46ms |
| Gunicorn Asgi echo 10KB (iter) (c128) | 290094 | 29014 | 4.41ms | 6.531ms |
| Uvicorn H11 get 10KB (c128) | 112602 | 11270 | 11.359ms | 12.339ms |
| Uvicorn H11 echo 10KB (iter) (c128) | 95593 | 9569 | 13.381ms | 13.569ms |
| Uvicorn Httptools get 10KB (c128) | 463426 | 46342 | 2.761ms | 3.194ms |
| Uvicorn Httptools echo 10KB (iter) (c128) | 341707 | 34174 | 3.744ms | 4.198ms |
| Uvicorn Zttp get 10KB (c128) | 412500 | 41254 | 3.101ms | 3.169ms |
| Uvicorn Zttp echo 10KB (iter) (c128) | 309005 | 30907 | 4.14ms | 5.13ms |
| Hypercorn get 10KB (c128) | 77428 | 7754 | 16.516ms | 17.724ms |
| Hypercorn echo 10KB (iter) (c128) | 69081 | 6919 | 18.512ms | 20.117ms |


### WSGI

Granian is run with `--blocking-threads 1`.

![WSGI chart](./charts/vs_wsgi_rps.png)

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Wsgi get 10KB (c64) | 2371438 | 237016 | 0.269ms | 0.421ms |
| Granian Wsgi echo 10KB (iter) (c64) | 2043253 | 204271 | 0.312ms | 0.429ms |
| Gunicorn Gthread get 10KB (c64) | 85130 | 8517 | 7.514ms | 9.822ms |
| Gunicorn Gthread echo 10KB (iter) (c64) | 66471 | 6652 | 9.623ms | 10.929ms |
| Gunicorn Gevent get 10KB (c64) | 106546 | 10660 | 5.858ms | 0.12ms |
| Gunicorn Gevent echo 10KB (iter) (c64) | 82428 | 8247 | 7.393ms | 0.16ms |
| Uwsgi get 10KB (c64) | 122692 | 12275 | 5.212ms | 6.329ms |
| Uwsgi echo 10KB (iter) (c64) | 93843 | 9389 | 6.815ms | 8.058ms |


### HTTP/2

Granian is run with `--http 2`.

![HTTP/2 chart](./charts/vs_http2_rps.png)

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Asgi get 10KB (c128) | 1544437 | 154399 | 3.313ms | 4.941ms |
| Granian Asgi echo 10KB (iter) (c128) | 716644 | 71673 | 7.14ms | 10.25ms |
| Gunicorn Asgi get 10KB (c128) | 67708 | 6820 | 75.282ms | 83.828ms |
| Gunicorn Asgi echo 10KB (iter) (c128) | 50416 | 5091 | 101.137ms | 110.453ms |
| Uvicorn Zttp get 10KB (c128) | 287439 | 28781 | 17.796ms | 23.068ms |
| Uvicorn Zttp echo 10KB (iter) (c128) | 229134 | 22955 | 22.308ms | 27.734ms |
| Hypercorn get 10KB (c128) | 58806 | 5929 | 86.622ms | 105.883ms |
| Hypercorn echo 10KB (iter) (c128) | 47400 | 4790 | 107.412ms | 123.666ms |


### ASGI file responses

The benchmark performs an HTTP GET request returning a ~50KB JPEG image. While on *pathsend* the implementation is entirely provided by the underlying protocol, in all the other cases the entirety of the file is read and collected in memory and thus returned as a single byte string.

Granian is run with `--runtime-blocking-threads 1`.

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian (pathsend) (c128) | 924245 | 92405 | 1.384ms | 1.9ms |
| Gunicorn Asgi (c128) | 191213 | 19130 | 6.69ms | 9.715ms |
| Uvicorn H11 (c128) | 99710 | 9982 | 12.825ms | 14.2ms |
| Uvicorn Httptools (c128) | 241884 | 24195 | 5.289ms | 5.56ms |
| Hypercorn (c128) | 70281 | 7038 | 18.197ms | 20.097ms |


### Long I/O

Plain text response comparison simulating *long* I/O waits (10ms and 100ms).

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Rsgi 10ms (c512) | 467040 | 46734 | 10.954ms | 12.655ms |
| Granian Rsgi 100ms (c512) | 49798 | 5028 | 101.885ms | 104.671ms |
| Granian Asgi 10ms (c512) | 462871 | 46317 | 11.052ms | 13.091ms |
| Granian Asgi 100ms (c512) | 50176 | 5066 | 101.756ms | 105.09ms |
| Granian Wsgi 10ms (c512) | 490174 | 49046 | 10.436ms | 11.785ms |
| Granian Wsgi 100ms (c512) | 50688 | 5117 | 100.672ms | 104.925ms |
| Gunicorn Asgi 10ms (c512) | 334948 | 33528 | 15.272ms | 20.621ms |
| Gunicorn Asgi 100ms (c512) | 45813 | 4631 | 110.921ms | 111.037ms |
| Uvicorn Httptools 10ms (c512) | 430292 | 43056 | 11.89ms | 12.813ms |
| Uvicorn Httptools 100ms (c512) | 50378 | 5087 | 100.982ms | 104.607ms |
| Hypercorn 10ms (c512) | 76556 | 7703 | 66.685ms | 79.113ms |
| Hypercorn 100ms (c512) | 49524 | 5001 | 102.85ms | 108.848ms |
| Gunicorn Gevent 10ms (c512) | 98123 | 9859 | 52.028ms | 93.41ms |
| Gunicorn Gevent 100ms (c512) | 50378 | 5087 | 101.054ms | 107.177ms |
| Uwsgi 10ms (c512) | 988 | 447 | 987.449ms | 1042.446ms |
| Uwsgi 100ms (c512) | 7 | 54 | 9622.146ms | 9922.494ms |


### Websockets

Websocket broadcasting comparison with concurrent clients sending a predefined amount of messages and receiving those messages from all the connected clients. The benchmark takes the time required for the test to run and compute the relevant throughput (in messages per second). Messages are ~1KB JSON text frames, sent without compression.

Granian is run with `--ws`.

![Websockets chart](./charts/vs_ws_throughput.png)

| Clients | Server | Receive throughput | Combined throughput |
| --- | --- | --- | --- |
| 16 | Granian Rsgi | 250157 | 265792 |
| 16 | Granian Asgi | 247367 | 262827 |
| 16 | Gunicorn Asgi | 89977 | 95600 |
| 16 | Uvicorn H11 | 133861 | 142227 |
| 16 | Hypercorn | 70806 | 75232 |
| 32 | Granian Rsgi | 229290 | 236455 |
| 32 | Granian Asgi | 223245 | 230222 |
| 32 | Gunicorn Asgi | 114597 | 118179 |
| 32 | Uvicorn H11 | 141268 | 145682 |
| 32 | Hypercorn | 84489 | 87130 |
| 64 | Granian Rsgi | 251640 | 255572 |
| 64 | Granian Asgi | 245242 | 249073 |
| 64 | Gunicorn Asgi | 131858 | 133919 |
| 64 | Uvicorn H11 | 139646 | 141828 |
| 64 | Hypercorn | 91164 | 92588 |

