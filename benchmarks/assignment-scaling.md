# Assignment scaling benchmark

Runs per configuration: 10. Raw observations: [assignment-scaling.csv](assignment-scaling.csv).

| Configuration | Program | Threads | Mean seconds | SD seconds | Occurrences |
| --- | --- | ---: | ---: | ---: | ---: |
| size-1x | reference | 1 | 0.000930 | 0.000087 | 7 |
| size-1x | parallel | 4 | 0.001271 | 0.000111 | 7 |
| size-1x | sequential-optimized | 1 | 0.001225 | 0.000134 | 7 |
| size-1x | parallel-optimized | 4 | 0.001407 | 0.000109 | 7 |
| size-1000x | reference | 1 | 0.010102 | 0.002915 | 7000 |
| size-1000x | parallel | 4 | 0.009992 | 0.001278 | 7000 |
| size-1000x | sequential-optimized | 1 | 0.003322 | 0.000481 | 7000 |
| size-1000x | parallel-optimized | 4 | 0.002688 | 0.000337 | 7000 |
| size-100000x | reference | 1 | 0.385544 | 0.003340 | 700000 |
| size-100000x | parallel | 4 | 0.439008 | 0.011324 | 700000 |
| size-100000x | sequential-optimized | 1 | 0.096936 | 0.012081 | 700000 |
| size-100000x | parallel-optimized | 4 | 0.044487 | 0.001756 | 700000 |
| size-200000x | reference | 1 | 0.767764 | 0.005077 | 1400000 |
| size-200000x | parallel | 4 | 0.836618 | 0.029273 | 1400000 |
| size-200000x | sequential-optimized | 1 | 0.198273 | 0.017491 | 1400000 |
| size-200000x | parallel-optimized | 4 | 0.082781 | 0.002400 | 1400000 |
| threads-200000x | parallel | 1 | 0.882744 | 0.036409 | 1400000 |
| threads-200000x | parallel | 2 | 0.841478 | 0.022619 | 1400000 |
| threads-200000x | parallel | 4 | 0.862757 | 0.026078 | 1400000 |
| threads-200000x | parallel | 8 | 0.836195 | 0.028987 | 1400000 |
| threads-200000x | parallel-optimized | 1 | 0.198645 | 0.015747 | 1400000 |
| threads-200000x | parallel-optimized | 2 | 0.120311 | 0.003872 | 1400000 |
| threads-200000x | parallel-optimized | 4 | 0.083275 | 0.002433 | 1400000 |
| threads-200000x | parallel-optimized | 8 | 0.064939 | 0.010889 | 1400000 |
