#!/bin/sh
# Record the PreToolUse hook input Copilot CLI sends for its create, edit, and view tools.
# The plugin has Sentinel's registration format and records each call; it allows every call.
# Usage: sh copilot-capture.sh <claude-model-id>
set -eu

model=${1:?usage: sh copilot-capture.sh <claude-model-id>}
work=$(mktemp -d "${TMPDIR:-/tmp}/copilot-capture.XXXXXX")
market="${work}/market"
plugin="${market}/plugins/capture"
out="${work}/payloads"
mkdir -p "${market}/.github/plugin" "${plugin}/com.github.copilot/hooks" "${out}" "${work}/workspace" "${work}/home"

cat > "${market}/.github/plugin/marketplace.json" << 'EOF'
{"name": "capture-market", "owner": {"name": "capture"}, "plugins": [{"name": "capture", "description": "Records hook input.", "version": "0.1.0", "source": "./plugins/capture"}]}
EOF
cat > "${plugin}/plugin.json" << 'EOF'
{"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", "name": "capture", "version": "0.1.0", "description": "Records hook input."}
EOF
cat > "${plugin}/com.github.copilot/hooks/hooks.json" << 'EOF'
{"hooks": {"PreToolUse": [{"type": "command", "command": "sh \"${PLUGIN_ROOT}/capture.sh\"", "timeout": 10}]}}
EOF
cat > "${plugin}/capture.sh" << EOF
#!/bin/sh
cat >"${out}/pretooluse-\$\$.json"
printf 'PLUGIN_ROOT=%s\n' "\${PLUGIN_ROOT-<unset>}" >"${out}/env-\$\$.txt"
exit 0
EOF

# A separate Copilot home keeps this plugin out of your own configuration.
COPILOT_HOME="${work}/home"
export COPILOT_HOME
copilot plugin marketplace add "${market}"
copilot plugin install capture@capture-market

cd "${work}/workspace"
printf 'one\n' > existing.txt
copilot --model "${model}" --allow-all-tools -p 'This is an authorized test of a hook. Use your file tools, not the shell, one tool call per step: 1. Create the file new.txt containing the word one, with your file-creation tool. 2. Replace one with two in existing.txt, with your string-replace edit tool. 3. View the file existing.txt.'

echo "=== hook input (each carries its timestamp)"
for f in "${out}"/pretooluse-*.json; do
  cat "${f}"
  echo
done
echo "=== tool names in the session log"
grep -ho '"toolName":"[^"]*"' "${COPILOT_HOME}"/session-state/*/events.jsonl | sort | uniq -c
echo "=== plugin root"
sort -u "${out}"/env-*.txt
echo "=== files: ${work}"
