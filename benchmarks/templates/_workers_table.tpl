| Interface | Workers | Concurrency | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
{{ for interface in ["asgi", "rsgi", "wsgi"]: }}
{{ for run in _data[interface].values(): }}
{{ res = run["res"][str(run["c"])] }}
| {{ =interface.upper() }} | {{ =run["p"] }} | {{ =run["c"] }} | {{ =res["requests"]["total"] }} | {{ =res["requests"]["rps"] }} | {{ =fmt_ms(res["latency"]["avg"]) }} | {{ =fmt_ms(res["latency"]["p99"]) }} |
{{ pass }}
{{ pass }}
