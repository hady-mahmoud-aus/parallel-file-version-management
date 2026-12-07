# Parallelization Granularity in File Version Management: From Histogram Diff to Directory Synchronization

This repository accompanies the research paper *Parallelization Granularity in File Version Management: From Histogram Diff to Directory Synchronization*.

The project investigates the effect of parallelization granularity on file version management through three approaches:

- Intra-file parallelization using recursive OpenMP tasks in Histogram Diff.
- Inter-file parallelization of independent file comparisons.
- Parallel directory synchronization using concurrent content comparison, copying and verification.

The implementations are written in C11 and OpenMP, with matched serial baselines and a Python/Tkinter graphical interface.

## Repository Structure

| Directory | Description |
|---|---|
| `src/` | Serial and parallel implementations |
| `gui/` | Desktop application |
| `tests/` | Correctness fixtures and validation suites |
| `benchmarks/` | Experimental drivers, ablations and analysis |
| `reproduce/` | Historical source revisions, experimental evidence and reproducibility instructions |

## Requirements

- Linux or a compatible POSIX environment
- C11 compiler with OpenMP support
- GNU Make
- Python 3.9+
- OpenSSL development libraries and pkg-config
- Git 2.47.3 for exact correctness comparisons
- Tkinter and Xvfb for GUI execution and testing
- LLVM/libomp/Archer 18.1.8 for controlled race testing

## Build and Execution

Build the serial and parallel implementations:

```bash
make
```

Launch the graphical interface:

```bash
make gui
```

Directory synchronization operates in preview mode by default. Applying a synchronization plan may remove destination-only files.

## Validation

```bash
make test
make test-sanitize
make test-variants
make test-gui
make race
```

Validation covers exact Git-compatible diff output within the supported scope, OpenMP task execution, batch determinism, directory synchronization equivalence, memory safety and controlled race detection.

## Experimental Reproduction

```bash
make benchmark
make benchmark-reference
make benchmark-full
make audit-history
```

The complete reproduction workflow can be initiated using:

```bash
make reproduce
```

Experimental methodology, workload specifications, historical source revisions, raw measurements and evidence provenance are documented in [`reproduce/README.md`](reproduce/README.md).

Historical measurements and post-refactoring measurements are maintained separately. Historical intra-file, serial synchronization and non-CI inter-file performance results remain report-derived where original raw measurements are unavailable.

## License

This project is distributed under the MIT License. See [`LICENSE`](LICENSE) for details.