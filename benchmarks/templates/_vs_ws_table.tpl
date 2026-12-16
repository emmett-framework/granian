| Clients | Server | Receive throughput | Combined throughput |
| --- | --- | --- | --- |
{{ _skeys = list(_data.keys()) }}
{{ for concur in [16, 32, 64]: }}
{{ for key in _skeys: }}
{{ run = _data[key][str(concur)] }}
{{ if run["throughput"]["sum"]: }}
| {{ =concur }} | {{ =key }} | {{ =round(run["throughput"]["recv"]) }} | {{ =round(run["throughput"]["sum"]) }} |
{{ else: }}
| {{ =concur }} | {{ =key }} | N/A | N/A |
{{ pass }}
{{ pass }}
{{ pass }}
