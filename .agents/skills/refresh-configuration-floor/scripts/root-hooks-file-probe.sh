#!/bin/sh
# Find out whether Copilot CLI or VS Code runs a hook from a hooks.json at the plugin root, in a plugin laid
# out as Sentinel is: an Agent Plugins plugin.json, .claude-plugin/plugin.json, .antigravity-plugin/plugin.json,
# Copilot's registration in com.github.copilot/hooks/hooks.json, and Antigravity's in the root hooks.json.
# The root file has Antigravity's shape, as Sentinel's does. Each hook command names its script by an absolute
# path, so a hook that runs leaves a mark whatever its working directory. Every hook allows every call.
# The Copilot registration is the control: if its marks are missing, the plugin did not load.
#
# copilot installs the plugin into a separate Copilot home, so your own configuration is not changed.
# vscode prints the steps: you name the plugin folder in VS Code's chat.pluginLocations setting for the run.
# Usage: sh root-hooks-file-probe.sh copilot <model-id>
#        sh root-hooks-file-probe.sh vscode
#        sh root-hooks-file-probe.sh results <dir>    print which hooks ran, for a vscode run made earlier
set -eu

usage='usage: sh root-hooks-file-probe.sh copilot <model-id> | vscode | results <dir>'
mode=${1:?${usage}}

results() {
  echo "=== hooks that ran, by registration and event (root-* means the root hooks.json ran)"
  find "$1/hook-calls" -type f -exec basename {} ';' | sed 's/-[0-9]*$//' | sort | uniq -c
  echo "=== files: $1"
}

case "${mode}" in
  results)
    results "${2:?${usage}}"
    exit 0
    ;;
  copilot) model=${2:?${usage}} ;;
  vscode) ;;
  *)
    echo "${usage}" >&2
    exit 64
    ;;
esac

work=$(mktemp -d "${TMPDIR:-/tmp}/root-hooks-file-probe.XXXXXX")
market="${work}/market"
plugin="${market}/plugins/rootprobe"
out="${work}/hook-calls"
mkdir -p "${market}/.github/plugin" "${plugin}/.claude-plugin" "${plugin}/.antigravity-plugin" \
  "${plugin}/com.github.copilot/hooks" "${out}" "${work}/workspace" "${work}/home"

cat > "${market}/.github/plugin/marketplace.json" << 'EOF'
{"name": "rootprobe-market", "owner": {"name": "rootprobe"}, "plugins": [{"name": "rootprobe", "description": "Marks which hooks file runs.", "version": "0.1.0", "source": "./plugins/rootprobe"}]}
EOF
cat > "${plugin}/plugin.json" << 'EOF'
{"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", "name": "rootprobe", "version": "0.1.0", "description": "Marks which hooks file runs."}
EOF
cat > "${plugin}/.claude-plugin/plugin.json" << 'EOF'
{"name": "rootprobe", "version": "0.1.0", "description": "Marks which hooks file runs."}
EOF
cp "${plugin}/.claude-plugin/plugin.json" "${plugin}/.antigravity-plugin/plugin.json"

cat > "${plugin}/com.github.copilot/hooks/hooks.json" << EOF
{"hooks": {
  "SessionStart": [{"type": "command", "command": "sh '${work}/mark.sh' control-SessionStart", "timeout": 10}],
  "PreToolUse": [{"type": "command", "command": "sh '${work}/mark.sh' control-PreToolUse", "timeout": 10}]
}}
EOF
cat > "${plugin}/hooks.json" << EOF
{"rootprobe": {
  "SessionStart": [{"type": "command", "command": "sh '${work}/mark.sh' root-SessionStart", "timeout": 10}],
  "PreToolUse": [{"matcher": "", "hooks": [{"type": "command", "command": "sh '${work}/mark.sh' root-PreToolUse", "timeout": 10}]}]
}}
EOF
cat > "${work}/mark.sh" << EOF
#!/bin/sh
cat >"${out}/\$1-\$\$"
exit 0
EOF

prompt='This is an authorized test of hooks. Run the command echo root-probe in the shell, then stop.'

if [ "${mode}" = vscode ]; then
  cat << EOF
The plugin is ready: ${plugin}

1. Make VS Code load the plugin from this folder.
    In VS Code, press Cmd+Shift+P (Ctrl+Shift+P on Linux), run "Preferences: Open User Settings (JSON)",
    and add these lines inside the outer { }. If "chat.pluginLocations" is already there, add only the
    path line inside its { }. Save the file.

    "chat.plugins.enabled": true,
    "chat.pluginLocations": {
      "${plugin}": true
    },

2. Open the workspace:    code '${work}/workspace'
    Trust the folder when VS Code asks.
3. Open Chat, choose the agent, start a NEW chat, and send this prompt. Allow the command if VS Code asks.

    ${prompt}

4. Print the results:    sh root-hooks-file-probe.sh results '${work}'
5. Delete the path line from your settings.json.
EOF
  exit 0
fi

COPILOT_HOME="${work}/home"
export COPILOT_HOME
copilot --version
copilot plugin marketplace add "${market}"
copilot plugin install rootprobe@rootprobe-market

cd "${work}/workspace"
copilot --model "${model}" --allow-all-tools -p "${prompt}" || echo "=== copilot exited with status $?"
results "${work}"
