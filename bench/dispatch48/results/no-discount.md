### Dispatch48

| Run | Passed | Seconds | Estimated API USD | USD per pass |
| --- | ---: | ---: | ---: | ---: |
| Solo | 1/1 | 127.496 | 1.154872 | 1.154872 |
| Sky | 1/1 | 109.613 | 0.5632751 | 0.56327510 |

**Savings** 0.5915969 USD (51.2262%)

| Run | Role | Model | Cached / input | Cache hit | Output | USD per 1M (input / cached / output) | Estimated API USD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Solo | parent | gpt-6.3-astra | 108191 / 121174 | 89.2857% | 4637 | 8 / 8 / 40 | 1.154872 |
| Sky | parent | gpt-6.3-astra | 58470 / 62490 | 93.567% | 1076 | 8 / 8 / 40 | 0.54296 |
| Sky | worker | command-code/deepseek/deepseek-v4.1-flash | 25344 / 39362 | 64.387% | 24018 | 0.15 / 0.15 / 0.6 | 0.0203151 |
