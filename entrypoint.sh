#!/bin/sh
set -eu
umask 077

mkdir -p /etc/hidden
if [ ! -f /etc/hidden/.env ]; then
  cp /opt/hidden/.env /etc/hidden/.env
  chmod 600 /etc/hidden/.env
fi

set -a
. /etc/hidden/.env
set +a

cd "$INSTALL_SOURCE_CODE"

if [ "${1:-}" = "tls" ]; then
  shift
  exec python3 -m app.runtime.tls "$@"
fi

mkdir -p \
  "$INSTALL_CIPHERDIR" \
  "$INSTALL_MOUNTPOINT" \
  "$INSTALL_TLS"

python3 -m app.runtime.tls ensure

(
  while true; do
    sleep "$WATCHDOG_INTERVAL_SECONDS"
    cd "$INSTALL_SOURCE_CODE" && python3 -m app.runtime.watchdog \
      || echo "msg=watchdog_run_failed exit_code=$?" >&2
  done
) >> /proc/1/fd/1 2>> /proc/1/fd/2 &

exec uvicorn app.main:app \
  --host "$UVICORN_HOST" \
  --port "$UVICORN_PORT" \
  --workers 1 \
  --ssl-certfile "$INSTALL_TLS/current/cert.pem" \
  --ssl-keyfile "$INSTALL_TLS/current/key.pem"
