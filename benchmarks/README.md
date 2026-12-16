# Granian benchmarks



Run at: Wed 16 Dec 2026, 18:22    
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
| bytes 10B (c64) | 2612367 | 261083 | 0.244ms | 0.402ms |
| str 10B (c64) | 2644031 | 264224 | 0.241ms | 0.386ms |
| bytes 100KB (c64) | 1024576 | 102437 | 0.623ms | 1.002ms |
| str 100KB (c64) | 1034566 | 103425 | 0.617ms | 0.959ms |


## Interfaces

Comparison between Granian application protocols using plain text responses.

Tests are run with `--blocking-threads 1`.    
The 32KB GET test streams the response in 4KB chunks.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI get 1KB (c128) | 2743744 | 274223 | 0.466ms | 0.731ms |
| RSGI echo 1KB (c128) | 1678191 | 167752 | 0.762ms | 1.185ms |
| RSGI get 32KB (stream) (c128) | 915540 | 91535 | 1.397ms | 2.052ms |
| ASGI get 1KB (c128) | 1674486 | 167401 | 0.763ms | 1.132ms |
| ASGI echo 1KB (c128) | 1045587 | 104533 | 1.223ms | 1.805ms |
| ASGI get 32KB (stream) (c128) | 782191 | 78200 | 1.635ms | 2.556ms |
| WSGI get 1KB (c64) | 2926964 | 292547 | 0.218ms | 0.356ms |
| WSGI echo 1KB (c64) | 2709651 | 270798 | 0.235ms | 0.433ms |
| WSGI get 32KB (stream) (c64) | 733288 | 73314 | 0.872ms | 1.296ms |


## HTTP/2

Comparison between Granian HTTP versions on RSGI using plain text responses.

HTTP/2 tests are run with `--http 2`.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| HTTP/1 get 1KB (c128) | 2703815 | 270225 | 0.473ms | 0.742ms |
| HTTP/1 echo 1KB (c128) | 1675178 | 167468 | 0.763ms | 1.146ms |
| HTTP/2 get 1KB (c128) | 2441100 | 243932 | 2.096ms | 3.316ms |
| HTTP/2 echo 1KB (c128) | 1609011 | 160849 | 3.18ms | 4.982ms |


## File responses

Comparison between Granian application protocols using ~50KB JPEG image.    
WSGI is not part of the benchmark since the protocol doesn't implement anything different from returning the file's contents directly.

Tests are run with `--runtime-blocking-threads 1`.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI (c128) | 915148 | 91501 | 1.397ms | 2.038ms |
| ASGI (c128) | 416043 | 41605 | 3.075ms | 4.274ms |
| ASGI pathsend (c128) | 939266 | 93917 | 1.361ms | 1.9ms |


### Other benchmarks

- [Concurrency benchmarks](./concurrency.md)
- [Versus 3rd party servers](./vs.md)
- [AsyncIO-specific benchmarks](./asyncio.md)
- [Python runtimes](./runtimes.md)
