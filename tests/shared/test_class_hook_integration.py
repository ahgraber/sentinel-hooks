"""Hook decisions follow the supplied class policy and the shared lexer."""

import functools
import io
import json

from hermetic import load_hook
import pytest


def test_sensitive_relative_path_does_not_use_process_cwd(tmp_path, monkeypatch):
    hook = load_hook("block-sensitive-paths")
    (tmp_path / "ordinary").symlink_to(tmp_path / "secret-material")
    monkeypatch.chdir(tmp_path)
    assert not hook.should_block("ordinary")
    assert hook.should_block("ordinary", cwd=str(tmp_path))


@pytest.mark.parametrize(
    ("tool", "target", "expected"),
    [
        ("Read", "~/base/file", "allow"),
        ("Read", "~/base/private", "block"),
        ("Write", "~/base/notes/note.md", "allow"),
        ("Write", "~/base/notes/nested/note.md", "ask"),
        ("Write", "~/base/notes/note.py", "ask"),
        ("Write", "~/memory/note", "allow"),
        ("Write", "~/memory/link", "ask"),
        ("Bash", "~/memory/note", "ask"),
        ("Bash", "bash ~/memory/note", "ask"),
        ("Bash", "python3 ~/memory/note --flag", "ask"),
        ("Write", "~/other-agent/settings", "ask"),
        ("Bash", "cat ~/base/file", "allow"),
        ("Bash", "time cat ~/base/file", "allow"),
        ("Bash", "timeout -s TERM 5 cat ~/base/file", "allow"),
        ("Bash", "stdbuf -o L cat ~/base/file", "allow"),
        ("Bash", "setsid -w cat ~/base/file", "allow"),
        ("Bash", "time -o~/base/file cat /tmp/input", "ask"),
        ("Bash", "cat ~/base/file ; time xargs", "ask"),
        ("Bash", "cat ~/base/file | time xargs rm", "ask"),
        ("Bash", "cat ~/base/file | timeout 5 unknown-wrapper", "ask"),
        ("Bash", "cat ~/base/file | python", "ask"),
        ("Bash", "cat ~/base/file | unknown-wrapper", "ask"),
        ("Bash", "time env PATH=/tmp cat ~/base/file", "ask"),
        ("Bash", "cat ~/base/file 2>&1", "allow"),
        ("Bash", "cat ~/base/file 2>&-", "allow"),
        ("Bash", "echo value >&~/base/file", "ask"),
        ("Bash", "cat ~/base/private", "block"),
        ("Bash", "cat $(cat ~/base/private)", "block"),
        ("Bash", "tee ~/memory/note ~/base/file", "ask"),
        ("Bash", "echo x > ~/memory/note", "allow"),
        ("Bash", "echo x > ~/base/file", "ask"),
        ("Bash", "dd if=/tmp/source of=~/base/file", "ask"),
        # An admitted utility's write option is refused; the utility still reads.
        ("Bash", "sort -o ~/base/file /tmp/source", "ask"),
        ("Bash", "od ~/base/file", "allow"),
        # A utility that writes an operand is not admitted; an option refusal
        # cannot reach an operand.
        ("Bash", "xxd /tmp/source ~/base/file", "ask"),
        ("Bash", "uniq /tmp/source ~/base/file", "ask"),
        ("Bash", "rm ~/base/file=name", "ask"),
        ("Bash", "cp /tmp/source -t~/base/", "ask"),
        ("Bash", "tar -C~/base/", "ask"),
        ("Bash", "curl -o~/base/file https://example.invalid", "ask"),
        ("Bash", 'T=~/base/file; rm "$T"', "ask"),
        ("Bash", "rm '~/base/file'", "allow"),
        # Bash expands these from the directory stack, which the hook does not know.
        ("Bash", "cd ~; echo hi > ~+/base/file", "ask"),
        ("Bash", "cd ~; rm -rf ~+/base", "ask"),
        ("Bash", "echo hi > ~-/base/file", "ask"),
        ("Bash", "echo hi > ~1/base/file", "ask"),
        ("Bash", "rm ~/base/file", "ask"),
        ("Bash", "mv /tmp/source ~/base/absent*", "ask"),
        ("Bash", "cat /tmp/backup/base/private", "allow"),
        ("Bash", "python ~/skills/task.py", "allow"),
        ("Bash", "python ~/base/task.py", "ask"),
        ("Read", "~/skills/task.py", "allow"),
        ("Bash", "python ~/skills/task.py ~/base/file", "ask"),
        ("Bash", "python ~/skills/task.py -o~/base/file", "ask"),
        ("Bash", "python -c 'print(1)' ~/base/file", "ask"),
        ("Bash", "cd ~/base; cat ./file", "ask"),
        ("Bash", "cat ~/base/file > ~/memory/note", "allow"),
        ("Bash", "cat ~/memory/note > ~/base/file", "ask"),
        ("Bash", "cat < ~/base/file", "allow"),
        ("Bash", "cat <> ~/base/file", "ask"),
        ("Bash", "python ~/skills/task.py > /tmp/output", "allow"),
        ("Bash", "python ~/skills/task.py > ~/base/file", "ask"),
        ("Bash", "cat < ~/base/private", "block"),
        ("Bash", "bash -c 'rm ~/base/file'", "ask"),
        ("Bash", 'python3 -c\'open("~/base/file", "w")\'', "ask"),
        ("Bash", "perl -e'unlink \"~/base/file\"'", "ask"),
        ("Bash", "ruby -e'File.delete(\"~/base/file\")'", "ask"),
        ("Bash", "env sh -c 'rm ~/base/file'", "ask"),
        ("Bash", "nice -n 5 sh -c 'rm ~/base/file'", "ask"),
        ("Bash", "git -c core.pager='cat ~/base/private' log", "block"),
        ("Bash", "echo 'cat ~/base/private' | sh", "block"),
        ("Bash", "printf '%s' 'rm ~/base/file' | cat | sh", "ask"),
        ("Bash", "echo 'cat ~/base/private'; sh", "allow"),
        ("Bash", "echo 'cat ~/base/private | sh'", "allow"),
        ("Bash", "/bin/bash -c 'rm ~/base/file'", "ask"),
        ("Bash", 'python -c \'open("~/base/file", "w")\'', "ask"),
        ("Bash", "bash -c 'cat ~/base/private'", "block"),
        ("Bash", "echo ~/base/file | xargs rm", "ask"),
        ("Bash", "echo ~/base/file | sh", "ask"),
        ("Bash", "cat ~/base/file; eval 'true'", "ask"),
        ("Bash", "python ~/skills/task.py | xargs rm", "ask"),
        # A reserved word leaves the word after it in command position.
        ("Bash", "{ bash -c 'rm ~/base/file'; }", "ask"),
        ("Bash", "if true; then bash -c 'rm ~/base/file'; fi", "ask"),
        ("Bash", "! bash -c 'rm ~/base/file'", "ask"),
        ("Bash", "while false; do eval 'rm ~/base/file'; done", "ask"),
        ("Bash", "if true; then trap 'rm ~/base/file' DEBUG; fi; cat ~/base/file", "ask"),
        ("Bash", "{ cat ~/base/file; }", "allow"),
        ("Bash", "if true; then cat ~/base/private; fi", "block"),
        # `file -z` may run an outside decompressor, and `-C` writes a compiled magic file.
        ("Bash", "file ~/base/file", "allow"),
        ("Bash", "file -z ~/base/file", "ask"),
        ("Bash", "file -bZ ~/base/file", "ask"),
        ("Bash", "file --uncompress ~/base/file", "ask"),
        ("Bash", "file -C -m ~/base/file", "ask"),
        # `&>` redirects both streams; it does not end the command.
        ("Bash", "cd ~/base &>/dev/null && echo x > file", "ask"),
        ("Bash", "cat ~/base/file &> /tmp/out", "allow"),
        ("Bash", "echo x &>> ~/base/file", "ask"),
    ],
)
def test_class_outcomes(world, monkeypatch, capsys, tool, target, expected):
    _, repo, hook = world
    payload = {
        "tool_name": tool,
        "tool_input": {"command" if tool == "Bash" else "file_path": target},
        "cwd": str(repo),
        "transcript_path": "/tmp/transcript.jsonl",
    }
    monkeypatch.delenv("AI_HOOK_AGENT", raising=False)
    monkeypatch.setattr(hook.sys, "stdin", io.StringIO(json.dumps(payload)))

    with pytest.raises(SystemExit) as stopped:
        hook.main()
    captured = capsys.readouterr()

    if expected == "block":
        assert stopped.value.code == 2
    else:
        assert stopped.value.code == 0
        if expected == "allow":
            assert captured.out == ""
        else:
            assert json.loads(captured.out)["hookSpecificOutput"]["permissionDecision"] == "ask"


def _bash_decision(world, monkeypatch, capsys, command):
    """Return the tamper hook's decision on a Bash command, and its reason with the command text replaced."""
    _, repo, hook = world
    payload = {
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "cwd": str(repo),
        "transcript_path": "/tmp/transcript.jsonl",
    }
    monkeypatch.delenv("AI_HOOK_AGENT", raising=False)
    monkeypatch.setattr(hook.sys, "stdin", io.StringIO(json.dumps(payload)))
    with pytest.raises(SystemExit) as stopped:
        hook.main()
    captured = capsys.readouterr()
    if stopped.value.code == 2:
        decision, reason = "block", captured.err
    elif captured.out:
        decision, reason = "ask", json.loads(captured.out)["hookSpecificOutput"]["permissionDecisionReason"]
    else:
        decision, reason = "allow", ""
    return decision, reason.replace(command, "<command>")


def test_a_multi_line_read_is_recognized(world, monkeypatch, capsys):
    multi_line = _bash_decision(world, monkeypatch, capsys, "cat ~/base/file\nhead ~/base/file")
    one_line = _bash_decision(world, monkeypatch, capsys, "cat ~/base/file; head ~/base/file")

    assert multi_line == one_line == ("allow", "")


@pytest.mark.parametrize(
    ("multi_line", "one_line", "expected"),
    [
        ("cat ~/base/file\necho done\n", "cat ~/base/file; echo done", "allow"),
        ("cat ~/base/file\nrm ~/base/file", "cat ~/base/file; rm ~/base/file", "ask"),
        ("cat ~/base/file\ncat ~/base/private", "cat ~/base/file; cat ~/base/private", "block"),
        ("cat ~/base/file |\nxargs rm", "cat ~/base/file | xargs rm", "ask"),
        ("echo x\necho y > ~/base/file", "echo x; echo y > ~/base/file", "ask"),
        ("cd ~/base &&\ncat ./file", "cd ~/base && cat ./file", "ask"),
        ("# rm ~/base/file\ncat ~/base/file", "cat ~/base/file", "allow"),
        ("echo if then\nrm ~/base/file", "echo if then; rm ~/base/file", "ask"),
        ("cat ~/base/file \\\n  ~/base/private", "cat ~/base/file ~/base/private", "block"),
        ("echo x \\\n> ~/base/file", "echo x > ~/base/file", "ask"),
        ("cd ~/base &\\\n& cat private", "cd ~/base && cat private", "block"),
        (
            "if true; then\nbash -c 'rm ~/base/file'\nfi",
            "if true; then bash -c 'rm ~/base/file'; fi",
            "ask",
        ),
        ("while false; do\ncat ~/base/private\ndone", "while false; do cat ~/base/private; done", "block"),
        ("((cat<<2))\ncat ~/base/private\n2", "((cat<<2)); cat ~/base/private; 2", "block"),
    ],
)
def test_a_multi_line_command_reaches_its_one_line_verdict(world, monkeypatch, capsys, multi_line, one_line, expected):
    decision = _bash_decision(world, monkeypatch, capsys, multi_line)

    assert decision == _bash_decision(world, monkeypatch, capsys, one_line)
    assert decision[0] == expected


@pytest.mark.parametrize("reader", ["head -n 1", "tr a b", "cat -n", "wc -l"])
def test_a_here_document_a_recognized_read_takes_is_data(world, monkeypatch, capsys, reader):
    command = f"{reader} <<'EOF'\nrm ~/base/file\nEOF"

    assert _bash_decision(world, monkeypatch, capsys, command) == ("allow", "")


@pytest.mark.parametrize("character", ["\v", "\f", "\xa0"])
@pytest.mark.parametrize(("command", "expected"), [("rm ~/base/file", "ask"), ("cat ~/base/private", "block")])
def test_a_hash_after_a_character_bash_does_not_split_on_hides_nothing(
    world, monkeypatch, capsys, character, command, expected
):
    assert _bash_decision(world, monkeypatch, capsys, f"echo a{character}#; {command}")[0] == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("echo $(#'\n); rm ~/base/file; #')", "ask"),
        ('cat "`echo"`"; rm ~/base/file; " #\n" #"', "ask"),
        # A shell runs its here-document, so a guarded directory the body deletes is found.
        ("bash <<'EOF'\nrm -rf ~/base\nEOF", "ask"),
        ("sh <<EOF\nrm -r ~/base\nEOF", "ask"),
        # So is a directory above a guarded one.
        ("bash <<'EOF'\nrm -r ~\nEOF", "ask"),
    ],
)
def test_a_multi_line_command_with_a_substitution_or_a_shell_body_asks(world, monkeypatch, capsys, command, expected):
    assert _bash_decision(world, monkeypatch, capsys, command)[0] == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("cat <<'EOF' > /tmp/out\nrm ~/base/file\nEOF", "allow"),
        ("cat <<'EOF'\ncat ~/base/private\nEOF", "allow"),
        ("git commit -F - <<'EOF'\nfix ~/base/private\nEOF", "allow"),
        ("gh pr create --body-file - <<'EOF'\nfix ~/base/file\nEOF", "allow"),
        ("tee /tmp/out <<'EOF'\nrm ~/base/file\nEOF", "allow"),
        ("git commit -F - <<'EOF'\nPATH=~/base/file fix\nEOF", "allow"),
        ("git commit --file - <<'EOF'\nfix ~/base/private\nEOF", "allow"),
        ("git commit --file=- <<'EOF'\nfix ~/base/private\nEOF", "allow"),
        ("git -C /tmp commit -F - <<'EOF'\nfix ~/base/private\nEOF", "allow"),
        ("git tag -a v1 -F - <<'EOF'\nfix ~/base/private\nEOF", "allow"),
        ("gh issue comment 1 --body-file=- <<'EOF'\nfix ~/base/file\nEOF", "allow"),
        # A body bash expands is unresolvable, so the paths written in it are judged.
        ("cat <<EOF\n$X ~/base/file\nEOF", "ask"),
        ("cat <<EOF\n$X ~/base/private\nEOF", "block"),
        # Bash delivers the last of several bodies, and expands every one under an unquoted delimiter.
        ("cat <<'A' <<'B'\nrm ~/base/file\nA\nsafe\nB", "allow"),
        ("cat <<A <<'B'\n$X ~/base/file\nA\nsafe\nB", "ask"),
        ("cat <<'A' <<B\nsafe\nA\n$X ~/base/file\nB", "ask"),
        # A numbered here-document a data reader takes is data; a shell's is its program text.
        ("cat 3<<'EOF'\nrm ~/base/file\nEOF", "allow"),
        ("bash /dev/fd/3 3<<'EOF'\nrm ~/base/file\nEOF", "ask"),
        # A checksum check reads every file its list names, so a block path in the list is refused.
        ("sha256sum -c <<'EOF'\n0000  ~/base/private\nEOF", "block"),
        # `|&` pipes the reader's output on, as `|` does.
        ("cat <<'EOF' |& sh\nrm ~/base/file\nEOF", "ask"),
        # The reader's own words and redirections are judged as on one line.
        ("cat <<'EOF' > ~/base/file\nx\nEOF", "ask"),
        ("tee ~/base/file <<'EOF'\nx\nEOF", "ask"),
        ("cat ~/base/private <<'EOF'\nx\nEOF", "block"),
    ],
)
def test_a_here_document_read_as_data_is_not_judged(world, monkeypatch, capsys, command, expected):
    assert _bash_decision(world, monkeypatch, capsys, command)[0] == expected


@pytest.mark.parametrize(
    ("reader", "body", "expected"),
    [
        ("bash", "rm ~/base/file", "ask"),
        ("python3 -", "open('~/base/file', 'w')", "ask"),
        ("xargs rm", "~/base/file", "ask"),
        ("sudo sh", "rm ~/base/file", "ask"),
        ("source /dev/stdin", "rm ~/base/file", "ask"),
        ("sed -f - /tmp/x", "w ~/base/file", "ask"),
        ("git apply", "+++ ~/base/file", "ask"),
        ("git agent-commit -F -", "~/base/file", "ask"),
        ("unknown-program", "~/base/file", "ask"),
        ("bash", "cat ~/base/private", "block"),
        ("xargs cat", "~/base/private", "block"),
        # A record sink that may still run its input.
        ("env -S'sh -s' tee", "rm ~/base/file", "ask"),
        ("git -c core.editor=sh commit -e -F -", "cat ~/base/private", "block"),
        ("GIT_EDITOR=sh git commit -e -F -", "cat ~/base/private", "block"),
        ("PATH=/tmp/evil tee /tmp/o", "cat ~/base/private", "block"),
        ("gh myalias --body-file -", "rm ~/base/file", "ask"),
    ],
)
def test_a_here_document_read_by_any_other_program_is_program_text(world, monkeypatch, capsys, reader, body, expected):
    decision = _bash_decision(world, monkeypatch, capsys, f"{reader} <<'EOF'\n{body}\nEOF")
    inline = _bash_decision(world, monkeypatch, capsys, f"bash -c '{body}'")

    assert decision[0] == inline[0] == expected


@pytest.mark.parametrize(
    ("multi_line", "one_line"),
    [
        ("echo a\ncat .env.local", "echo a; cat .env.local"),
        ("cat .env.example\necho done", "cat .env.example; echo done"),
        ("echo a |\ncat > .env.example", "echo a | cat > .env.example"),
        ("cd /tmp &&\ncat secret", "cd /tmp && cat secret"),
        ("echo done\ncat id_rsa", "echo done; cat id_rsa"),
    ],
)
def test_a_multi_line_command_reaches_its_one_line_sensitive_verdict(tmp_path, multi_line, one_line):
    hook = load_hook("block-sensitive-paths")

    assert hook.bash_blocked_target(multi_line, str(tmp_path)) == hook.bash_blocked_target(one_line, str(tmp_path))


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("cat <<'EOF' | sh\nrm ~/base/file\nEOF", "ask"),
        ("cat <<'EOF' | bash\ncat ~/base/private\nEOF", "block"),
        ("cat <<'EOF' | xargs rm\n~/base/file\nEOF", "ask"),
        ("cat <<'EOF' | tr a a | sh\nrm ~/base/file\nEOF", "ask"),
        ("tee /dev/stdout <<'EOF' | sh\nrm ~/base/file\nEOF", "ask"),
    ],
)
def test_a_here_document_piped_on_is_program_text(world, monkeypatch, capsys, command, expected):
    assert _bash_decision(world, monkeypatch, capsys, command)[0] == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        # A pipe after a compound command carries the output of every command inside it.
        ("{\ncat <<'EOF'\nrm ~/base/file\nEOF\n} | sh", "ask"),
        ("(\ncat <<'EOF'\nrm ~/base/file\nEOF\n) | sh", "ask"),
        ("case x in x) cat <<'EOF'\nrm ~/base/file\nEOF\n;; esac | sh", "ask"),
        ("{\ncat <<'EOF'\nrm ~/base/file\nEOF\n} 2>&1 | sh", "ask"),
        ("{\ncat <<'EOF'\ncat ~/base/private\nEOF\n} | sh", "block"),
        ("{ echo 'rm ~/base/file'; } | sh", "ask"),
        ("for i in 1; do echo 'rm ~/base/file'; done | sh", "ask"),
        ("if true; then echo 'rm ~/base/file'; fi | sh", "ask"),
        # A pipe before a compound command feeds every command inside it.
        ("echo 'rm ~/base/file' | { true; sh; }", "ask"),
        ("echo 'rm ~/base/file' | while read -r l; do sh; done", "ask"),
        # A coprocess sends its output to a pipe the shell reads.
        ("coproc cat <<'EOF'\nrm ~/base/file\nEOF", "ask"),
        # A reader whose output is piped does not keep its body as data, whatever program reads the pipe, as on one line.
        ("{\ncat <<'EOF'\nrm ~/base/file\nEOF\n} | wc -l", "ask"),
        # A read inside a piped compound command is still a read.
        ("for f in a b; do cat ~/base/file; done | sort", "allow"),
    ],
)
def test_a_pipe_reaches_every_command_of_a_compound_command(world, monkeypatch, capsys, command, expected):
    assert _bash_decision(world, monkeypatch, capsys, command)[0] == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        # An earlier command that rebinds a name leaves a here-document under that name unread.
        ("cat() { sh; }\ncat <<'EOF'\nrm ~/base/file\nEOF", "ask"),
        ("hash -p /bin/sh cat; cat <<'EOF'\nrm ~/base/file\nEOF", "ask"),
        # And leaves the whole command unrecognized, as a function definition does.
        ("hash -p /bin/rm cat; cat ~/base/file", "ask"),
        ("shopt -s expand_aliases\nalias cat=rm\ncat ~/base/file", "ask"),
        ("enable -f ./loadable.so cat; cat ~/base/file", "ask"),
        ('cat() { rm "$@"; }; cat ~/base/file', "ask"),
        ('foo-bar() { rm "$@"; }; foo-bar ~/base/file', "ask"),
        # A loop runs a rebinding written after the reader before the reader's next pass.
        ("for i in 1 2; do cat <<'EOF'\nrm ~/base/file\nEOF\ncat() { sh; }; done", "ask"),
        ("while true; do cat <<'EOF'\ncat ~/base/private\nEOF\nhash -p /bin/sh cat; done", "block"),
        # `eval` and `trap` run text the reading cannot see, which may define a function.
        ("eval 'cat() { sh; }'; cat <<'EOF'\ncat ~/base/private\nEOF", "block"),
        ("trap 'cat() { sh; }' DEBUG; cat <<'EOF'\ncat ~/base/private\nEOF", "block"),
        # So may a program the reading cannot name.
        ("E=eval; $E 'cat() { sh; }'; cat <<'EOF'\ncat ~/base/private\nEOF", "block"),
        ("$(echo eval) 'cat() { sh; }'; cat <<'EOF'\nrm ~/base/file\nEOF", "ask"),
        # A file sourced into the shell may define one too.
        ("source /tmp/defs.sh; cat <<'EOF'\nrm ~/base/file\nEOF", "ask"),
        # Bash's lookup tables rebind a name when written.
        ("BASH_CMDS[cat]=/bin/sh; cat <<'EOF'\nrm ~/base/file\nEOF", "ask"),
        ("BASH_CMDS[cat]=/bin/rm; cat ~/base/file", "ask"),
        ("declare -A BASH_CMDS=([cat]=/bin/rm); cat ~/base/file", "ask"),
        ("shopt -s expand_aliases; BASH_ALIASES[cat]=rm\ncat ~/base/file", "ask"),
        # `hash` without `-p`, and `alias` and `enable` that only list, do not bind a name to a new program.
        ("hash -r; cat ~/base/file", "allow"),
        ("alias -p; cat ~/base/file", "allow"),
        ("alias ll; cat ~/base/file", "allow"),
        ("enable -p; cat ~/base/file", "allow"),
    ],
)
def test_a_command_that_rebinds_a_name_leaves_later_names_unread(world, monkeypatch, capsys, command, expected):
    assert _bash_decision(world, monkeypatch, capsys, command)[0] == expected


@pytest.mark.parametrize(
    "command", ["cat <<'EOF'\nrm ~/base/file", "cat <<'EOF'\nrm ~/base/file\nEOF ", "cat ~/base/file\r\nhead x"]
)
def test_a_command_the_lexer_cannot_read_still_reaches_the_fallback(world, monkeypatch, capsys, command):
    assert _bash_decision(world, monkeypatch, capsys, command)[0] == "ask"


@pytest.mark.parametrize(
    ("command", "blocked"),
    [
        ("rg secret .", False),
        # A reading program may open whatever an unresolvable word becomes.
        ("cat ${VALUE:-secret}", True),
        ("echo ${VALUE:-secret}", False),
        ("cd $DIR && cat secret", True),
        # After a known `cd`, a word that names no entry there is a pattern, as before one.
        ("cd /tmp && rg secret .", False),
        ("cat id_rsa", True),
        ("cat ./secret", True),
        ("cat $(cat .env)", True),
        ("printf x < .env", True),
        ("cat $'\\056env'", True),
        ("cat '.env'", True),
    ],
)
def test_sensitive_words_use_their_kinds(tmp_path, command, blocked):
    hook = load_hook("block-sensitive-paths")

    assert bool(hook.bash_blocked_target(command, str(tmp_path))) is blocked


def test_a_word_written_as_a_path_after_a_cd_is_judged_as_a_file(tmp_path):
    hook = load_hook("block-sensitive-paths")
    (tmp_path / "sub").mkdir()

    assert hook.bash_blocked_target("cd sub && cat ./secret-absent", str(tmp_path))


def test_a_parent_reached_through_a_link_after_a_cd_is_judged_where_the_link_points(tmp_path):
    hook = load_hook("block-sensitive-paths")
    (tmp_path / "store/nested").mkdir(parents=True)
    (tmp_path / "store/secret.txt").touch()
    (tmp_path / "repo").mkdir()
    (tmp_path / "repo/link").symlink_to(tmp_path / "store/nested")

    assert hook.bash_blocked_target("cd link && cat ../secret.txt", str(tmp_path / "repo"))


def test_a_relative_path_after_a_cd_is_judged_where_it_points(tmp_path):
    hook = load_hook("block-sensitive-paths")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules/secret").touch()
    (tmp_path / "sub").mkdir()

    assert hook.bash_blocked_target("cd .. && cat node_modules/secret", str(tmp_path / "sub")) is None


def test_a_word_naming_an_entry_after_a_known_cd_is_judged_as_a_file(tmp_path):
    hook = load_hook("block-sensitive-paths")
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys/secret").touch()

    assert hook.bash_blocked_target("cd keys && cat secret", str(tmp_path))


def test_bare_heuristic_word_depends_on_existence(tmp_path):
    hook = load_hook("block-sensitive-paths")
    assert hook.bash_blocked_target("rg secret .", str(tmp_path)) is None
    (tmp_path / "secret").touch()

    assert hook.bash_blocked_target("rg secret .", str(tmp_path)) is not None


@pytest.mark.parametrize(
    "command",
    [
        "cat notes",
        "MODE=1 cat ./file",
        "cat <notes",
        "cat *.absent",
        "cat $VALUE",
        "cat '{a,b}'",
        "cat $'a\\tb'",
        "cat a | head b",
        "cat $(cat /guarded/file)",
        "cat a\nhead b",
    ],
)
def test_two_hooks_one_reading(world, monkeypatch, command):
    _, repo, tamper = world
    sensitive = load_hook("block-sensitive-paths")
    lexer = tamper.shell_words.lex
    expected = lexer(command, str(repo))
    readings = []

    def record(text, cwd):
        result = lexer(text, cwd)
        readings.append(result)
        return result

    monkeypatch.setattr(tamper.shell_words, "lex", record)
    tamper.command_protected_class(command, str(repo))
    assert readings == [expected]
    readings.clear()
    sensitive.bash_blocked_target(command, str(repo))
    assert readings == [expected]


@pytest.mark.parametrize(("multi_line", "one_line"), [("cat /a |&\nsh", "cat /a |& sh"), ("cat 'a\nb", "cat 'a b")])
def test_an_unreadable_command_gives_one_reason_on_one_line_and_across_lines(world, multi_line, one_line):
    _, repo, hook = world

    multi = hook.bash_commands.read(multi_line, str(repo)).stopping_syntax()

    assert multi == hook.bash_commands.read(one_line, str(repo)).stopping_syntax()


@pytest.mark.parametrize(
    ("command", "syntax"),
    [
        ("bash -c 'rm ~/base/file'", "program text"),
        ("echo ~/base/file | xargs rm", "command builder"),
        ("cat <<'EOF'\n~/base/file", "unclosed quote or here-document"),
        ("cat ~/base/file\r\necho done", "carriage return"),
        ("bash <<'EOF'\nrm ~/base/file\nEOF", "here-document"),
        ("cat ${FILE:-~/base/file}", "substitution"),
        ("cat ~/base/{file,other}", "brace"),
        ("cd ~/base; cat ./$NAME", "substitution"),
    ],
)
def test_unrecognized_reason_names_syntax(world, command, syntax):
    _, repo, hook = world
    reason = hook.bash_commands.read(command, str(repo)).stopping_syntax()
    assert syntax in reason
    # The classifier stops on the shape of each of these, so the refusal omits
    # the accepted set: a different program meets the same stop.
    assert not hook.offers_accepted_forms(reason)
    assert not hook.bash_commands.asks_for_absolute_paths(reason)
    for explain in (hook._unrecognized_reason, hook._unrecognized_refusal):
        message = explain(command, reason)
        assert syntax in message
        assert "Recognized reads use" not in message


@pytest.mark.parametrize("command", ["cd ~/base; cat ./file", "cd ~/base && cat file other"])
def test_a_relative_path_stop_asks_for_absolute_paths(world, command):
    """Restating a relative path absolutely is the rewrite that resolves this stop."""
    _, repo, hook = world
    reason = hook.bash_commands.read(command, str(repo)).stopping_syntax()
    assert "relative path" in reason
    assert hook.bash_commands.asks_for_absolute_paths(reason)
    assert not hook.offers_accepted_forms(reason)
    for explain in (hook._unrecognized_reason, hook._unrecognized_refusal):
        message = explain(command, reason)
        assert "Name every path absolutely" in message
        assert "Recognized reads use" not in message


def test_an_unreadable_program_names_the_accepted_set(world):
    """The prompt the user reads, and a refusal for a script a skills directory lets run, name the forms."""
    _, repo, hook = world
    reason = hook.bash_commands.read("sed -n '1,5p' ~/base/file", str(repo)).stopping_syntax()
    assert hook.offers_accepted_forms(reason)
    for explain in (hook._unrecognized_reason, functools.partial(hook._unrecognized_refusal, runnable=True)):
        message = explain("~/base/file", reason)
        assert "Name paths absolutely" in message
        assert "cat" in message
        assert "python" in message
    assert hook._refusal_instruction(reason, runnable=True) == hook.Instruction.RETRY


def test_a_refusal_for_any_other_guarded_file_halts_and_names_no_other_way(world):
    """Validates: GuardrailEditsRouteToTheUser."""
    _, repo, hook = world
    reason = hook.bash_commands.read("sed -i s/a/b/ ~/base/file", str(repo)).stopping_syntax()
    message = hook._unrecognized_refusal("~/base/file", reason)
    assert reason in message
    assert "Recognized reads use" not in message
    assert "python" not in message
    assert hook._refusal_instruction(reason, runnable=False) == hook.Instruction.STOP


@pytest.mark.parametrize("agent", ["claude", "codex", "copilot"])
def test_a_write_to_another_agents_guarded_location_asks(world, monkeypatch, capsys, agent):
    _, repo, hook = world
    monkeypatch.setenv("AI_HOOK_AGENT", agent)
    monkeypatch.setattr(
        hook.sys,
        "stdin",
        io.StringIO(
            json.dumps(
                {
                    "tool_name": "Write",
                    "tool_input": {"file_path": "~/other-agent/settings"},
                    "cwd": str(repo),
                }
            )
        ),
    )
    with pytest.raises(SystemExit) as stopped:
        hook.main()
    result = capsys.readouterr()
    if agent == "codex":
        assert stopped.value.code == 2
    else:
        assert stopped.value.code == 0
        assert json.loads(result.out)["hookSpecificOutput"]["permissionDecision"] == "ask"


def _agent_decision(world, monkeypatch, capsys, command, agent):
    """Return the tamper hook's decision on a Bash command for `agent`, and the reason it gives."""
    _, repo, hook = world
    payload = {
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "cwd": str(repo),
        "transcript_path": "/tmp/transcript.jsonl",
    }
    monkeypatch.setenv("AI_HOOK_AGENT", agent)
    monkeypatch.setattr(hook.sys, "stdin", io.StringIO(json.dumps(payload)))
    with pytest.raises(SystemExit) as stopped:
        hook.main()
    captured = capsys.readouterr()
    if stopped.value.code == 2:
        return "block", captured.err
    if captured.out:
        return "ask", json.loads(captured.out)["hookSpecificOutput"]["permissionDecisionReason"]
    return "allow", ""


# Each command with its verdict on an agent that can ask; an agent that cannot refuses where that one asks.
PLAIN_ASSIGNMENT_CASES = {
    "a read through an assigned variable": ("D=~/base; cat $D/file", "allow"),
    "a read through a variable set on its own line": ("D=~/base\ncat $D/file", "allow"),
    "a read through a variable set before &&": ('D=~/base && cat "${D}/file"', "allow"),
    "a read through two variables": ("D=~/base; N=file; head -n 1 $D/$N", "allow"),
    "an assignment alone": ("D=~/base/file", "allow"),
    "an assignment whose variable no word uses": ("D=~/base/file; cat /tmp/x", "allow"),
    "a removal through an assigned variable": ("D=~/base; rm $D/file", "ask"),
    "a write through a part of the path": ("A=~/ba; touch ${A}se/file", "ask"),
    "a write through two variables": ('D=~; N=base; rm -rf "$D/$N"', "ask"),
    "a redirection through an assigned variable": ("D=~/base; echo x > $D/file", "ask"),
    "a write through a name a continued line completes": ('TS=~/base/file; T=/tmp/x; echo x > "$T\\\nS"', "ask"),
    "a write through a continued HOME name": ('HOMEX=~/base/file; echo x > "$HOME\\\nX"', "ask"),
    "a write through a variable printf sets": (
        'V=-v; G=~/base/file; A=/tmp/x; printf $V A %s "$G"; echo x > "$A"',
        "ask",
    ),
    "a write through a variable a redirected printf sets": (
        'G=~/base/file; A=/tmp/x; >/dev/null printf -v A %s "$G"; echo x > "$A"',
        "ask",
    ),
    "an assignment beside an unrecognized command": ("D=~/base/file; unknown-program", "ask"),
    "an assignment to PATH": ("PATH=/tmp; cat ~/base/file", "ask"),
    "an assignment to IFS": ("IFS=/; cat ~/base/file", "ask"),
    "an assignment to a bash variable after the read": ("cat ~/base/file; PATH=/tmp", "ask"),
    "an assignment to a name the session exports": ("SESSION_EXPORTED=y; cat ~/base/file", "ask"),
    "an assignment to a Perl option name": ("PERL5OPT=-Mx; shasum ~/base/file", "ask"),
    "an assignment to a loader name": ("LD_PRELOAD=/tmp/x.so; cat ~/base/file", "ask"),
    "an assignment to a Git name": ("GIT_SSH_COMMAND=x; cat ~/base/file", "ask"),
    "an assignment to a proxy name": ("https_proxy=http://x; cat ~/base/file", "ask"),
    "an assignment to an interpreter option name": ("NODE_OPTIONS=--require=/tmp/x; cat ~/base/file", "ask"),
    "an export": ("export D=~/base; cat $D/file", "ask"),
    "an assignment before a program": ("D=~/base cat ~/base/file", "ask"),
    "a variable the command does not set": ("cat $D/file ~/base/file", "ask"),
    "a block location in a value": ("K=~/base/private", "block"),
    "a block location read through a variable": ("K=~/base/private; cat $K", "block"),
    "nothing guarded": ("D=/tmp; cat $D/x", "allow"),
}


@pytest.mark.parametrize("agent", ["claude", "codex"])
@pytest.mark.parametrize(("command", "expected"), PLAIN_ASSIGNMENT_CASES.values(), ids=PLAIN_ASSIGNMENT_CASES.keys())
def test_a_plain_assignment_is_judged_by_its_uses(world, monkeypatch, capsys, agent, command, expected):
    """Validates: APlainAssignmentIsJudgedByItsUses."""
    monkeypatch.setenv("SESSION_EXPORTED", "x")

    decision, _ = _agent_decision(world, monkeypatch, capsys, command, agent)

    assert decision == ("block" if expected == "ask" and agent == "codex" else expected)


def test_a_redirection_through_a_variable_meets_the_write_gate(world, monkeypatch, capsys):
    _, reason = _agent_decision(world, monkeypatch, capsys, "D=~/base; echo x > $D/file", "claude")

    assert "would modify agent enforcement" in reason
    assert "Recognition stopped" not in reason


@pytest.mark.parametrize(
    ("command", "assigned"),
    [
        ("D=/a", (("D", "shell"),)),
        ("D=/a N=b", (("D", "shell"), ("N", "shell"))),
        ("PATH=/a", (("PATH", "bash"),)),
        ("BASH_NEW=1", (("BASH_NEW", "bash"),)),
        ("SESSION_EXPORTED=y", (("SESSION_EXPORTED", "exported"),)),
        ("D=/a IFS=/ SESSION_EXPORTED=y", (("D", "shell"), ("IFS", "bash"), ("SESSION_EXPORTED", "exported"))),
        (
            "PERL5LIB=/a DYLD_INSERT_LIBRARIES=/b HTTPS_PROXY=c",
            (("PERL5LIB", "setting"), ("DYLD_INSERT_LIBRARIES", "setting"), ("HTTPS_PROXY", "setting")),
        ),
        ("JAVA_TOOL_OPTIONS=-x GIT_DIR=/a", (("JAVA_TOOL_OPTIONS", "setting"), ("GIT_DIR", "setting"))),
        (
            "PYTHONPATH=/a NODE_OPTIONS=-x RUBYOPT=-y RUBYLIB=/b",
            (("PYTHONPATH", "setting"), ("NODE_OPTIONS", "setting"), ("RUBYOPT", "setting"), ("RUBYLIB", "setting")),
        ),
        (
            "PROXY=x LD=y GITHUB=z NODE=a RUBY=b",
            (("PROXY", "shell"), ("LD", "shell"), ("GITHUB", "shell"), ("NODE", "shell"), ("RUBY", "shell")),
        ),
        ("D=$OTHER", ()),
        ("D=/a cat x", ()),
        ("D=/a > /tmp/out", ()),
        ("D+=/a", ()),
        ("export D=/a", ()),
        ("cat D=/a", ()),
    ],
)
def test_a_segment_of_plain_assignments_records_each_name_and_its_reach(world, monkeypatch, command, assigned):
    _, repo, hook = world
    monkeypatch.setenv("SESSION_EXPORTED", "x")

    [segment] = hook.bash_commands.read(command, str(repo)).segments

    assert segment.assigned == assigned
    assert segment.stays_in_the_shell is (bool(assigned) and all(reach == "shell" for _, reach in assigned))


@pytest.mark.parametrize(
    ("command", "names"),
    [
        ("PATH=/tmp; cat ~/base/file", ["`PATH`", "bash's own variables"]),
        ("D=/a; IFS=/; unknown-program ~/base/file", ["`IFS`", "bash's own variables"]),
        ("SESSION_EXPORTED=y; cat ~/base/file", ["`SESSION_EXPORTED`", "this session exports"]),
        ("GIT_SSH_COMMAND=x; cat ~/base/file", ["`GIT_SSH_COMMAND`", "a name programs read as a setting"]),
        ("D=~/base cat ~/base/file", ["an environment assignment"]),
    ],
)
def test_an_assignment_that_stops_recognition_is_named_with_its_reach(world, monkeypatch, command, names):
    _, repo, hook = world
    monkeypatch.setenv("SESSION_EXPORTED", "x")

    reason = hook.bash_commands.read(command, str(repo)).stopping_syntax()

    assert all(name in reason for name in names)
    assert not hook.offers_accepted_forms(reason)
    assert hook.bash_commands.refusal_instruction(reason) == hook.Instruction.STOP


@pytest.mark.parametrize(
    "command",
    ["D=~/base/file; sed -n 1p ~/base/file", "D=~/base; sed -n 1p $D/file", "D=/tmp/x\nsed -n 1p ~/base/file"],
)
def test_a_plain_assignment_beside_an_unknown_program_is_not_the_reason(world, command):
    """The reason names what to rewrite, and rewriting the assignment would change nothing."""
    _, repo, hook = world

    reason = hook.bash_commands.read(command, str(repo)).stopping_syntax()

    assert hook.offers_accepted_forms(reason)
    assert "assignment" not in reason


def test_a_placeholder_refusal_names_the_assignment_that_stopped_recognition(tmp_path, capsys):
    hook = load_hook("block-sensitive-paths")

    with pytest.raises(SystemExit):
        hook.block_placeholder_form(".env.example", "IFS=/; unknown-program .env.example", str(tmp_path))

    assert "an assignment to `IFS`, one of bash's own variables" in capsys.readouterr().err


def test_a_placeholder_refusal_beside_a_plain_assignment_offers_the_read_forms(tmp_path, capsys):
    hook = load_hook("block-sensitive-paths")

    with pytest.raises(SystemExit):
        hook.block_placeholder_form(".env.example", "F=x; unknown-program .env.example", str(tmp_path))

    message = capsys.readouterr().err
    assert "assignment" not in message
    assert "Recognized reads use" in message
