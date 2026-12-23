export JAVA_HOME=/Library/Java/JavaVirtualMachines/zulu-17.jdk/Contents/Home
export ANDROID_HOME=$HOME/Library/Android/sdk
export BUN_INSTALL=$HOME/.bun
export PATH="$HOME/.local/bin:$PATH:$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools"

if [[ $TERM_PROGRAM == vscode ]]; then
  # the direct path saves a 0.13 s lookup per shell; the lookup stays for the day VS Code moves the file
  _vsc="/Applications/Visual Studio Code.app/Contents/Resources/app/out/vs/workbench/contrib/terminal/common/scripts/shellIntegration-rc.zsh"
  [[ -r $_vsc ]] || _vsc=$(code --locate-shell-integration-path zsh)
  . "$_vsc"
  unset _vsc
fi

# engines off: a package's engines range would otherwise beat the .nvmrc of its repo root
eval "$(fnm env --use-on-cd --version-file-strategy=recursive --resolve-engines=false --shell zsh)"

export PATH="$BUN_INSTALL/bin:/opt/homebrew/sbin:$PATH"
