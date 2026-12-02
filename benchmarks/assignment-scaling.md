# Assignment scaling benchmark

Runs per configuration: 10. Raw observations: [assignment-scaling.csv](assignment-scaling.csv).

| Configuration | Program | Threads | Mean seconds | SD seconds | Occurrences |
| --- | --- | ---: | ---: | ---: | ---: |
| size-1x | reference | 1 | 0.000046 | 0.000009 | 7 |
| size-1x | parallel | 4 | 0.000236 | 0.000056 | 7 |
| size-1x | sequential-optimized | 1 | 0.000081 | 0.000012 | 7 |
| size-1x | sequential-hash | 1 | 0.000139 | 0.000026 | 7 |
| size-1x | parallel-optimized | 4 | 0.000087 | 0.000020 | 7 |
| size-1000x | reference | 1 | 0.010150 | 0.002602 | 7000 |
| size-1000x | parallel | 4 | 0.009533 | 0.001279 | 7000 |
| size-1000x | sequential-optimized | 1 | 0.004185 | 0.000213 | 7000 |
| size-1000x | sequential-hash | 1 | 0.004611 | 0.000502 | 7000 |
| size-1000x | parallel-optimized | 4 | 0.001209 | 0.000073 | 7000 |
| size-100000x | reference | 1 | 0.403910 | 0.011562 | 700000 |
| size-100000x | parallel | 4 | 0.432924 | 0.014712 | 700000 |
| size-100000x | sequential-optimized | 1 | 0.186720 | 0.008629 | 700000 |
| size-100000x | sequential-hash | 1 | 0.166430 | 0.010745 | 700000 |
| size-100000x | parallel-optimized | 4 | 0.046625 | 0.004674 | 700000 |
| size-200000x | reference | 1 | 0.802211 | 0.016670 | 1400000 |
| size-200000x | parallel | 4 | 0.845155 | 0.018150 | 1400000 |
| size-200000x | sequential-optimized | 1 | 0.374232 | 0.016907 | 1400000 |
| size-200000x | sequential-hash | 1 | 0.329623 | 0.018282 | 1400000 |
| size-200000x | parallel-optimized | 4 | 0.084641 | 0.005907 | 1400000 |
| threads-200000x | parallel | 1 | 0.870310 | 0.022520 | 1400000 |
| threads-200000x | parallel | 2 | 0.843530 | 0.018153 | 1400000 |
| threads-200000x | parallel | 4 | 0.841538 | 0.026336 | 1400000 |
| threads-200000x | parallel | 8 | 0.814082 | 0.006022 | 1400000 |
| threads-200000x | parallel-optimized | 1 | 0.182227 | 0.011522 | 1400000 |
| threads-200000x | parallel-optimized | 2 | 0.105464 | 0.005608 | 1400000 |
| threads-200000x | parallel-optimized | 4 | 0.082304 | 0.001741 | 1400000 |
| threads-200000x | parallel-optimized | 8 | 0.075383 | 0.009137 | 1400000 |
