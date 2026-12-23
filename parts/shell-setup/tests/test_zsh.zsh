# Sources shell/zsh.zsh in a clean shell, in and out of VS Code; FAIL lines and exit 1 on any.
f=${0:A:h}/../shell/zsh.zsh
fail=0
ok() { if [[ $1 == ${~2} ]]; then print "ok   $3"; else print "FAIL $3: got '$1' want '$2'"; fail=1; fi }
run() { env -i HOME=$HOME USER=$USER TERM_PROGRAM=$1 PATH=/opt/homebrew/bin:/usr/bin:/bin zsh -fic ". $f; $2" 2>/dev/null | tail -1 }
A=$HOME/Library/Android/sdk
for t in vscode other; do
  ok "$(run $t 'print; print $PATH')" \
    "$HOME/.bun/bin:/opt/homebrew/sbin:*/fnm_multishells/*/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin:$A/emulator:$A/platform-tools" "$t: PATH order"
  ok "$(run $t 'print; whence node')" "*/fnm_multishells/*/bin/node" "$t: node comes from fnm"
done
ok "$(run vscode 'print; print ${+functions[__vsc_precmd]}')" 1 "vscode: the shell integration loads"
ok "$(run other 'print; print ${+functions[__vsc_precmd]}')" 0 "other terminal: no VS Code integration"
exit $fail
