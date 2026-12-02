# All paired test fixtures

30 runs per program and fixture.

Raw observations: [results.csv](results.csv).

| Fixture pair | Program | Threads | Mean seconds | SD seconds | Reference count | Status |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| arquivo1 / arquivo2-0 | reference | 1 | 0.001128 | 0.000180 | 7 | PASS |
| arquivo1 / arquivo2-0 | parallel | 4 | 0.001620 | 0.000241 | 7 | PASS |
| arquivo1 / arquivo2-0 | sequential-optimized | 1 | 0.001144 | 0.000200 | 7 | PASS |
| arquivo1 / arquivo2-0 | sequential-hash | 1 | 0.001142 | 0.000170 | 7 | PASS |
| arquivo1 / arquivo2-0 | parallel-optimized | 4 | 0.001317 | 0.000176 | 7 | PASS |
| arquivo1-grp-t1 / arquivo2-grp-t1 | reference | 1 | 0.001115 | 0.000161 | 1 | PASS |
| arquivo1-grp-t1 / arquivo2-grp-t1 | parallel | 4 | 0.001555 | 0.000173 | 1 | PASS |
| arquivo1-grp-t1 / arquivo2-grp-t1 | sequential-optimized | 1 | 0.001117 | 0.000138 | 1 | PASS |
| arquivo1-grp-t1 / arquivo2-grp-t1 | sequential-hash | 1 | 0.001132 | 0.000123 | 1 | PASS |
| arquivo1-grp-t1 / arquivo2-grp-t1 | parallel-optimized | 4 | 0.001278 | 0.000133 | 1 | PASS |
| arquivo1-t1 / arquivo2-t1 | reference | 1 | 0.001159 | 0.000146 | 15 | PASS |
| arquivo1-t1 / arquivo2-t1 | parallel | 4 | 0.001584 | 0.000187 | 15 | PASS |
| arquivo1-t1 / arquivo2-t1 | sequential-optimized | 1 | 0.001116 | 0.000144 | 15 | PASS |
| arquivo1-t1 / arquivo2-t1 | sequential-hash | 1 | 0.001211 | 0.000211 | 15 | PASS |
| arquivo1-t1 / arquivo2-t1 | parallel-optimized | 4 | 0.001312 | 0.000171 | 15 | PASS |
| arquivo1-t2 / arquivo2-t2 | reference | 1 | 0.001294 | 0.000233 | 23 | PASS |
| arquivo1-t2 / arquivo2-t2 | parallel | 4 | 0.001837 | 0.000319 | 23 | PASS |
| arquivo1-t2 / arquivo2-t2 | sequential-optimized | 1 | 0.001221 | 0.000179 | 23 | PASS |
| arquivo1-t2 / arquivo2-t2 | sequential-hash | 1 | 0.001306 | 0.000228 | 23 | PASS |
| arquivo1-t2 / arquivo2-t2 | parallel-optimized | 4 | 0.001414 | 0.000200 | 23 | PASS |
| arquivo1-t2-extended / arquivo2-t2-extended | reference | 1 | 0.033634 | 0.004764 | 0 | PASS |
| arquivo1-t2-extended / arquivo2-t2-extended | parallel | 4 | 0.026106 | 0.003193 | 0 | PASS |
| arquivo1-t2-extended / arquivo2-t2-extended | sequential-optimized | 1 | 0.015987 | 0.003938 | 0 | PASS |
| arquivo1-t2-extended / arquivo2-t2-extended | sequential-hash | 1 | 0.015021 | 0.003563 | 0 | PASS |
| arquivo1-t2-extended / arquivo2-t2-extended | parallel-optimized | 4 | 0.004501 | 0.000516 | 0 | PASS |
| arquivo1b / arquivo2b | reference | 1 | 0.001153 | 0.000128 | 3 | PASS |
| arquivo1b / arquivo2b | parallel | 4 | 0.001728 | 0.000242 | 3 | PASS |
| arquivo1b / arquivo2b | sequential-optimized | 1 | 0.001151 | 0.000156 | 3 | PASS |
| arquivo1b / arquivo2b | sequential-hash | 1 | 0.001181 | 0.000159 | 3 | PASS |
| arquivo1b / arquivo2b | parallel-optimized | 4 | 0.001328 | 0.000208 | 3 | PASS |

Count mismatches: 0.
