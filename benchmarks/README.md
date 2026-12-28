# Granian benchmarks



Run at: Mon 28 Dec 2026, 19:50    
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
- With `uvloop` event-loop on async protocols

Tests are peformed using `oha` utility, with the concurrency specified in the specific test. The test run for 10 seconds, preceeded by a *primer* run at concurrency 8 for 4 seconds, and a *warmup* run at the maximum configured concurrency for the test for 3 seconds.

## RSGI response types

RSGI plain text response comparison using protocol `response_str` and `response_bytes`.

| Type | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| bytes 10B (c64) | 2753599 | 275184 | 0.232ms | 0.371ms |
| str 10B (c64) | 2657223 | 265571 | 0.24ms | 0.392ms |
| bytes 100KB (c64) | 1067573 | 106709 | 0.598ms | 0.959ms |
| str 100KB (c64) | 1082256 | 108181 | 0.59ms | 0.918ms |


## Interfaces

Comparison between Granian application protocols using plain text responses.

Tests are run with `--blocking-threads 1`.    
The 32KB GET test streams the response in 4KB chunks.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI get 1KB (c128) | 2798119 | 279640 | 0.457ms | 0.717ms |
| RSGI echo 1KB (c128) | 1615061 | 161450 | 0.792ms | 1.194ms |
| RSGI get 32KB (stream) (c128) | 971809 | 97160 | 1.316ms | 1.875ms |
| ASGI get 1KB (c128) | 1652321 | 165187 | 0.774ms | 1.132ms |
| ASGI echo 1KB (c128) | 1098290 | 109780 | 1.164ms | 1.654ms |
| ASGI get 32KB (stream) (c128) | 797348 | 79724 | 1.604ms | 2.513ms |
| WSGI get 1KB (c64) | 2788362 | 278694 | 0.229ms | 0.377ms |
| WSGI echo 1KB (c64) | 2644788 | 264307 | 0.241ms | 0.45ms |
| WSGI get 32KB (stream) (c64) | 748783 | 74857 | 0.853ms | 1.215ms |


## HTTP/2

Comparison between Granian HTTP versions on RSGI using plain text responses.

HTTP/2 tests are run with `--http 2`.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| HTTP/1 get 1KB (c128) | 2777364 | 277594 | 0.46ms | 0.716ms |
| HTTP/1 echo 1KB (c128) | 1669220 | 166868 | 0.766ms | 1.164ms |
| HTTP/2 get 1KB (c128) | 2374539 | 237304 | 2.155ms | 3.437ms |
| HTTP/2 echo 1KB (c128) | 1593010 | 159249 | 3.212ms | 5.103ms |


## File responses

Comparison between Granian application protocols using ~50KB JPEG image.    
WSGI is not part of the benchmark since the protocol doesn't implement anything different from returning the file's contents directly.

Tests are run with `--runtime-blocking-threads 1`.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI (c128) | 946247 | 94610 | 1.351ms | 1.818ms |
| ASGI (c128) | 429516 | 42949 | 2.978ms | 4.038ms |
| ASGI pathsend (c128) | 928373 | 92820 | 1.377ms | 1.939ms |


### Other benchmarks

- [Concurrency benchmarks](./concurrency.md)
- [Versus 3rd party servers](./vs.md)
- [AsyncIO-specific benchmarks](./asyncio.md)
- [Python runtimes](./runtimes.md)
