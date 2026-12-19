#!/bin/sh
# Fixed read-only operations; no command, path, shell or environment parameters.
set -efu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
LC_ALL=C
export LC_ALL
[ "$#" -eq 1 ] || { echo 'DENIED: exactly one operation' >&2; exit 64; }
case "$1" in identity|gateway-metadata) ;; *) echo 'DENIED: unknown operation' >&2; exit 64;; esac
[ "$(/usr/bin/id -u)" -eq 0 ] || { echo 'DENIED: root required' >&2; exit 77; }
case "$1" in
 identity)
  printf 'ACP_ROOT_BROKER_V1 identity uid=%s\n' "$(/usr/bin/id -u)"
  ;;
 gateway-metadata)
  printf 'ACP_ROOT_BROKER_V1 gateway-metadata uid=%s\n' "$(/usr/bin/id -u)"
  /usr/bin/stat -c '%n type=%F owner=%u group=%g mode=%a' -- /opt/acp-mcp /opt/acp-mcp/ai-control-plane-mcp /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp
  ;;
esac
