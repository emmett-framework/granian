# Granian benchmarks



## AsyncIO-specific benchmarks

Run at: Mon 28 Dec 2026, 20:25    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0

Same methodology of the main benchmarks applies.

### Event loops

Comparison between different AsyncIO event loops on async protocols.

The *io* benchmark consists of an HTTP GET request waiting 10ms before returning a 10 bytes plain-text response.

#### GIL

![ASGI event loops (GIL)](./charts/asyncio_gil_rps.png)

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 919138 | 91902 | 1.391ms | 2.481ms |
| ASGI asyncio echo 10KB (iter) (c128) | 320180 | 32019 | 3.996ms | 5.732ms |
| ASGI asyncio io 10ms (c960) | 621984 | 62252 | 15.417ms | 24.468ms |
| ASGI rloop get 10KB (c128) | 1428272 | 142793 | 0.895ms | 1.272ms |
| ASGI rloop echo 10KB (iter) (c128) | 704435 | 70430 | 1.816ms | 2.514ms |
| ASGI rloop io 10ms (c960) | 826781 | 82715 | 11.603ms | 16.382ms |
| ASGI uvloop get 10KB (c128) | 1526352 | 152591 | 0.838ms | 1.23ms |
| ASGI uvloop echo 10KB (iter) (c128) | 749026 | 74890 | 1.707ms | 2.461ms |
| ASGI uvloop io 10ms (c960) | 777181 | 77749 | 12.342ms | 17.44ms |
| ASGI zuvloop get 10KB (c128) | 1614847 | 161424 | 0.792ms | 1.158ms |
| ASGI zuvloop echo 10KB (iter) (c128) | 820049 | 81991 | 1.56ms | 2.263ms |
| ASGI zuvloop io 10ms (c960) | 724811 | 72527 | 13.231ms | 20.495ms |
| RSGI asyncio get 10KB (c128) | 762512 | 76242 | 1.677ms | 2.455ms |
| RSGI asyncio echo 10KB (iter) (c128) | 276715 | 27676 | 4.623ms | 6.609ms |
| RSGI asyncio io 10ms (c960) | 516513 | 51703 | 18.558ms | 25.936ms |
| RSGI rloop get 10KB (c128) | 2213586 | 221253 | 0.577ms | 0.85ms |
| RSGI rloop echo 10KB (iter) (c128) | 754401 | 75431 | 1.696ms | 2.534ms |
| RSGI rloop io 10ms (c960) | 857355 | 85767 | 11.185ms | 13.496ms |
| RSGI uvloop get 10KB (c128) | 2336920 | 233526 | 0.547ms | 0.842ms |
| RSGI uvloop echo 10KB (iter) (c128) | 839798 | 83961 | 1.523ms | 2.378ms |
| RSGI uvloop io 10ms (c960) | 842758 | 84300 | 11.381ms | 14.489ms |
| RSGI zuvloop get 10KB (c128) | 2419489 | 241760 | 0.528ms | 0.782ms |
| RSGI zuvloop echo 10KB (iter) (c128) | 877271 | 87689 | 1.458ms | 2.216ms |
| RSGI zuvloop io 10ms (c960) | 745675 | 74616 | 12.865ms | 18.73ms |


#### Free-threaded

![ASGI event loops (free-threaded)](./charts/asyncio_ft_rps.png)

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 1254817 | 125428 | 1.019ms | 1.607ms |
| ASGI asyncio echo 10KB (iter) (c128) | 678718 | 67856 | 1.885ms | 2.12ms |
| ASGI asyncio io 10ms (c960) | 876613 | 87709 | 10.941ms | 11.374ms |
| ASGI rloop get 10KB (c128) | 2275973 | 227466 | 0.562ms | 1.057ms |
| ASGI rloop echo 10KB (iter) (c128) | 1229262 | 122884 | 1.04ms | 1.864ms |
| ASGI rloop io 10ms (c960) | 872617 | 87292 | 10.993ms | 12.048ms |
| ASGI uvloop get 10KB (c128) | 2185598 | 218445 | 0.585ms | 1.13ms |
| ASGI uvloop echo 10KB (iter) (c128) | 1128553 | 112811 | 1.133ms | 1.777ms |
| ASGI uvloop io 10ms (c960) | 824804 | 82526 | 11.63ms | 13.52ms |
| ASGI zuvloop get 10KB (c128) | 2195926 | 219430 | 0.582ms | 0.963ms |
| ASGI zuvloop echo 10KB (iter) (c128) | 1060545 | 106023 | 1.206ms | 1.874ms |
| ASGI zuvloop io 10ms (c960) | 730946 | 73140 | 13.116ms | 14.939ms |
| RSGI asyncio get 10KB (c128) | 1850062 | 184956 | 0.691ms | 0.992ms |
| RSGI asyncio echo 10KB (iter) (c128) | 731883 | 73176 | 1.748ms | 2.396ms |
| RSGI asyncio io 10ms (c960) | 856583 | 85683 | 11.197ms | 11.622ms |
| RSGI rloop get 10KB (c128) | 2409315 | 240781 | 0.53ms | 0.823ms |
| RSGI rloop echo 10KB (iter) (c128) | 1065496 | 106519 | 1.2ms | 2.069ms |
| RSGI rloop io 10ms (c960) | 878413 | 87873 | 10.917ms | 12.121ms |
| RSGI uvloop get 10KB (c128) | 2385192 | 238361 | 0.536ms | 0.873ms |
| RSGI uvloop echo 10KB (iter) (c128) | 1092788 | 109241 | 1.17ms | 2.111ms |
| RSGI uvloop io 10ms (c960) | 822127 | 82248 | 11.663ms | 14.003ms |
| RSGI zuvloop get 10KB (c128) | 2399632 | 239813 | 0.532ms | 0.834ms |
| RSGI zuvloop echo 10KB (iter) (c128) | 1002817 | 100267 | 1.275ms | 2.146ms |
| RSGI zuvloop io 10ms (c960) | 729992 | 73042 | 13.135ms | 15.387ms |

