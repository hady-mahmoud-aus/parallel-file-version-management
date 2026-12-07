CC ?= cc
PYTHON ?= python3
CFLAGS ?= -O2
STRICT = -std=c11 -Wall -Wextra -Wpedantic -Werror
OPENMP ?= -fopenmp
CRYPTO_CFLAGS := $(shell pkg-config --cflags openssl)
CRYPTO_LIBS := $(shell pkg-config --libs openssl)
DIFF_CORE := $(filter-out src/diff/main.c src/diff/batch.c,$(wildcard src/diff/*.c))
DIFF_HDR := $(wildcard src/diff/*.h)
SYNC := src/sync/parsync.c
BIN ?= bin
OUT ?= results
.PHONY: all diff batch sync test test-diff test-sync test-gui sanitize test-sanitize race variants benchmark benchmark-full reproduce gui clean
all: diff batch sync
diff: $(BIN)/histdiff $(BIN)/histdiff_serial
batch: $(BIN)/histbatch $(BIN)/histbatch_serial
sync: $(BIN)/parsync $(BIN)/parsync-omp
$(BIN) build:
	mkdir -p $@
$(BIN)/histdiff: $(DIFF_CORE) src/diff/main.c $(DIFF_HDR) Makefile | $(BIN)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) $(OPENMP) -Isrc/diff $(filter %.c,$^) -o $@ $(LDFLAGS) $(LDLIBS)
$(BIN)/histdiff_serial: $(DIFF_CORE) src/diff/main.c $(DIFF_HDR) Makefile | $(BIN)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) -Isrc/diff $(filter %.c,$^) -o $@ $(LDFLAGS) $(LDLIBS)
$(BIN)/histbatch: $(DIFF_CORE) src/diff/batch.c $(DIFF_HDR) Makefile | $(BIN)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) $(OPENMP) -Isrc/diff $(filter %.c,$^) -o $@ $(LDFLAGS) $(LDLIBS)
$(BIN)/histbatch_serial: $(DIFF_CORE) src/diff/batch.c $(DIFF_HDR) Makefile | $(BIN)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) -Isrc/diff $(filter %.c,$^) -o $@ $(LDFLAGS) $(LDLIBS)
$(BIN)/parsync: $(SYNC) Makefile | $(BIN)
	$(CC) $(CPPFLAGS) $(CRYPTO_CFLAGS) $(CFLAGS) $(STRICT) $< -o $@ $(LDFLAGS) $(CRYPTO_LIBS)
$(BIN)/parsync-omp: $(SYNC) Makefile | $(BIN)
	$(CC) $(CPPFLAGS) $(CRYPTO_CFLAGS) $(CFLAGS) $(STRICT) $(OPENMP) $< -o $@ $(LDFLAGS) $(CRYPTO_LIBS)
test: test-diff test-sync
test-diff: diff batch
	$(PYTHON) -m tests.baseline check --candidate $(BIN)/histdiff_serial
	$(PYTHON) -m tests.baseline check --candidate $(BIN)/histdiff
	$(PYTHON) -m tests.test_diff $(BIN) $(DIFF_TEST_FLAGS)
test-sync: sync
	cd tests && $(PYTHON) test_parallel_sync.py $(abspath $(BIN))/parsync $(abspath $(BIN))/parsync-omp $(abspath $(OUT))/sync-test
test-gui: sync
	xvfb-run -a $(PYTHON) gui/test_gui.py $(OUT)/gui-test
sanitize:
	$(MAKE) BIN=build/sanitized all CFLAGS='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer' LDFLAGS='-no-pie'
test-sanitize: sanitize
	ASAN_OPTIONS=detect_leaks=1:halt_on_error=1:exitcode=66 UBSAN_OPTIONS=halt_on_error=1:exitcode=67 $(MAKE) BIN=build/sanitized CFLAGS='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer' LDFLAGS='-no-pie' test OUT=$(OUT)/sanitizer DIFF_TEST_FLAGS=--sanitizer
race: race-sync race-diff
.PHONY: race-sync race-diff test-variants
race-sync:
	cd tests && $(PYTHON) race_sync.py $(abspath $(OUT))/race-sync
race-diff:
	$(PYTHON) tests/race_diff.py $(abspath $(OUT))/race-diff
test-variants: variants
	@set -e; for v in content copy verify candidate; do (cd tests && OMP_NUM_THREADS=4 OMP_SCHEDULE=dynamic,1 $(PYTHON) test_sync.py $(abspath $(BIN))/parsync-$$v && OMP_NUM_THREADS=4 OMP_SCHEDULE=dynamic,1 $(PYTHON) test_parallel_sync.py $(abspath $(BIN))/parsync-$$v --stress); done
variants: sync | build
	cp $(SYNC) build/parsync.c
	cd build && $(PYTHON) ../benchmarks/build_ablations.py && $(PYTHON) ../benchmarks/build_candidate.py
	for variant in content copy verify candidate; do $(CC) $(CPPFLAGS) $(CRYPTO_CFLAGS) $(CFLAGS) $(STRICT) $(OPENMP) build/parsync-$$variant.c -o $(BIN)/parsync-$$variant $(LDFLAGS) $(CRYPTO_LIBS) || exit; done
benchmark: all variants
	$(PYTHON) -m benchmarks.benchmark $(OUT)/benchmark
benchmark-full: variants
	PYTHONPATH=tests $(PYTHON) benchmarks/sync_extended.py $(BIN)/parsync $(BIN)/parsync-omp $(OUT)/extended
	cd build && $(PYTHON) ../benchmarks/build_candidate_benchmark.py
	PYTHONPATH=tests $(PYTHON) benchmarks/_candidate_generated.py $(BIN)/parsync $(BIN)/parsync-omp $(OUT)/candidate
	$(PYTHON) benchmarks/analyze_sync.py $(OUT)/extended $(OUT)/candidate $(OUT)/analysis
reproduce: test audit-history benchmark-full
gui: sync
	$(PYTHON) gui/sync_gui.py
clean:
	rm -rf bin build benchmarks/_candidate_generated.py

.PHONY: audit-history reference-build benchmark-reference
audit-history:
	$(PYTHON) benchmarks/analyze_sync.py reproduce/evidence/sync-extended.zip reproduce/evidence/sync-candidate.zip $(OUT)/historical-audit
reference-build: | build
	mkdir -p build/reference
	tar -xzf reproduce/historical-source.tar.gz -C build/reference official
	$(MAKE) -C build/reference/official CC="$(CC)" CFLAGS="$(CFLAGS)" all
benchmark-reference: all variants reference-build
	$(PYTHON) -m benchmarks.benchmark $(OUT)/reference-comparison --reference build/reference/official
