.DEFAULT_GOAL := all
CARGO_TARGET_DIR ?= $(CURDIR)/target
MULTIARCH := $(shell dpkg-architecture -qDEB_HOST_MULTIARCH)
export CARGO_TARGET_DIR
export RUSTFLAGS ?= -Dwarnings
export RUST_TEST_THREADS := 1
export PYTHONDONTWRITEBYTECODE := 1

ifneq ($(RPTADV_SOFIA_PREFIX),)
export LIBRARY_PATH := $(RPTADV_SOFIA_PREFIX)/lib:$(RPTADV_SOFIA_PREFIX)/lib/$(MULTIARCH):$(LIBRARY_PATH)
export LD_LIBRARY_PATH := $(RPTADV_SOFIA_PREFIX)/lib:$(RPTADV_SOFIA_PREFIX)/lib/$(MULTIARCH):$(LD_LIBRARY_PATH)
endif

.PHONY: all test unit wire lint static-analysis docs quality install
all:
	cargo build --locked --release --workspace

unit:
	cargo test --locked --workspace --all-targets

wire: all
	@set -e; for name in registration calls outgoing; do \
		python3 -u tests/test_sip_$$name.py "$(CARGO_TARGET_DIR)/release/librptadv_sip_adapter.so"; \
	done

test: unit wire

lint:
	cargo fmt --all -- --check
	ruff check tests
	ruff format --check tests

static-analysis:
	cargo clippy --locked --workspace --all-targets -- -D warnings

docs:
	cargo doc --locked --workspace --no-deps

quality: lint static-analysis docs

install: all
	install -D -m 0755 "$(CARGO_TARGET_DIR)/release/librptadv_sip_adapter.so" "$(DESTDIR)/usr/lib/$(MULTIARCH)/librptadv_sip_adapter.so.2"
	ln -s librptadv_sip_adapter.so.2 "$(DESTDIR)/usr/lib/$(MULTIARCH)/librptadv_sip_adapter.so"
	install -D -m 0644 rust/sip-adapter/include/rptadv_sip_adapter.h "$(DESTDIR)/usr/include/rptadv-sip-adapter/rptadv_sip_adapter.h"
