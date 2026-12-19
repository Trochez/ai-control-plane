#!/bin/bash
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
[[ $# == 1 && ( "$1" == install || "$1" == revoke ) ]] || { echo "Usage: $0 install|revoke" >&2; exit 64; }
[[ "$(/usr/bin/id -u)" == 0 && -t 0 && -t 1 ]] || { echo 'Run locally in interactive root terminal.' >&2; exit 77; }
src="$(/usr/bin/dirname -- "$0")/acp-root-broker-v1.sh"
digest=7348f03356335d2827093f3873b7482c26a3eb92c7872371057666b576cb049d
dest=/usr/local/libexec/acp-root-broker-v1
rule=/etc/sudoers.d/acp-root-broker-v1
rule_text='acpmcp ALL=(root) NOPASSWD: /usr/local/libexec/acp-root-broker-v1 identity, /usr/local/libexec/acp-root-broker-v1 gateway-metadata'
secure_dir(){ [[ -d "$1" && ! -L "$1" && "$(/usr/bin/stat -c %u -- "$1")" == 0 ]] && [[ $(( 8#$(/usr/bin/stat -c %a -- "$1") & 0022 )) == 0 ]]; }
secure_dir /etc/sudoers.d && secure_dir /usr/local || { echo 'Unsafe parent directory' >&2; exit 1; }
[[ ! -e /usr/local/libexec ]] || secure_dir /usr/local/libexec || { echo 'Unsafe libexec' >&2; exit 1; }
[[ -x /usr/sbin/visudo && -x /usr/bin/sudo ]] || { echo 'sudo/visudo required' >&2; exit 1; }
/usr/sbin/visudo -c >/dev/null
if [[ "$1" == revoke ]]; then
 [[ -f "$rule" && ! -L "$rule" && "$(/usr/bin/stat -c %u -- "$rule")" == 0 && "$(/usr/bin/cat -- "$rule")" == "$rule_text" ]] || { echo 'No matching managed policy; no change.' >&2; exit 1; }
 read -r -p 'Type REVOKE_ACP_ROOT_BROKER_V1: ' confirm
 [[ "$confirm" == REVOKE_ACP_ROOT_BROKER_V1 ]] || exit 1
 /usr/bin/rm -- "$rule"
 /usr/sbin/visudo -c >/dev/null
 if [[ -f "$dest" && ! -L "$dest" && "$(/usr/bin/stat -c %u -- "$dest")" == 0 ]] && printf '%s  %s\n' "$digest" "$dest" | /usr/bin/sha256sum -c --status; then /usr/bin/rm -- "$dest"; fi
 echo 'ROOT_BROKER_REVOKE_PASS'
 exit
fi
/usr/bin/id acpmcp >/dev/null
[[ -f "$src" && ! -L "$src" && ! -e "$dest" && ! -L "$dest" && ! -e "$rule" && ! -L "$rule" ]] || { echo 'Existing installation or missing source; stop.' >&2; exit 1; }
echo 'Only two fixed read-only operations granted to acpmcp. No arbitrary root shell.'
echo "Expected payload SHA256: $digest"
read -r -p 'Type INSTALL_ACP_ROOT_BROKER_V1: ' confirm
[[ "$confirm" == INSTALL_ACP_ROOT_BROKER_V1 ]] || exit 1
[[ -d /usr/local/libexec ]] || /usr/bin/install -d -o root -g root -m 0755 /usr/local/libexec
secure_dir /usr/local/libexec || exit 1
stage=$(/usr/bin/mktemp -d /tmp/acp-root-broker.XXXXXX)
installed_dest=0
installed_rule=0
cleanup(){ rc=$?; /usr/bin/rm -rf -- "$stage"; if ((rc!=0)); then ((installed_rule==0)) || /usr/bin/rm -f -- "$rule"; ((installed_dest==0)) || /usr/bin/rm -f -- "$dest"; fi; }
trap cleanup EXIT
/usr/bin/install -o root -g root -m 0755 -- "$src" "$stage/broker"
printf '%s  %s\n' "$digest" "$stage/broker" | /usr/bin/sha256sum -c --status || { echo 'Payload hash mismatch'; exit 1; }
/bin/sh -n "$stage/broker"
printf '%s\n' "$rule_text" > "$stage/policy"
/usr/bin/chmod 0440 "$stage/policy"
/usr/sbin/visudo -cf "$stage/policy" >/dev/null
/usr/bin/install -o root -g root -m 0755 -- "$stage/broker" "$dest"
installed_dest=1
/usr/bin/install -o root -g root -m 0440 -- "$stage/policy" "$rule"
installed_rule=1
/usr/sbin/visudo -c >/dev/null
"$dest" identity
echo 'ROOT_BROKER_INSTALL_PASS'
