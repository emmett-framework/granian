# Granian benchmarks



## Python runtimes

Run at: Wed 16 Dec 2026, 17:07    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0

Comparison between the Python runtimes supported by Granian.

Same methodology of the main benchmarks applies, except the AsyncIO runtime is run with `--loop asyncio`.

The *get* benchmark consists of an HTTP GET request returning a 10KB plain-text response (the response is a single static byte string).

The *echo* benchmark consists of an HTTP POST request with a 10KB plain-text body, which will be *streamed* back (the iteration happens in chunks with a dimension depending on the underlying protocol).

The *io* benchmark consists of an HTTP GET request waiting 10ms before returning a 10 bytes plain-text response.

### GIL

#### ASGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 937029 | 93681 | 1.365ms | 2.344ms |
| ASGI asyncio echo 10KB (iter) (c128) | 335389 | 33542 | 3.814ms | 5.48ms |
| ASGI asyncio io 10ms (c960) | 628350 | 62884 | 15.26ms | 24.538ms |
| ASGI trio get 10KB (c128) | 565340 | 56527 | 2.263ms | 4.065ms |
| ASGI trio echo 10KB (iter) (c128) | 180710 | 18079 | 7.08ms | 9.432ms |
| ASGI trio io 10ms (c960) | 306137 | 30681 | 31.309ms | 42.938ms |


#### RSGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI asyncio get 10KB (c128) | 789056 | 78899 | 1.621ms | 2.565ms |
| RSGI asyncio echo 10KB (iter) (c128) | 277029 | 27702 | 4.618ms | 6.77ms |
| RSGI asyncio io 10ms (c960) | 554588 | 55517 | 17.289ms | 23.372ms |
| RSGI trio get 10KB (c128) | 518458 | 51845 | 2.468ms | 4.032ms |
| RSGI trio echo 10KB (iter) (c128) | 163816 | 16389 | 7.808ms | 10.7ms |
| RSGI trio io 10ms (c960) | 278473 | 27915 | 34.397ms | 46.909ms |


#### WSGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| WSGI threading get 10KB (c128) | 661886 | 66178 | 1.932ms | 9.678ms |
| WSGI threading echo 10KB (iter) (c128) | 316032 | 31609 | 4.047ms | 15.418ms |
| WSGI threading io 10ms (c960) | 396947 | 39756 | 24.141ms | 65.479ms |
| WSGI gevent get 10KB (c128) | 514184 | 51418 | 2.488ms | 3.719ms |
| WSGI gevent echo 10KB (iter) (c128) | 280562 | 28060 | 4.56ms | 6.829ms |
| WSGI gevent io 10ms (c960) | 407265 | 40788 | 23.538ms | 31.98ms |


#### RSGI and WSGI on threads

Comparison between synchronous RSGI and WSGI applications on the threading runtime.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI threading get 10KB (c128) | 1301278 | 130092 | 0.982ms | 5.916ms |
| RSGI threading echo 10KB (iter) (c128) | 242861 | 24292 | 5.267ms | 5.756ms |
| RSGI threading io 10ms (c960) | 684593 | 68494 | 14.008ms | 24.777ms |
| WSGI threading get 10KB (c128) | 661886 | 66178 | 1.932ms | 9.678ms |
| WSGI threading echo 10KB (iter) (c128) | 316032 | 31609 | 4.047ms | 15.418ms |
| WSGI threading io 10ms (c960) | 396947 | 39756 | 24.141ms | 65.479ms |


### Free-threaded

The AsyncIO runtime is run with `--workers 2`.    
The tonio runtime is run with `--runtime-threads 4` and `--py-runtime-threads 2`.

#### ASGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 1799651 | 179882 | 0.71ms | 1.2ms |
| ASGI asyncio echo 10KB (iter) (c128) | 820627 | 82049 | 1.558ms | 3.185ms |
| ASGI asyncio io 10ms (c960) | 863386 | 86366 | 11.108ms | 12.482ms |
| ASGI tonio get 10KB (c128) | 2413315 | 241170 | 0.529ms | 0.831ms |
| ASGI tonio echo 10KB (iter) (c128) | 1185036 | 118468 | 1.079ms | 1.543ms |
| ASGI tonio io 10ms (c960) | 843049 | 84338 | 11.377ms | 12.064ms |


#### RSGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI asyncio get 10KB (c128) | 2511220 | 250979 | 0.509ms | 0.877ms |
| RSGI asyncio echo 10KB (iter) (c128) | 968053 | 96788 | 1.321ms | 2.263ms |
| RSGI asyncio io 10ms (c960) | 852458 | 85270 | 11.252ms | 12.69ms |
| RSGI tonio-colored get 10KB (c128) | 3524139 | 352272 | 0.362ms | 0.579ms |
| RSGI tonio-colored echo 10KB (iter) (c128) | 1337301 | 133689 | 0.956ms | 1.525ms |
| RSGI tonio-colored io 10ms (c960) | 869479 | 86976 | 11.031ms | 11.691ms |
| RSGI tonio-gen get 10KB (c128) | 3648434 | 364697 | 0.35ms | 0.573ms |
| RSGI tonio-gen echo 10KB (iter) (c128) | 1177350 | 117694 | 1.086ms | 1.665ms |
| RSGI tonio-gen io 10ms (c960) | 900652 | 90087 | 10.649ms | 10.846ms |

