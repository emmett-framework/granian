# Granian benchmarks



## VS 3rd party comparison

Run at: Wed 16 Dec 2026, 01:22    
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

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Asgi get 10KB (c128) | 1516169 | 151574 | 0.843ms | 1.207ms |
| Granian Asgi echo 10KB (iter) (c128) | 750223 | 75009 | 1.705ms | 2.527ms |
| Gunicorn Asgi get 10KB (c128) | 332255 | 33227 | 3.851ms | 5.687ms |
| Gunicorn Asgi echo 10KB (iter) (c128) | 298157 | 29819 | 4.291ms | 6.334ms |
| Uvicorn H11 get 10KB (c128) | 116895 | 11699 | 10.944ms | 11.142ms |
| Uvicorn H11 echo 10KB (iter) (c128) | 97435 | 9754 | 13.129ms | 13.28ms |
| Uvicorn Httptools get 10KB (c128) | 485821 | 48588 | 2.633ms | 2.947ms |
| Uvicorn Httptools echo 10KB (iter) (c128) | 372520 | 37255 | 3.434ms | 3.513ms |
| Uvicorn Zttp get 10KB (c128) | 402346 | 40234 | 3.18ms | 3.25ms |
| Uvicorn Zttp echo 10KB (iter) (c128) | 315650 | 31566 | 4.054ms | 4.264ms |
| Hypercorn get 10KB (c128) | 77752 | 7785 | 16.448ms | 17.99ms |
| Hypercorn echo 10KB (iter) (c128) | 69922 | 7003 | 18.289ms | 19.725ms |


### WSGI

Granian is run with `--blocking-threads 1`.

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Wsgi get 10KB (c64) | 2341069 | 233946 | 0.272ms | 0.48ms |
| Granian Wsgi echo 10KB (iter) (c64) | 1632495 | 163200 | 0.391ms | 0.528ms |
| Gunicorn Gthread get 10KB (c64) | 86578 | 8662 | 7.389ms | 9.675ms |
| Gunicorn Gthread echo 10KB (iter) (c64) | 67415 | 6746 | 9.488ms | 11.597ms |
| Gunicorn Gevent get 10KB (c64) | 107979 | 10802 | 5.696ms | 263.234ms |
| Gunicorn Gevent echo 10KB (iter) (c64) | 84762 | 8480 | 7.229ms | 266.136ms |
| Uwsgi get 10KB (c64) | 123945 | 12399 | 5.16ms | 6.253ms |
| Uwsgi echo 10KB (iter) (c64) | 94852 | 9490 | 6.743ms | 7.984ms |


### HTTP/2

Granian is run with `--http 2`.

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Asgi get 10KB (c128) | 1544873 | 154455 | 3.312ms | 4.762ms |
| Granian Asgi echo 10KB (iter) (c128) | 723635 | 72363 | 7.071ms | 10.149ms |
| Gunicorn Asgi get 10KB (c128) | 68170 | 6864 | 74.061ms | 82.807ms |
| Gunicorn Asgi echo 10KB (iter) (c128) | 48056 | 4855 | 106.118ms | 117.688ms |
| Uvicorn Zttp get 10KB (c128) | 286592 | 28699 | 17.847ms | 22.879ms |
| Uvicorn Zttp echo 10KB (iter) (c128) | 227187 | 22759 | 22.504ms | 29.149ms |
| Hypercorn get 10KB (c128) | 59500 | 5999 | 85.735ms | 106.237ms |
| Hypercorn echo 10KB (iter) (c128) | 45378 | 4586 | 112.253ms | 126.725ms |


### ASGI file responses

The benchmark performs an HTTP GET request returning a ~50KB JPEG image. While on *pathsend* the implementation is entirely provided by the underlying protocol, in all the other cases the entirety of the file is read and collected in memory and thus returned as a single byte string.

Granian is run with `--runtime-blocking-threads 1`.

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian (pathsend) (c128) | 903605 | 90342 | 1.415ms | 2.033ms |
| Gunicorn Asgi (c128) | 191946 | 19203 | 6.665ms | 9.759ms |
| Uvicorn H11 (c128) | 101544 | 10165 | 12.596ms | 12.862ms |
| Uvicorn Httptools (c128) | 249491 | 24957 | 5.128ms | 5.231ms |
| Hypercorn (c128) | 70327 | 7044 | 18.183ms | 18.572ms |


### Long I/O

Plain text response comparison simulating *long* I/O waits (10ms and 100ms).

| Server | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| Granian Rsgi 10ms (c512) | 462004 | 46226 | 11.075ms | 13.188ms |
| Granian Rsgi 100ms (c512) | 50176 | 5066 | 101.524ms | 105.234ms |
| Granian Asgi 10ms (c512) | 450044 | 45031 | 11.37ms | 13.907ms |
| Granian Asgi 100ms (c512) | 50185 | 5067 | 101.739ms | 105.619ms |
| Granian Wsgi 10ms (c512) | 412636 | 41293 | 12.396ms | 17.835ms |
| Granian Wsgi 100ms (c512) | 50688 | 5117 | 100.61ms | 104.493ms |
| Gunicorn Asgi 10ms (c512) | 333830 | 33415 | 15.324ms | 21.958ms |
| Gunicorn Asgi 100ms (c512) | 47087 | 4758 | 108.273ms | 109.631ms |
| Uvicorn Httptools 10ms (c512) | 440120 | 44037 | 11.624ms | 12.481ms |
| Uvicorn Httptools 100ms (c512) | 50336 | 5082 | 101.099ms | 104.209ms |
| Hypercorn 10ms (c512) | 76507 | 7697 | 66.669ms | 78.816ms |
| Hypercorn 100ms (c512) | 49518 | 5000 | 102.84ms | 108.738ms |
| Gunicorn Gevent 10ms (c512) | 100647 | 10111 | 50.737ms | 109.739ms |
| Gunicorn Gevent 100ms (c512) | 50283 | 5077 | 101.145ms | 107.276ms |
| Uwsgi 10ms (c512) | 977 | 443 | 998.48ms | 1138.835ms |
| Uwsgi 100ms (c512) | 7 | 54 | 9616.319ms | 9916.663ms |


### Websockets

Websocket broadcasting comparison with concurrent clients sending a predefined amount of messages and receiving those messages from all the connected clients. The benchmark takes the time required for the test to run and compute the relevant throughput (in messages per second). Messages are ~1KB JSON text frames, sent without compression.

Granian is run with `--ws`.

| Clients | Server | Receive throughput | Combined throughput |
| --- | --- | --- | --- |
| 16 | Granian Rsgi | 241830 | 256944 |
| 16 | Granian Asgi | 248620 | 264158 |
| 16 | Gunicorn Asgi | 90968 | 96653 |
| 16 | Uvicorn H11 | 137872 | 146489 |
| 16 | Hypercorn | 74320 | 78965 |
| 32 | Granian Rsgi | 229827 | 237010 |
| 32 | Granian Asgi | 240084 | 247587 |
| 32 | Gunicorn Asgi | 117029 | 120686 |
| 32 | Uvicorn H11 | 139988 | 144362 |
| 32 | Hypercorn | 83619 | 86233 |
| 64 | Granian Rsgi | 257992 | 262024 |
| 64 | Granian Asgi | 248079 | 251955 |
| 64 | Gunicorn Asgi | 133340 | 135423 |
| 64 | Uvicorn H11 | 141829 | 144045 |
| 64 | Hypercorn | 92752 | 94202 |

