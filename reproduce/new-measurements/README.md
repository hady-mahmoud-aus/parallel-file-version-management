# New same-host rebenchmark

`make benchmark-reference` executed on the cleaned source and the archived pre-cleanup source rebuilt on the same host, GCC 14.2.0 strict C11 -O2. The `rebuilt-reference` rows are **new** reference measurements, not historical paper measurements. `environment.json` records CPU quota/affinity, storage, exact executable and source hashes, fixed seeds, OpenMP settings and workload hashes. `samples.csv` contains 138 warmups and 690 measured samples (46 configurations; 3/15 each); all 828 runs passed independent exact checks. `summary.csv` contains medians, IQRs and speedups versus the same source revision's serial baseline.

Selected new medians (ms):

| Workload / mode | Rebuilt original | Cleaned | Current serial speedup |
|---|---:|---:|---:|
| Task-positive diff serial | 9.206 | 8.996 | 1.00x |
| Task-positive diff intra-4 | 10.582 | 10.476 | 0.86x |
| 16-pair batch dynamic-4 | 18.032 | 18.798 | 2.03x |
| 64-file changed sync serial | 76.866 | 67.582 | 1.00x |
| 64-file changed sync dynamic-4 | 48.341 | 49.529 | 1.36x |
| 128-file skewed sync dynamic-4 | 54.443 | 55.261 | 1.41x |
| 128-file skewed sync static-4 | 51.323 | 56.320 | 1.38x |

All source versions and workloads are measured within one campaign; the static skewed sync median was 9.7% slower than the rebuilt original, and dynamic batch was 4.2% slower. Differences are descriptive, not evidence of statistical significance or a performance improvement. The cleaned sync modes have identical preprocessed source to the old modes; timing noise, startup and filesystem variation remain. No historical speedup claim is transferred. Small new workloads and CLI wall timing are not substitutes for the historical M3 core or full M4/M5/M6/M7 campaigns. The candidate remains research-only.
