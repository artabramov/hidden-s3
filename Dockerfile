FROM python:3.12-slim
WORKDIR /opt/hidden

# NOTE (ADR-03): gocryptfs is used for filesystem-level encryption.
# The choice is driven by the storage architecture and deployment goals:
# 1. Encryption must cover all persistent S3 data and IAM state without
#    depending on encryption provided by the S3 layer or application.
#    Filesystem-level encryption provides a single protection boundary
#    below VersityGW and keeps encryption independent of S3 semantics.
# 2. Block-level encryption (LUKS, dm-crypt) was rejected because it
#    requires host-level setup or a privileged container, which breaks
#    the goal of running the application as a self-contained container.
# 3. A userspace FUSE filesystem allows encryption to remain inside the
#    container while exposing a regular POSIX filesystem to VersityGW.
#    gocryptfs is chosen over EncFS due to known security concerns and
#    over CryFS due to its higher complexity and performance overhead.
# 4. Accepted trade-off: gocryptfs does not hide all filesystem metadata
#    from access to the cipherdir. Approximate file sizes, timestamps,
#    file counts, and aspects of the directory structure may remain
#    observable, while file contents and plaintext names are encrypted.

RUN apt-get update \
 && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends gocryptfs fuse3 \
 && rm -rf /var/lib/apt/lists/*

# SHA-256 checksums of VersityGW 1.8.0 packages from the GitHub release.
ARG VERSITYGW_SHA256_AMD64=75fbd1d2f6b640e5d7cb7ac596286de02972ece0ca7dae2c74f66ade914fcc9f
ARG VERSITYGW_SHA256_ARM64=06fcdf9ef14c0f7f8b000e17bd5409903f79eb602f6105ec4eb7d725c1ac3b4b

RUN set -e; \
    ARCH="$(dpkg --print-architecture)"; \
    case "${ARCH}" in \
        amd64) VERSITYGW_SHA256="${VERSITYGW_SHA256_AMD64}" ;; \
        arm64) VERSITYGW_SHA256="${VERSITYGW_SHA256_ARM64}" ;; \
        *) echo "error: Unsupported architecture: ${ARCH}" >&2; exit 1 ;; \
    esac; \
    apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && curl -fsSL \
        "https://github.com/versity/versitygw/releases/download/v1.8.0/versitygw_1.8.0_linux_${ARCH}.deb" \
        -o /tmp/versitygw.deb \
    && echo "${VERSITYGW_SHA256} /tmp/versitygw.deb" | sha256sum -c - \
    && apt-get install -y --no-install-recommends /tmp/versitygw.deb \
    && rm -f /tmp/versitygw.deb \
    && rm -rf /var/lib/apt/lists/*

COPY . .
RUN chmod +x entrypoint.sh \
    && python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt

ENTRYPOINT ["./entrypoint.sh"]
