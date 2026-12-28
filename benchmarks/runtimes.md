# Granian benchmarks



## Python runtimes

Run at: Mon 28 Dec 2026, 21:03    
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
| ASGI asyncio get 10KB (c128) | 958755 | 95843 | 1.334ms | 2.309ms |
| ASGI asyncio echo 10KB (iter) (c128) | 327841 | 32785 | 3.903ms | 5.637ms |
| ASGI asyncio io 10ms (c960) | 603614 | 60411 | 15.885ms | 24.535ms |
| ASGI trio get 10KB (c128) | 595740 | 59570 | 2.147ms | 3.941ms |
| ASGI trio echo 10KB (iter) (c128) | 182928 | 18301 | 6.993ms | 9.062ms |
| ASGI trio io 10ms (c960) | 304444 | 30510 | 31.453ms | 45.993ms |


#### RSGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI asyncio get 10KB (c128) | 783210 | 78314 | 1.633ms | 2.465ms |
| RSGI asyncio echo 10KB (iter) (c128) | 270092 | 27009 | 4.737ms | 6.735ms |
| RSGI asyncio io 10ms (c960) | 544124 | 54454 | 17.623ms | 23.623ms |
| RSGI trio get 10KB (c128) | 500393 | 50043 | 2.556ms | 3.641ms |
| RSGI trio echo 10KB (iter) (c128) | 153642 | 15373 | 8.327ms | 11.611ms |
| RSGI trio io 10ms (c960) | 260687 | 26140 | 36.752ms | 48.563ms |


#### WSGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| WSGI threading get 10KB (c128) | 741665 | 74158 | 1.724ms | 8.687ms |
| WSGI threading echo 10KB (iter) (c128) | 341410 | 34143 | 3.746ms | 14.56ms |
| WSGI threading io 10ms (c960) | 436758 | 43732 | 21.947ms | 55.219ms |
| WSGI gevent get 10KB (c128) | 579530 | 57945 | 2.207ms | 3.158ms |
| WSGI gevent echo 10KB (iter) (c128) | 298211 | 29825 | 4.29ms | 6.068ms |
| WSGI gevent io 10ms (c960) | 449376 | 44994 | 21.334ms | 30.142ms |


#### RSGI and WSGI on threads

Comparison between synchronous RSGI and WSGI applications on the threading runtime.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI threading get 10KB (c128) | 1298984 | 129860 | 0.984ms | 5.919ms |
| RSGI threading echo 10KB (iter) (c128) | 242465 | 24255 | 5.275ms | 5.759ms |
| RSGI threading io 10ms (c960) | 687228 | 68755 | 13.954ms | 24.544ms |
| WSGI threading get 10KB (c128) | 741665 | 74158 | 1.724ms | 8.687ms |
| WSGI threading echo 10KB (iter) (c128) | 341410 | 34143 | 3.746ms | 14.56ms |
| WSGI threading io 10ms (c960) | 436758 | 43732 | 21.947ms | 55.219ms |


### Free-threaded

The AsyncIO runtime is run with `--workers 2`.    
The tonio runtime is run with `--runtime-threads 4` and `--py-runtime-threads 2`.

#### ASGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 1776490 | 177593 | 0.719ms | 1.013ms |
| ASGI asyncio echo 10KB (iter) (c128) | 826031 | 82579 | 1.548ms | 3.118ms |
| ASGI asyncio io 10ms (c960) | 864995 | 86532 | 11.087ms | 12.288ms |
| ASGI tonio get 10KB (c128) | 2437859 | 243606 | 0.524ms | 0.849ms |
| ASGI tonio echo 10KB (iter) (c128) | 1247968 | 124750 | 1.024ms | 1.506ms |
| ASGI tonio io 10ms (c960) | 841587 | 84181 | 11.395ms | 12.107ms |


#### RSGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI asyncio get 10KB (c128) | 2541702 | 253988 | 0.502ms | 0.877ms |
| RSGI asyncio echo 10KB (iter) (c128) | 1049503 | 104917 | 1.218ms | 2.216ms |
| RSGI asyncio io 10ms (c960) | 854445 | 85469 | 11.225ms | 12.641ms |
| RSGI tonio-colored get 10KB (c128) | 3391304 | 338993 | 0.377ms | 0.6ms |
| RSGI tonio-colored echo 10KB (iter) (c128) | 1343386 | 134281 | 0.952ms | 1.489ms |
| RSGI tonio-colored io 10ms (c960) | 886710 | 88698 | 10.817ms | 11.6ms |
| RSGI tonio-gen get 10KB (c128) | 3641062 | 363961 | 0.351ms | 0.577ms |
| RSGI tonio-gen echo 10KB (iter) (c128) | 1250337 | 124987 | 1.022ms | 1.603ms |
| RSGI tonio-gen io 10ms (c960) | 870268 | 87061 | 11.021ms | 11.697ms |

