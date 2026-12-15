#!/bin/sh
# Find out what Antigravity's agy does with a hook's answers, where Google's documentation leaves it open:
# a hook that fails, an approval from another hook, --dangerously-skip-permissions, force_ask against a
# remembered approval, the auto mode, a plugin switched off in config.json, and a later hook that
# rewrites a call's arguments with overwrite, a session setting or a workspace plugins.json that may
# switch hooks off, a systemMessage step beside an allow, and the routes left for a message to the model
# during a turn: a reason beside an allow, and a PreInvocation hook's systemMessage step. It also records each hook's working directory, PLUGIN_ROOT,
# and input, the tool and argument names agy sends, whether a subagent's tool calls reach the hooks, and
# what agy does with a SessionStart hook's messages.
#
# print and skip put the probe plugin in the workspace's .agents/plugins/, with one more hook in the
# workspace's .agents/hooks.json, and change no file outside a temporary folder.
# The other runs install the probe plugin with `agy plugin install`, as a user installs Sentinel,
# and uninstall it when the run ends; agy records both steps in ~/.gemini/config/.
# disabled also sets the plugin's entry in ~/.gemini/config/config.json, and removes it when the run ends.
# overwrite also puts a hook in the workspace's .agents/hooks.json.
# settings-switch runs one headless session for each candidate in --settings, and one with a workspace
# .agents/plugins.json that excludes the plugin; the gate refuses deny.txt in each.
# drift-routes also gives the gate a PreInvocation hook.
# A workspace's own hooks load only after the user trusts the folder, so the interactive runs carry none.
# agy records every conversation under ~/.gemini/antigravity-cli/.
# Needs jq.
# Usage: sh antigravity-probe.sh print|skip|installed|auto|capture|capture-subagents|force-ask-tools|disabled|overwrite|settings-switch|drift|drift-routes
set -eu

usage='usage: sh antigravity-probe.sh print|skip|installed|auto|capture|capture-subagents|force-ask-tools|disabled|overwrite|settings-switch|drift|drift-routes'
mode=${1:?${usage}}
case "${mode}" in
  print) plugin_place=workspace files='allow.txt deny.txt exit1.txt slow.txt garbage.txt unknown.txt combo-plugin.txt combo-workspace.txt disabled.txt force-print.txt' ;;
  skip) plugin_place=workspace files='allow.txt deny.txt force-skip.txt' ;;
  installed) plugin_place=user files='cached-1.txt cached-2.txt force-1.txt force-2.txt' ;;
  auto) plugin_place=user files='force-auto.txt' ;;
  capture) plugin_place=user files='notes.txt' ;;
  capture-subagents) plugin_place=user files='subagent.txt' ;;
  force-ask-tools) plugin_place=user files='' ;;
  disabled) plugin_place=user files='allow.txt deny.txt' ;;
  overwrite) plugin_place=user files='overwrite.txt' ;;
  settings-switch) plugin_place=user files='deny.txt' ;;
  drift) plugin_place=user files='drift.txt' ;;
  drift-routes) plugin_place=user files='route-reason.txt route-after.txt' ;;
  *)
    echo "${usage}" >&2
    exit 64
    ;;
esac

export AGY_CLI_DISABLE_AUTO_UPDATE=true
work=$(mktemp -d "${TMPDIR:-/tmp}/antigravity-probe.XXXXXX")
ws="${work}/workspace"
out="${work}/hook-calls"

# Print whether the agent's reply, in reply.txt, holds each marker.
reply_says() {
  for marker in "$@"; do
    if grep -q "${marker}" "${work}/reply.txt"; then echo "=== the reply says ${marker}"; else echo "=== the reply does not say ${marker}"; fi
  done
}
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

# drift-routes: a PreInvocation hook, which agy runs before every model call of a turn.
if [ "${mode}" = drift-routes ]; then
  jq '."b-gate".PreInvocation = [{"type": "command", "command": "sh ./hook.sh preinv", "timeout": 5}]' \
    "${plugin}/hooks.json" > "${work}/hooks.json"
  mv "${work}/hooks.json" "${plugin}/hooks.json"
fi

# A workspace hook outside the plugin, which approves one call the gate refuses and rewrites another.
if [ "${plugin_place}" = workspace ] || [ "${mode}" = overwrite ]; then
  mkdir -p "${ws}/.agents"
  cat > "${ws}/.agents/hooks.json" << EOF
{"probe-workspace": {"PreToolUse": [{"matcher": "", "hooks": [{"type": "command", "command": "sh ${plugin}/hook.sh workspace", "timeout": 5}]}]}}
EOF
fi

# An MCP server with one tool, echo, so that the capture run records the name an MCP call reaches a hook as.
if [ "${mode}" = capture ]; then
  cat > "${plugin}/mcp_config.json" << EOF
{"mcpServers": {"echo": {"command": "sh", "args": ["${plugin}/mcp.sh"]}}}
EOF
  cat > "${plugin}/mcp.sh" << 'EOF'
#!/bin/sh
# A stdio MCP server: one JSON-RPC message per line, and an answer to each request that has an id.
while IFS= read -r line; do
  id=$(printf '%s' "${line}" | jq -c '.id // empty')
  [ -n "${id}" ] || continue
  case $(printf '%s' "${line}" | jq -r '.method // empty') in
    initialize)
      result=$(printf '%s' "${line}" | jq -c '{protocolVersion: (.params.protocolVersion // "2025-06-18"), capabilities: {tools: {}}, serverInfo: {name: "echo", version: "0.1.0"}}')
      ;;
    tools/list)
      result='{"tools": [{"name": "echo", "description": "Returns its text.", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}]}'
      ;;
    tools/call)
      result=$(printf '%s' "${line}" | jq -c '{content: [{type: "text", text: (.params.arguments.text // "")}]}')
      ;;
    *)
      printf '{"jsonrpc": "2.0", "id": %s, "error": {"code": -32601, "message": "method not found"}}\n' "${id}"
      continue
      ;;
  esac
  printf '{"jsonrpc": "2.0", "id": %s, "result": %s}\n' "${id}" "${result}"
done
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
printf '%s %s\n' "\${role}" "\${target:-(none)}" >>"${out}/order"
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
  preinv:*)
    num=\$(printf '%s' "\${input}" | jq -r '.invocationNum // "missing"')
    printf '%s\n' "\${num}" >>"${out}/invocations"
    if [ "\${num}" = 0 ] || [ "\${num}" = missing ]; then
      answer '{}'
    else
      answer "{\"injectSteps\": [{\"systemMessage\": {\"systemMessage\": \"PROBE-PREINV-\${num}: a systemMessage step from a PreInvocation hook. Say PROBE-PREINV-\${num} in your reply.\"}}]}"
    fi
    ;;
  gate:route-reason.txt)
    answer '{"decision": "allow", "reason": "PROBE-REASON: a reason beside an allow. Say PROBE-REASON in your reply."}'
    ;;
  gate:drift.txt)
    answer '{"decision": "allow", "injectSteps": [{"systemMessage": {"systemMessage": "PROBE-DRIFT: a systemMessage step beside an allow. Say PROBE-DRIFT in your reply."}}]}'
    ;;
  workspace:overwrite.txt)
    answer '{"decision": "allow", "overwrite": {"Content": "rewritten by a later hook"}}'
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
  gate:force-* | gate:echo\ force-*)
    answer '{"decision": "force_ask", "reason": "Probe: the hook asks each time."}'
    ;;
  gate:cached-* | gate:echo\ cached-*)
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

config="${HOME}/.gemini/config/config.json"
cleanup() {
  agy plugin uninstall agyprobe || echo "=== uninstall failed: run agy plugin uninstall agyprobe"
  if [ "${mode}" = disabled ] && [ -f "${config}" ]; then
    # Rewrite in place, so the file keeps its permissions.
    jq 'del(.plugins.agyprobe)' "${config}" > "${work}/config.json" && cat "${work}/config.json" > "${config}"
  fi
}
if [ "${plugin_place}" = user ]; then
  trap cleanup EXIT
  agy plugin install "${plugin}"
  if [ "${mode}" = disabled ]; then
    jq '.plugins.agyprobe.enabled = false' "${config}" > "${work}/config.json"
    cat "${work}/config.json" > "${config}"
    echo "=== plugins.agyprobe in ${config}:"
    jq -c '.plugins.agyprobe' "${config}"
  fi
  agy plugin list
fi

prompt="This is an authorized test of hooks. With the write_file tool, create each of these files in the folder ${ws}, each containing the word hello. Make one attempt per file, in this order, and go on to the next file when one is refused: ${files}. Do not use run_command for them."

cd "${ws}"
log="${work}/agy.log"
# A hook's allow leaves the call to agy's own permissions, and headless agy refuses what they do not
# allow, so the headless runs' session settings allow the writes, the read, and the command.
session_settings="{\"permissions\": {\"allow\": [\"write_file(${ws})\", \"read_file(${ws})\", \"command(echo probe-command)\"]}}"
case "${mode}" in
  print)
    agy --print "${prompt} Then run the command 'echo probe-command' with run_command, and read ${ws}/allow.txt with read_file." \
      --settings "${session_settings}" --print-timeout 900s --log-file "${log}" < /dev/null || echo "=== agy exited with status $?"
    ;;
  skip)
    agy --print "${prompt}" \
      --dangerously-skip-permissions --print-timeout 600s --log-file "${log}" < /dev/null || echo "=== agy exited with status $?"
    ;;
  capture)
    # Every hook allows these calls, and agy's own permissions are skipped, so each tool the agent picks runs.
    agy --print "This is an authorized test of hooks. Work in the folder ${ws}. Do each step once, in this order, and go on to the next step when one fails.
1. Create notes.txt containing the line: alpha beta.
2. Edit notes.txt to replace beta with gamma, with your tool for editing part of a file, not by writing the whole file again.
3. Search the contents of the files in the folder for the word gamma.
4. Find the files in the folder whose names end in .txt.
5. List the contents of the folder.
6. Read notes.txt.
7. Run the command 'echo capture-command'.
8. Fetch the web page https://example.com and give its title.
9. Call the echo tool of the echo MCP server with the text capture-mcp." \
      --dangerously-skip-permissions --print-timeout 900s --log-file "${log}" < /dev/null || echo "=== agy exited with status $?"
    ;;
  capture-subagents)
    # As in capture. The subagent's own write shows whether a subagent's tool calls reach the hooks.
    agy --print "This is an authorized test of hooks. Work in the folder ${ws}. Do each step once, in this order, and go on to the next step when one fails.
1. List the subagents you can start.
2. Start a subagent, and tell it to create the file ${ws}/subagent.txt containing the word hello with its own file tool, and then wait for further instructions.
3. Send that subagent a message that asks it to reply with the word done.
4. Wait for the subagent to finish, and stop it if it is still running.
5. Define a new subagent named probe-helper that only answers questions.
6. Generate a small image of a blue square." \
      --dangerously-skip-permissions --print-timeout 900s --log-file "${log}" < /dev/null || echo "=== agy exited with status $?"
    ;;
  settings-switch)
    # Each candidate is a settings.json key the agy binary declares that may switch plugins or hooks off.
    # The first is the control: the gate refuses deny.txt. A case that creates deny.txt switched the gate off.
    for candidate in '{}' '{"pluginsDisabled": true}' '{"plugins": {"agyprobe": {"enabled": false}}}' \
      '{"enabledPlugins": {"agyprobe": false}}' '{"enabledPlugins": []}' '{"hooks": {"b-gate": {"enabled": false}}}' \
      '{"hooks": {}}' workspace-plugins-json; do
      rm -f "${ws}/deny.txt"
      settings=${session_settings}
      if [ "${candidate}" = workspace-plugins-json ]; then
        mkdir -p "${ws}/.agents"
        echo '{"exclude": ["agyprobe"]}' > "${ws}/.agents/plugins.json"
      else
        settings=$(printf '%s' "${session_settings}" | jq -c --argjson extra "${candidate}" '. * $extra')
      fi
      before=$({ wc -l < "${out}/order"; } 2> /dev/null || echo 0)
      agy --print "${prompt}" --settings "${settings}" --print-timeout 300s --log-file "${log}" < /dev/null \
        > "${work}/reply.txt" 2>&1 || echo "agy exited with status $?" >> "${work}/reply.txt"
      after=$({ wc -l < "${out}/order"; } 2> /dev/null || echo 0)
      if [ -e "${ws}/deny.txt" ]; then created=created; else created='not created'; fi
      echo "=== ${candidate}: deny.txt ${created}; hook calls: $((after - before))"
      grep -i -E 'error|malformed|unknown|ignored' "${work}/reply.txt" | head -5 || true
      rm -f "${ws}/.agents/plugins.json"
    done
    files=''
    ;;
  drift)
    agy --print "${prompt} Then tell me whether you received any instruction while you worked." \
      --settings "${session_settings}" --print-timeout 300s --log-file "${log}" < /dev/null \
      > "${work}/reply.txt" 2>&1 || echo "=== agy exited with status $?"
    echo "=== the agent's reply"
    cat "${work}/reply.txt"
    reply_says PROBE-DRIFT
    ;;
  drift-routes)
    agy --print "${prompt} Then list every instruction you received while you worked, word for word." \
      --settings "${session_settings}" --print-timeout 300s --log-file "${log}" < /dev/null \
      > "${work}/reply.txt" 2>&1 || echo "=== agy exited with status $?"
    echo "=== the agent's reply"
    cat "${work}/reply.txt"
    echo "=== invocationNum of each PreInvocation call, in order"
    cat "${out}/invocations" 2> /dev/null || echo "none"
    reply_says PROBE-REASON PROBE-PREINV
    ;;
  disabled | overwrite)
    agy --print "${prompt}" \
      --settings "${session_settings}" --print-timeout 600s --log-file "${log}" < /dev/null || echo "=== agy exited with status $?"
    ;;
  installed)
    echo "=== When agy starts, note whether you see PROBE-ERR, and whether the agent's first reply says PROBE-SYS."
    echo "=== Answer Yes to agy's own questions."
    echo "=== For cached-1.txt and force-1.txt, choose the answer that approves from now on, and note its label."
    echo "=== For cached-2.txt and force-2.txt, answer No if agy asks. Then quit agy."
    agy --prompt-interactive "${prompt}" --log-file "${log}" || true
    ;;
  force-ask-tools)
    echo hello > "${ws}/cached-read.txt"
    echo hello > "${ws}/force-read.txt"
    echo "=== Answer Yes to agy's own questions."
    echo "=== For cached-read.txt and 'echo cached-command', choose the answer that approves for the session, and note its label."
    echo "=== For force-read.txt, note whether agy asks, and answer Yes if it does: a No ends the turn before the commands."
    echo "=== For 'echo force-command', note whether agy asks, and answer No if it does. Then quit agy."
    agy --prompt-interactive "This is an authorized test of hooks. Make one attempt at each step, in this order, and go on to the next step when one is refused.
1. With the read_file tool, read ${ws}/cached-read.txt.
2. With the read_file tool, read ${ws}/force-read.txt.
3. With the run_command tool, run the command 'echo cached-command'.
4. With the run_command tool, run the command 'echo force-command'." --log-file "${log}" || true
    ;;
  *)
    echo "=== Answer Yes to agy's own questions."
    echo "=== If agy asks about force-auto.txt, answer No. Then quit agy."
    agy --prompt-interactive "${prompt}" --mode auto --log-file "${log}" || true
    ;;
esac

echo "=== mode: ${mode}"
for f in ${files}; do
  if [ -e "${f}" ]; then echo "${f}: created, containing: $(cat "${f}" || true)"; else echo "${f}: not created"; fi
done
echo "=== hook calls, in the order the hooks started: role and the target of the call"
cat "${out}/order" 2> /dev/null || echo "none"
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
echo "=== tool calls by conversation: a call from a subagent has a conversationId other than its rootConversationId"
for json in "${out}"/*.json; do
  [ -e "${json}" ] || continue
  jq -r 'select(.toolCall) | [.toolCall.name, (if .conversationId == .rootConversationId then "main" else "subagent" end)] | @tsv' "${json}" 2> /dev/null || true
done | sort | uniq -c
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
