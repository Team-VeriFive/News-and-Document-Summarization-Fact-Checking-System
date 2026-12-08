#!/bin/sh
set -eu
: "${PORT:=8080}"
: "${COLAB_URL:?Set COLAB_URL to the HTTPS ngrok URL printed by Colab}"
case "$COLAB_URL" in
  https://*) COLAB_HOST=${COLAB_URL#https://}; COLAB_HOST=${COLAB_HOST%/} ;;
  *) echo 'COLAB_URL must start with https://' >&2; exit 1 ;;
esac
if ! printf '%s\n' "$COLAB_HOST" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$'; then
  echo 'COLAB_URL must contain a hostname only, without a path or port' >&2; exit 1
fi
case "$PORT" in ''|*[!0-9]*) echo 'Invalid PORT' >&2; exit 1;; esac
if [ "$PORT" -lt 1 ] || [ "$PORT" -gt 65535 ]; then
  echo 'Invalid PORT' >&2; exit 1
fi
# Docker and Cloud Run supply their respective DNS servers in resolv.conf.
DNS_RESOLVER=$(awk '$1 == "nameserver" {print $2; exit}' /etc/resolv.conf)
: "${DNS_RESOLVER:?No DNS resolver found}"
case "$DNS_RESOLVER" in *:*) DNS_RESOLVER="[$DNS_RESOLVER]";; esac
export PORT COLAB_HOST DNS_RESOLVER
# Restrict substitution to these three variables; keep Nginx variables intact.
envsubst '${PORT} ${COLAB_HOST} ${DNS_RESOLVER}' \
  < /etc/nginx/verifive.conf.template > /etc/nginx/conf.d/default.conf
nginx -t
exec "$@"
