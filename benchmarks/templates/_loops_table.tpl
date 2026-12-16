| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
{{ for proto, pdata in _data.items(): }}
{{ for key, runs in pdata.items(): }}
{{ max_c, run = get_max_concurrency_run(runs) }}
| {{ =proto.upper() }} {{ =key }} (c{{ =max_c }}) | {{ =run["requests"]["total"] }} | {{ =run["requests"]["rps"] }} | {{ =fmt_ms(run["latency"]["avg"]) }} | {{ =fmt_ms(run["latency"]["p99"]) }} |
{{ pass }}
{{ pass }}
