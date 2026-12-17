#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=nightly-2025-06-24
export CARGO_TARGET_DIR="$PWD/target/sip-coverage"
export RUST_TEST_THREADS=1
mkdir -p build/coverage
eval "$(cargo llvm-cov show-env --branch --export-prefix)"
cargo llvm-cov clean --workspace
cargo test --locked --workspace --release --all-targets
cargo build --locked --workspace --release
for name in registration calls outgoing; do
    python3 -u "tests/test_sip_$name.py" "$CARGO_TARGET_DIR/release/librptadv_sip_adapter.so"
done
python3 ci/export_rust_coverage.py cargo llvm-cov report --release \
    --ignore-filename-regex '(/tests[/.]|_tests\.rs$|/fixture\.rs$|/build\.rs$)' \
    --json --output-path build/coverage/rust.json
python3 ci/strict_rust_coverage.py build/coverage/rust.json
