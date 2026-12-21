# Granian benchmarks



## VS 3rd party comparison

Run at: Wed 16 Dec 2026, 17:31    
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
| Granian Asgi get 10KB (c128) | 1517191 | 151666 | 0.843ms | 1.216ms |
| Granian Asgi echo 10KB (iter) (c128) | 758164 | 75799 | 1.687ms | 2.378ms |
| Gunicorn Asgi get 10KB (c128) | 342525 | 34253 | 3.735ms | 5.526ms |
| Gunicorn Asgi echo 10KB (iter) (c128) | 297525 | 29755 | 4.3ms | 6.352ms |
| Uvicorn H11 get 10KB (c128) | 115487 | 11558 | 11.078ms | 11.26ms |
| Uvicorn H11 echo 10KB (iter) (c128) | 97089 | 9718 | 13.175ms | 15.897ms |
| Uvicorn Httptools get 10KB (c128) | 483511 | 48345 | 2.646ms | 3.288ms |
| Uvicorn Httptools echo 10KB (iter) (c128) | 353279 | 35330 | 3.621ms | 4.182ms |
| Uvicorn Zttp get 10KB (c128) | 399153 | 39914 | 3.205ms | 3.268ms |
| Uvicorn Zttp echo 10KB (iter) (c128) | 310785 | 31081 | 4.117ms | 4.419ms |
| Hypercorn get 10KB (c128) | 77875 | 7798 | 16.42ms | 17.837ms |
| Hypercorn echo 10KB (iter) (c128) | 69684 | 6979 | 18.35ms | 18.706ms |


### WSGI

Granian is run with `--blocking-threads 1`.

![WSGI chart](./charts/vs_wsgi_rps.png)

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Wsgi get 10KB (c64) | 2371735 | 237032 | 0.269ms | 0.474ms |
| Granian Wsgi echo 10KB (iter) (c64) | 1649339 | 164883 | 0.387ms | 0.732ms |
| Gunicorn Gthread get 10KB (c64) | 86350 | 8639 | 7.407ms | 8.849ms |
| Gunicorn Gthread echo 10KB (iter) (c64) | 68113 | 6816 | 9.391ms | 11.588ms |
| Gunicorn Gevent get 10KB (c64) | 112070 | 11210 | 5.589ms | 290.295ms |
| Gunicorn Gevent echo 10KB (iter) (c64) | 84733 | 8478 | 6.22ms | 0.154ms |
| Uwsgi get 10KB (c64) | 122527 | 12256 | 5.22ms | 6.292ms |
| Uwsgi echo 10KB (iter) (c64) | 96214 | 9626 | 6.648ms | 7.742ms |


### HTTP/2

Granian is run with `--http 2`.

![HTTP/2 chart](./charts/vs_http2_rps.png)

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Asgi get 10KB (c128) | 1447642 | 144717 | 3.535ms | 5.052ms |
| Granian Asgi echo 10KB (iter) (c128) | 715405 | 71546 | 7.152ms | 10.215ms |
| Gunicorn Asgi get 10KB (c128) | 67672 | 6816 | 74.543ms | 83.0ms |
| Gunicorn Asgi echo 10KB (iter) (c128) | 48403 | 4889 | 104.915ms | 114.674ms |
| Uvicorn Zttp get 10KB (c128) | 289092 | 28951 | 17.69ms | 22.714ms |
| Uvicorn Zttp echo 10KB (iter) (c128) | 228045 | 22844 | 22.428ms | 27.787ms |
| Hypercorn get 10KB (c128) | 59530 | 6002 | 85.558ms | 105.827ms |
| Hypercorn echo 10KB (iter) (c128) | 45884 | 4638 | 110.951ms | 125.269ms |


### ASGI file responses

The benchmark performs an HTTP GET request returning a ~50KB JPEG image. While on *pathsend* the implementation is entirely provided by the underlying protocol, in all the other cases the entirety of the file is read and collected in memory and thus returned as a single byte string.

Granian is run with `--runtime-blocking-threads 1`.

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian (pathsend) (c128) | 939990 | 93981 | 1.36ms | 1.865ms |
| Gunicorn Asgi (c128) | 193259 | 19334 | 6.619ms | 9.795ms |
| Uvicorn H11 (c128) | 101769 | 10187 | 12.566ms | 12.745ms |
| Uvicorn Httptools (c128) | 247359 | 24744 | 5.172ms | 5.391ms |
| Hypercorn (c128) | 70652 | 7076 | 18.102ms | 20.39ms |


### Long I/O

Plain text response comparison simulating *long* I/O waits (10ms and 100ms).

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Rsgi 10ms (c512) | 462109 | 46240 | 11.073ms | 13.225ms |
| Granian Rsgi 100ms (c512) | 50184 | 5067 | 101.07ms | 103.384ms |
| Granian Asgi 10ms (c512) | 460162 | 46040 | 11.115ms | 13.414ms |
| Granian Asgi 100ms (c512) | 50176 | 5067 | 101.647ms | 105.817ms |
| Granian Wsgi 10ms (c512) | 429419 | 42970 | 11.912ms | 16.214ms |
| Granian Wsgi 100ms (c512) | 50688 | 5118 | 100.664ms | 104.305ms |
| Gunicorn Asgi 10ms (c512) | 329656 | 32995 | 15.519ms | 21.72ms |
| Gunicorn Asgi 100ms (c512) | 46421 | 4691 | 109.692ms | 110.339ms |
| Uvicorn Httptools 10ms (c512) | 440274 | 44053 | 11.62ms | 12.49ms |
| Uvicorn Httptools 100ms (c512) | 50302 | 5079 | 101.049ms | 104.205ms |
| Hypercorn 10ms (c512) | 77088 | 7756 | 66.218ms | 78.883ms |
| Hypercorn 100ms (c512) | 49558 | 5005 | 102.783ms | 108.623ms |
| Gunicorn Gevent 10ms (c512) | 100732 | 10120 | 50.69ms | 95.324ms |
| Gunicorn Gevent 100ms (c512) | 50294 | 5078 | 101.177ms | 108.447ms |
| Uwsgi 10ms (c512) | 987 | 446 | 987.651ms | 1048.468ms |
| Uwsgi 100ms (c512) | 7 | 54 | 9611.821ms | 9912.128ms |


### Websockets

Websocket broadcasting comparison with concurrent clients sending a predefined amount of messages and receiving those messages from all the connected clients. The benchmark takes the time required for the test to run and compute the relevant throughput (in messages per second). Messages are ~1KB JSON text frames, sent without compression.

Granian is run with `--ws`.

![Websockets chart](./charts/vs_ws_throughput.png)

| Clients | Server | Receive throughput | Combined throughput |
| --- | --- | --- | --- |
| 16 | Granian Rsgi | 247592 | 263066 |
| 16 | Granian Asgi | 241138 | 256209 |
| 16 | Gunicorn Asgi | 92382 | 98155 |
| 16 | Uvicorn H11 | 131191 | 139390 |
| 16 | Hypercorn | 69628 | 73980 |
| 32 | Granian Rsgi | 219140 | 225988 |
| 32 | Granian Asgi | 245464 | 253135 |
| 32 | Gunicorn Asgi | 116224 | 119855 |
| 32 | Uvicorn H11 | 138433 | 142759 |
| 32 | Hypercorn | 83808 | 86427 |
| 64 | Granian Rsgi | 250916 | 254836 |
| 64 | Granian Asgi | 245238 | 249070 |
| 64 | Gunicorn Asgi | 130449 | 132487 |
| 64 | Uvicorn H11 | 138190 | 140350 |
| 64 | Hypercorn | 91795 | 93229 |

