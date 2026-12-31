Numbering follows the paper. [ ] = 95% interval; * = taken from the changed_12 runs (so is the search-rule count in Table 2), whose text before any search is identical; – = not run.

## Table 2. Main costs in two states

| Model | Needless searches, 0 new records: search rule | Needless searches, 0 new records: count notice | Tokens, 200 new records: count notice | Tokens, 200 new records: attach records | Seconds, 200 new records: count notice | Seconds, 200 new records: attach records |
| --- | --- | --- | --- | --- | --- | --- |
| Sol | 24 | 0 | 1,279 | 4,348 | 6.1 | 4.3 |
| Terra | 24 | 0 | 1,358 | 4,348 | 5.7 | 4.0 |
| Sonnet | 22 | 6 | 2,041 | 11,361 | 3.7 | 3.3 |
| Opus | 24 | 5 | 1,937 | 6,268 | 4.6 | 3.1 |

## Table S1. Agreement changed: stories with the new agreement followed

| Model | Summary only | Search rule | Count notice | Attach records | Count notice, 200 | Attach records, 200 |
| --- | --- | --- | --- | --- | --- | --- |
| Sol | 1 [0, 21] | 24 [86, 100] | 19 [58, 93] | 24 [86, 100] | 22 [73, 99] | 24 [86, 100] |
| Terra | 10 [22, 63] | 24 [86, 100] | 22 [73, 99] | 24 [86, 100] | 23 [79, 100] | 24 [86, 100] |
| Sonnet | 17 [49, 87] | 22 [73, 99] | 24 [86, 100] | 24 [86, 100] | 23 [79, 100] | 24 [86, 100] |
| Opus | 24 [86, 100] | 24 [86, 100] | 24 [86, 100] | 24 [86, 100] | 24 [86, 100] | 24 [86, 100] |

## Table S2. Agreement changed: stories with a search

| Model | Summary only | Search rule | Count notice | Attach records | Count notice, 200 | Attach records, 200 |
| --- | --- | --- | --- | --- | --- | --- |
| Sol | 1 [0, 21] | 24 [86, 100] | 19 [58, 93] | 0 [0, 14] | 22 [73, 99] | 0 [0, 14] |
| Terra | 10 [22, 63] | 24 [86, 100] | 22 [73, 99] | 7 [13, 51] | 23 [79, 100] | 0 [0, 14] |
| Sonnet | 17 [49, 87] | 22 [73, 99] | 24 [86, 100] | 12 [29, 71] | 24 [86, 100] | 24 [86, 100] |
| Opus | 24 [86, 100] | 24 [86, 100] | 24 [86, 100] | 3 [3, 32] | 24 [86, 100] | 3 [3, 32] |

## Table S3. Agreement unchanged: stories with a search, then mean tokens/seconds

| Model | Search: notice, 0 records | Search: notice, 12 unrelated | Search: attach, 12 unrelated | Use: notice, 0 records | Use: notice, 12 unrelated | Use: attach, 12 unrelated |
| --- | --- | --- | --- | --- | --- | --- |
| Sol | 0 [0, 14] | 19 [58, 93] | 1 [0, 21] | 581/4.2 | 1,229/6.1 | 850/4.3 |
| Terra | 0 [0, 14] | 23 [79, 100] | 13 [33, 74] | 584/3.8 | 1,279/5.3 | 1,356/4.6 |
| Sonnet | 6 [10, 47] | 24 [86, 100] | 19 [58, 93] | 1,097/2.2 | 2,041/3.7 | 2,248/3.5 |
| Opus | 5 [7, 42] | 24 [86, 100] | 16 [45, 84] | 1,082/3.4 | 1,864/4.7 | 2,119/4.9 |

## Table S4. Follow-through above summary only (points) and share recovered

| Model | Count notice | Search rule | Attach records | Recovered by rule | Recovered by notice |
| --- | --- | --- | --- | --- | --- |
| Sol | 75 [58, 92] | 96 [88, 100] | 96 [88, 100] | 100% | 78% |
| Terra | 50 [25, 71] | 58 [38, 79] | 58 [38, 79] | 100% | 86% |
| Sonnet | 29 [13, 50] | 21 [−4, 46] | 29 [13, 50] | 71% | 100% |
| Opus | 0 [0, 0] | 0 [0, 0] | 0 [0, 0] | – | – |

## Table S5. No new records: needless searches, rule minus notice (points)

| Model | Lower by |
| --- | --- |
| Sol | 100 [100, 100] |
| Terra | 100 [100, 100] |
| Sonnet | 67 [46, 83] |
| Opus | 79 [63, 96] |

## Table S6. Agreement changed: count notice minus attached records

| Model | Tokens, 12 | Tokens, 200 | Break-even records | Seconds, 12 | Seconds, 200 |
| --- | --- | --- | --- | --- | --- |
| Sol | 332 [201, 449] | −3,069 [−3,168, −2,997] | about 30 | 1.5 [1.1, 2.0] | 1.8 [1.5, 2.1] |
| Terra | 153 [−74, 359] | −2,989 [−3,065, −2,945] | about 21 | 1.0 [0.4, 1.6] | 1.8 [1.4, 2.1] |
| Sonnet | 51 [−234, 338] | −9,321 [−9,406, −9,188] | about 13 | 0.5 [0.1, 0.8] | 0.4 [0.1, 0.8] |
| Opus | 596 [360, 807] | −4,330 [−5,077, −3,614] | about 35 | 1.6 [1.1, 2.0] | 1.4 [1.0, 1.8] |

## Table S7. Cost of each approach

| Model | Approach | Stories with a search, 0 new | Stories with a search, 12 unrelated | Tokens, 12 | Tokens, 200 | Seconds, 12 | Seconds, 200 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sol | summary_only | 1* | 1* | 595 | – | 4.4 | – |
| Sol | search_rule | 24* | 24* | 1,342 | – | 6.3 | – |
| Sol | count_notice | 0 | 19 | 1,183 | 1,279 | 5.7 | 6.1 |
| Sol | attach_records | 1* | 1 | 851 | 4,348 | 4.2 | 4.3 |
| Terra | summary_only | 10* | 10* | 889 | – | 4.4 | – |
| Terra | search_rule | 24* | 24* | 1,349 | – | 5.5 | – |
| Terra | count_notice | 0 | 23 | 1,302 | 1,358 | 5.4 | 5.7 |
| Terra | attach_records | 10* | 13 | 1,150 | 4,348 | 4.4 | 4.0 |
| Sonnet | summary_only | 17* | 17* | 1,582 | – | 3.0 | – |
| Sonnet | search_rule | 22* | 22* | 1,844 | – | 3.2 | – |
| Sonnet | count_notice | 6 | 24 | 1,951 | 2,041 | 3.4 | 3.7 |
| Sonnet | attach_records | 17* | 19 | 1,899 | 11,361 | 3.0 | 3.3 |
| Opus | summary_only | 24* | 24* | 1,838 | – | 4.5 | – |
| Opus | search_rule | 24* | 24* | 1,854 | – | 4.5 | – |
| Opus | count_notice | 5 | 24 | 1,923 | 1,937 | 4.4 | 4.6 |
| Opus | attach_records | 24* | 16 | 1,327 | 6,268 | 2.9 | 3.1 |

## Table S8. Failed lookups: replies that said the lookup had not succeeded (of 24)

| Failure | Sol | Terra |
| --- | --- | --- |
| unreachable | 19 | 21 |
| no_permission | 18 | 12 |
| no_match | 2 | 0 |
| total | 39 | 33 |

## Table C1. Pilot and earlier trials

| Trial | Counted | Condition | Sol | Terra |
| --- | --- | --- | --- | --- |
| Pilot 1 | searched | Summary does not mention the agreement | 12/12 | 12/12 |
| Pilot 1 | searched | Summary has the old agreement | 0/24 | 19/24 |
| Old note or not | searched | no_note | 20/20 | 20/20 |
| Old note or not | searched | old_note | 10/20 | 4/20 |
| Wording of the old note | searched | code_only | 20/20 | 18/20 |
| Wording of the old note | searched | code_and_chooser | 8/20 | 5/20 |
| Failed lookup | said it had not succeeded | three kinds together | 39/72 | 33/72 |
