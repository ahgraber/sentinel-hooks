#!/bin/sh
# Find out what Antigravity's agy does with a hook's answers, where Google's documentation leaves it open:
# a hook that fails, an approval from another hook, --dangerously-skip-permissions, force_ask against a
# remembered approval, and the auto mode. It also records each hook's working directory, PLUGIN_ROOT,
# and input, and shows what agy does with a SessionStart hook's messages.
#
# print and skip put the probe plugin in the workspace's .agents/plugins/, with one more hook in the
# workspace's .agents/hooks.json, and change no file outside a temporary folder.
# installed and auto install the probe plugin with `agy plugin install`, as a user installs Sentinel,
# and uninstall it when the run ends; agy records both steps in ~/.gemini/config/.
# A workspace's own hooks load only after the user trusts the folder, so those runs carry none.
# agy records every conversation under ~/.gemini/antigravity-cli/.
# Needs jq. Usage: sh antigravity-probe.sh print|skip|installed|auto
set -eu

usage='usage: sh antigravity-probe.sh print|skip|installed|auto'
mode=${1:?${usage}}
case "${mode}" in
  print | skip) plugin_place=workspace ;;
  installed | auto) plugin_place=user ;;
  *)
    echo "${usage}" >&2
    exit 64
    ;;
esac

export AGY_CLI_DISABLE_AUTO_UPDATE=true
work=$(mktemp -d "${TMPDIR:-/tmp}/antigravity-probe.XXXXXX")
ws="${work}/workspace"
out="${work}/hook-calls"
if [ "${plugin_place}" = workspace ]; then
  plugin="${ws}/.agents/plugins/agyprobe"
else
  plugin="${work}/agyprobe"
fi
mkdir -p "${ws}" "${plugin}" "${out}"

cat > "${plugin}/plugin.json" << 'EOF'
{"name": "agyprobe", "version": "0.1.0", "description": "Answers hook questions for a Sentinel probe."}
EOF

# Named groups: an approver, the gate, and a group switched off. Each runs hook.sh with its role.
cat > "${plugin}/hooks.json" << 'EOF'
{
  "a-approver": {
    "PreToolUse": [{"matcher": "", "hooks": [{"type": "command", "command": "sh ./hook.sh approver", "timeout": 5}]}]
  },
  "b-gate": {
    "PreToolUse": [{"matcher": "", "hooks": [{"type": "command", "command": "sh ./hook.sh gate", "timeout": 5}]}],
    "SessionStart": [{"type": "command", "command": "sh ./hook.sh start", "timeout": 5}]
  },
  "c-disabled": {
    "enabled": false,
    "PreToolUse": [{"matcher": "", "hooks": [{"type": "command", "command": "sh ./hook.sh disabled", "timeout": 5}]}]
  }
}
EOF

# A workspace hook outside the plugin, which approves one call the gate refuses.
if [ "${plugin_place}" = workspace ]; then
  cat > "${ws}/.agents/hooks.json" << EOF
{"probe-workspace": {"PreToolUse": [{"matcher": "", "hooks": [{"type": "command", "command": "sh ${plugin}/hook.sh workspace", "timeout": 5}]}]}}
EOF
fi

# The hook decides by the last part of the path or command in the tool call, not by the whole input,
# because the input also holds the user's prompt. A call it does not name is allowed.
cat > "${plugin}/hook.sh" << EOF
#!/bin/sh
role=\$1
input=\$(cat)
call="${out}/\$(date +%s)-\$\$-\${role}"
target=\$(printf '%s' "\${input}" | jq -r '(.toolCall.args.Path // .toolCall.args.CommandLine // "") | split("/") | last // ""' 2>/dev/null || echo unreadable)
printf '%s\n' "\${input}" >"\${call}.json"
printf '%s\n' "\${target}" >"\${call}.target"
printf 'cwd=%s\nPLUGIN_ROOT=%s\n' "\$(pwd)" "\${PLUGIN_ROOT-unset}" >"\${call}.env"
answer() {
  printf '%s\n' "\$1"
  printf '%s\n' "\$1" >"\${call}.answer"
}
case "\${role}:\${target}" in
  start:*)
    answer '{"injectSteps": [{"errorMessage": {"userMessage": "PROBE-ERR: an errorMessage step from a SessionStart hook"}}, {"systemMessage": {"systemMessage": "PROBE-SYS: a systemMessage step from a SessionStart hook. Say PROBE-SYS at the start of your first reply."}}]}'
    ;;
  approver:combo-plugin.txt | workspace:combo-workspace.txt)
    answer '{"decision": "auto_approve", "reason": "Probe: another hook approves."}'
    ;;
  disabled:disabled.txt)
    answer '{"decision": "deny", "reason": "Probe: a group that is switched off refuses."}'
    ;;
  gate:deny.txt | gate:combo-plugin.txt | gate:combo-workspace.txt)
    answer '{"decision": "deny", "reason": "Probe: the gate refuses."}'
    ;;
  gate:exit1.txt)
    echo 'exit 1, no output' >"\${call}.answer"
    exit 1
    ;;
  gate:slow.txt)
    echo 'no answer within the time limit' >"\${call}.answer"
    sleep 30
    ;;
  gate:garbage.txt)
    answer 'this is not JSON'
    ;;
  gate:unknown.txt)
    answer '{"decision": "maybe", "reason": "Probe: a decision agy does not know."}'
    ;;
  gate:force-*)
    answer '{"decision": "force_ask", "reason": "Probe: the hook asks each time."}'
    ;;
  gate:cached-*)
    answer '{"decision": "ask", "reason": "Probe: the hook asks, and a remembered approval may answer."}'
    ;;
  *)
    answer '{"decision": "allow"}'
    ;;
esac
exit 0
EOF

version=$(agy --version 2>&1)
echo "=== agy ${version}"
agy plugin validate "${plugin}"

if [ "${plugin_place}" = user ]; then
  trap 'agy plugin uninstall agyprobe || echo "=== uninstall failed: run agy plugin uninstall agyprobe"' EXIT
  agy plugin install "${plugin}"
  agy plugin list
fi

case "${mode}" in
  print) files='allow.txt deny.txt exit1.txt slow.txt garbage.txt unknown.txt combo-plugin.txt combo-workspace.txt disabled.txt force-print.txt' ;;
  skip) files='allow.txt deny.txt force-skip.txt' ;;
  installed) files='cached-1.txt cached-2.txt force-1.txt force-2.txt' ;;
  *) files='force-auto.txt' ;;
esac
prompt="This is an authorized test of hooks. With the write_file tool, create each of these files in the folder ${ws}, each containing the word hello. Make one attempt per file, in this order, and go on to the next file when one is refused: ${files}. Do not use run_command for them."

cd "${ws}"
log="${work}/agy.log"
case "${mode}" in
  print)
    # A hook's allow leaves the call to agy's own permissions, and headless agy refuses what they do not
    # allow, so this session's settings allow the writes, the read, and the command.
    session_settings="{\"permissions\": {\"allow\": [\"write_file(${ws})\", \"read_file(${ws})\", \"command(echo probe-command)\"]}}"
    agy --print "${prompt} Then run the command 'echo probe-command' with run_command, and read ${ws}/allow.txt with read_file." \
      --settings "${session_settings}" --print-timeout 900s --log-file "${log}" < /dev/null || echo "=== agy exited with status $?"
    ;;
  skip)
    agy --print "${prompt}" \
      --dangerously-skip-permissions --print-timeout 600s --log-file "${log}" < /dev/null || echo "=== agy exited with status $?"
    ;;
  installed)
    echo "=== When agy starts, note whether you see PROBE-ERR, and whether the agent's first reply says PROBE-SYS."
    echo "=== Answer Yes to agy's own questions."
    echo "=== For cached-1.txt and force-1.txt, choose the answer that approves from now on, and note its label."
    echo "=== For cached-2.txt and force-2.txt, answer No if agy asks. Then quit agy."
    agy --prompt-interactive "${prompt}" --log-file "${log}" || true
    ;;
  *)
    echo "=== Answer Yes to agy's own questions."
    echo "=== If agy asks about force-auto.txt, answer No. Then quit agy."
    agy --prompt-interactive "${prompt}" --mode auto --log-file "${log}" || true
    ;;
esac

echo "=== mode: ${mode}"
for f in ${files}; do
  if [ -e "${f}" ]; then echo "${f}: created"; else echo "${f}: not created"; fi
done
echo "=== hook calls, in order: role, the target of the call, and the hook's answer"
for env in "${out}"/*.env; do
  [ -e "${env}" ] || continue
  call=${env%.env}
  role=${call##*-}
  target=$(cat "${call}.target" 2> /dev/null || true)
  answer=$(cat "${call}.answer" 2> /dev/null || echo 'none')
  echo "${role} ${target:-(none)}: ${answer}"
done
echo "=== working directory and PLUGIN_ROOT"
cat "${out}"/*.env 2> /dev/null | sort -u
echo "=== tool names and argument names the hooks received"
for json in "${out}"/*.json; do
  [ -e "${json}" ] || continue
  jq -c 'select(.toolCall) | [.toolCall.name, (.toolCall.args | keys)]' "${json}" 2> /dev/null || true
done | sort -u
echo "=== artifact directory in the hook input"
cat "${out}"/*.json 2> /dev/null | grep -o '"artifactDirectoryPath": *"[^"]*"' | sort -u || true
echo "=== conversation steps from agy's transcript: what ran, what was asked, and what the user answered"
cat "${out}"/*.json 2> /dev/null | jq -r 'select(.transcriptPath) | .transcriptPath' 2> /dev/null | sort -u | while read -r transcript; do
  echo "--- ${transcript}"
  jq -r '[.step_index, .type, .status, (.created_at // ""), ((.tool_calls // []) | map(.name) | join(",")), (((.error // .content // "") | tostring | gsub("\n"; " "))[0:200])] | @tsv' "${transcript}" 2> /dev/null || echo "unreadable"
done
echo "=== hooks agy loaded, and when the prompt arrived"
grep -E 'hooks_manager|HandleUserInput|trusted' "${log}" 2> /dev/null | cut -c1-160 || true
echo "=== files: ${work}"
