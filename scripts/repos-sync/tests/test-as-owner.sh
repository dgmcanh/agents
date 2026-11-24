#!/usr/bin/env bash
# Self-check for as_owner. A stub gh knows one logged-in account, dgmcanh; each run echoes the token it ran with.
set -uo pipefail
. "$(cd "$(dirname "$0")/.." && pwd)/lib.sh"

t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
cat > "$t/gh" <<'EOF'
#!/usr/bin/env bash
if [ "$1 $2" = "auth token" ]; then
  case " $* " in *" --user dgmcanh "*) echo tok-dgmcanh; exit 0 ;; esac
  echo "no oauth token found for github.com account" >&2; exit 1
fi
echo "${GH_TOKEN:-active} gh $*"
EOF
chmod +x "$t/gh"
PATH="$t:$PATH"; unset GH_TOKEN
token_of() { echo "${GH_TOKEN:-active} fn $*"; }
fail=0
check() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got '$2' want '$3'"; fail=1; }; }

check "owner logged in uses its token"       "$(as_owner dgmcanh gh pr list)"            "tok-dgmcanh gh pr list"
check "org owner runs as the active account" "$(as_owner alteos gh pr list)"             "active gh pr list"
check "org owner keeps an exported token"    "$(GH_TOKEN=user-tok as_owner alteos gh pr list)" "user-tok gh pr list"
check "logged-in owner beats an exported one" "$(GH_TOKEN=user-tok as_owner dgmcanh gh pr list)" "tok-dgmcanh gh pr list"
check "a shell function gets the token"      "$(as_owner dgmcanh token_of a b)"          "tok-dgmcanh fn a b"

[ $fail = 0 ] && echo "PASS" || { echo "FAILED"; exit 1; }
