#!/bin/sh
# Checks the SessionStart loader: every chunk under the hook output cap, and the chunks join back to rules.md.
H=$(cd "$(dirname "$0")/.." && pwd); L=$H/load-rules.py
fail=0
for n in 1 2 3; do
  c=$(python3 "$L" $n | wc -c | tr -d ' ')
  if [ "$c" -lt 10000 ]; then echo "ok   chunk $n is $c characters"; else echo "FAIL chunk $n is $c characters"; fail=1; fi
done
if (python3 "$L" 1; python3 "$L" 2; python3 "$L" 3) | cmp -s - "$H/../rules.md"; then echo "ok   chunks join to rules.md"
else echo "FAIL chunks do not join to rules.md, or it outgrew 3 chunks"; fail=1; fi
exit $fail
