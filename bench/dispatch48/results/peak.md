### Dispatch48

| Run | Passed | Seconds | Estimated API USD | USD per pass |
| --- | ---: | ---: | ---: | ---: |
| Solo | 1/1 | 127.496 | 0.3326204 | 0.3326204 |
| Sky | 1/1 | 109.613 | 0.131767064 | 0.131767064 |

**Savings** 0.200853336 USD (60.3852%)

| Run | Role | Model | Cached / input | Cache hit | Output | USD per 1M (input / cached / output) | Estimated API USD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Solo | parent | gpt-6.3-astra | 108191 / 121174 | 89.2857% | 4637 | 8 / 0.4 / 40 | 0.3326204 |
| Sky | parent | gpt-6.3-astra | 58470 / 62490 | 93.567% | 1076 | 8 / 0.4 / 40 | 0.098588 |
| Sky | worker | command-code/deepseek/deepseek-v4.1-flash | 25344 / 39362 | 64.387% | 24018 | 0.3 / 0.006 / 1.2 | 0.033179064 |
