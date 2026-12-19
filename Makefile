.PHONY: install start stop tls uninstall audit

-include .env

FORCE ?= 0
TLS_CERT ?=
TLS_KEY ?=

VOLUME_SECRETS_ROOT := $(patsubst %/,%,$(dir $(VOLUME_SECRETS)))
INSTALL_SECRETS_ROOT := $(patsubst %/,%,$(dir $(INSTALL_SECRETS)))

TLS_IMPORT_DIR := /run/tls-import

# Literal comma for use inside function arguments.
, := ,

# Checks that TLS_CERT and TLS_KEY are either both set or both empty,
# and that both point to existing files.
define tls_check_args
	@if [ -n "$(TLS_CERT)$(TLS_KEY)" ]; then \
		if [ -z "$(TLS_CERT)" ] || [ -z "$(TLS_KEY)" ]; then \
			echo "error: TLS_CERT and TLS_KEY must be set together." >&2; \
			exit 1; \
		fi; \
		for file in "$(TLS_CERT)" "$(TLS_KEY)"; do \
			if [ ! -f "$$file" ]; then \
				echo "error: $$file is not a file." >&2; \
				exit 1; \
			fi; \
		done; \
	fi
endef

# Bind-mounts the provided certificate and key into the one-off
# container. Symbolic links in the provided paths are resolved on
# the host.
define tls_file_mounts
	$(if $(TLS_CERT),--mount type=bind$(,)source="$$(realpath "$(TLS_CERT)")"$(,)target=$(TLS_IMPORT_DIR)/cert.pem$(,)readonly) \
	$(if $(TLS_KEY),--mount type=bind$(,)source="$$(realpath "$(TLS_KEY)")"$(,)target=$(TLS_IMPORT_DIR)/key.pem$(,)readonly)
endef

# Validates the provided pair with the same import checks, writing
# only to a throwaway tmpfs so the hidden-tls volume is not touched.
define tls_validate
	docker run --rm \
	--mount type=tmpfs,destination=$(INSTALL_TLS) \
	$(tls_file_mounts) \
	hidden-s3 tls import \
	$(TLS_IMPORT_DIR)/cert.pem $(TLS_IMPORT_DIR)/key.pem
endef

# Verifies the current bundle on hidden-tls without changing it.
define tls_ensure
	docker run --rm \
	-v hidden-tls:$(INSTALL_TLS):ro \
	hidden-s3 tls ensure
endef

# Runs a TLS command against the hidden-tls volume. With TLS_CERT and
# TLS_KEY set, imports that pair; otherwise runs the command in $(1).
define tls_run
	docker run --rm \
	-v hidden-tls:$(INSTALL_TLS) \
	$(tls_file_mounts) \
	hidden-s3 tls \
	$(if $(TLS_CERT),import $(TLS_IMPORT_DIR)/cert.pem $(TLS_IMPORT_DIR)/key.pem,$(1))
endef

# NOTE (ADR-02): Application runs inside a Docker container.
# 1. Packages all dependencies and runtime environment, ensuring
#    consistent behavior across different hosts.
# 2. Isolates encryption runtime and secret handling from the host,
#    reducing the risk of accidental exposure or interference.
# 3. Keeps the decrypted filesystem mountpoint internal to the container
#    by default, limiting direct host access.

# NOTE (ADR-07): Cipherdir uses a Docker volume; secrets use a bind mount.
# 1. The secrets location allows the encrypted passphrase to be removed
#    at runtime; its absence is detected by the watchdog, which triggers
#    automatic unmount of the gocryptfs mountpoint.
# 2. The cipherdir volume keeps encrypted data portable, enabling backup,
#    migration between instances, and emergency recovery using gocryptfs
#    without the application.
# 3. The parent directory /mnt/hidden is bind-mounted with rslave
#    propagation, so unmounting the media on the host is visible
#    inside the container.

install:
	$(tls_check_args)

	@if [ "$(FORCE)" = "1" ]; then \
		sudo mkdir -p "$(VOLUME_SECRETS)"; \
	elif ! mountpoint -q "$(VOLUME_SECRETS)" 2>/dev/null; then \
		echo "error: VOLUME_SECRETS is missing or not a mountpoint." >&2; \
		echo "Connect removable media at that path, then retry." >&2; \
		echo "To skip this check: make install FORCE=1" >&2; \
		exit 1; \
	fi

	@sudo mountpoint -q "$(VOLUME_SECRETS_ROOT)" || sudo mount --rbind "$(VOLUME_SECRETS_ROOT)" "$(VOLUME_SECRETS_ROOT)"
	@sudo mount --make-shared "$(VOLUME_SECRETS_ROOT)"

	docker build -t hidden-s3 .

	@set -e; \
	tls_action=; \
	if [ -n "$(TLS_CERT)" ]; then \
		$(tls_validate); \
		tls_action=import; \
	else \
		set +e; \
		$(tls_ensure); \
		tls_rc=$$?; \
		set -e; \
		if [ $$tls_rc -eq 0 ]; then \
			tls_action=; \
		elif [ $$tls_rc -eq 2 ]; then \
			if [ "$(FORCE)" != "1" ]; then \
				echo "error: TLS certificate bundle is missing on hidden-tls." >&2; \
				echo "Provide TLS_CERT and TLS_KEY, or retry with FORCE=1 to generate a self-signed certificate." >&2; \
				exit 1; \
			fi; \
			tls_action=generate; \
		else \
			exit $$tls_rc; \
		fi; \
	fi; \
	if ! out=$$(docker rm -f hidden-s3 2>&1); then \
		echo "$$out" | grep -qi 'No such container' || { \
			echo "$$out" >&2; \
			exit 1; \
		}; \
	fi; \
	if [ "$$tls_action" = import ]; then \
		$(tls_run); \
	elif [ "$$tls_action" = generate ]; then \
		$(call tls_run,generate); \
	fi

	docker run -dit \
	--init \
	--restart unless-stopped \
	--cap-add SYS_ADMIN \
	--device /dev/fuse \
	--security-opt apparmor:unconfined \
	-p $(UVICORN_PORT):$(UVICORN_PORT) \
	-p $(VERSITY_PORT):$(VERSITY_PORT) \
	-p $(VERSITY_WEBGUI_PORT):$(VERSITY_WEBGUI_PORT) \
	-v hidden-cipherdir:$(INSTALL_CIPHERDIR) \
	-v hidden-tls:$(INSTALL_TLS) \
	--mount type=bind,source=$(VOLUME_SECRETS_ROOT),target=$(INSTALL_SECRETS_ROOT),bind-propagation=rslave \
	--name hidden-s3 \
	hidden-s3

uninstall:
	docker rm -f hidden-s3

start:
	docker start hidden-s3

stop:
	docker stop hidden-s3

tls:
	$(tls_check_args)

	@if ! docker info >/dev/null 2>&1; then \
		echo "error: cannot query Docker." >&2; \
		exit 1; \
	fi
	@if ! status=$$(docker container inspect -f '{{.State.Status}}' hidden-s3 2>&1); then \
		echo "$$status" | grep -qi 'No such container' || { \
			echo "$$status" >&2; \
			exit 1; \
		}; \
	else \
		case "$$status" in \
			running|paused|restarting) \
				echo "error: hidden-s3 is $$status. Stop it first: make stop" >&2; \
				exit 1; \
				;; \
		esac; \
	fi
	@if ! docker image inspect hidden-s3 >/dev/null 2>&1; then \
		echo "error: image hidden-s3 is missing. Run make install first." >&2; \
		exit 1; \
	fi

	$(call tls_run,generate)

	@echo "TLS certificate updated. Start the container: make start"

audit:
	docker exec hidden-s3 pip install bandit
	docker exec hidden-s3 bandit -r /opt/hidden/app

	docker exec hidden-s3 pip install semgrep
	docker exec hidden-s3 semgrep scan --config p/python --config p/security-audit /opt/hidden/app

	docker exec hidden-s3 pip install pip-audit
	docker exec hidden-s3 pip-audit -r /opt/hidden/requirements.txt
