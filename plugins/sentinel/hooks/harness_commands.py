"""Find a supported harness's own plugin commands and session switches in a Bash command.

A harness switches a plugin off through its own records, so these commands name
no path a declaration covers. `tool-vocabulary.toml` names them per harness.
The program is found wherever `bash_commands.nesting` finds a command: in every
segment, past the wrappers `bash_commands.invoked` knows, in the commands
`xargs`, `find`, and `watch` run, and in program text the command passes to a
shell or `eval`, up to `bash_commands.NESTING_LIMIT` levels deep. Code in
another language, such as `python3 -c`, is not read. A program word that does
not resolve, such as a variable, is not found. In text that has no reading,
such as a here-string, each harness program among the words is found.
"""

from __future__ import annotations

from collections.abc import Iterator
import os
import re

import bash_commands
from guarded_paths import HOME, TOOL_VOCABULARY, HarnessCommands, expand_user, spellings
import shell_words
from shell_words import Word

# A settings file larger than this is read in part.
_SETTINGS_READ_LIMIT = 1_000_000


def _harness_runs(found: bash_commands.Nesting) -> Iterator[tuple[HarnessCommands, list[Word]]]:
    """Yield each run of a harness: its table and the arguments after the program.

    In a command that has no reading, every word can be the program, and the words after it are its arguments.
    """
    for words in found.invocations:
        if (table := _harness(words[0])) is not None:
            yield table, words[1:]
    for command in found.unread:
        for index, word in enumerate(command):
            if (table := _harness(word)) is not None:
                yield table, command[index + 1 :]


def _harness(word: Word) -> HarnessCommands | None:
    """Return the table of the harness `word` names as its program, if it names one."""
    name = bash_commands.program_name(word.value)
    return next((table for table in TOOL_VOCABULARY.harness_commands.values() if name == table.program), None)


def plugin_maintenance(found: bash_commands.Nesting) -> str | None:
    """Return the harness command `found` runs that can switch off, remove, or replace a plugin.

    A sequence matches anywhere after the program, so an option value before the
    subcommand does not hide it; a false match asks, and asking is the safe side.
    """
    for table, arguments in _harness_runs(found):
        values = [table.aliases.get(word.value, word.value) for word in arguments]
        for sequence in table.maintenance:
            window = _window(sequence, values)
            if window is not None:
                return " ".join((table.program, *window))
    return None


def _window(sequence: tuple[str, ...], values: list[str]) -> list[str] | None:
    """Return the run of `values` that `sequence` matches, a `*` matching any one word."""
    for start in range(len(values) - len(sequence) + 1):
        window = values[start : start + len(sequence)]
        if all(expected in {"*", value} for expected, value in zip(sequence, window, strict=True)):
            return window
    return None


def session_switch(found: bash_commands.Nesting, cwd: str | None) -> str | None:
    """Return the switch with which `found` starts a harness session without its hooks or from another configuration.

    A change to a variable anywhere in the command counts, including an `export`, a
    bare assignment, or a removal in another segment; the harness's own arguments do not.
    """
    runs = list(_harness_runs(found))
    harness_word_ids = {id(word) for _, harness_arguments in runs for word in harness_arguments}
    read = [
        [word for word in segment.words if id(word) not in harness_word_ids]
        for each in found.readings
        for segment in each.segments
    ]
    # In text with no reading any word can be a harness, so a path such as `/tmp/claude` would claim the
    # assignment after it as its own argument; no word there is dropped, and a false match refuses.
    unread = [list(command) for command in found.unread]
    for table, harness_arguments in runs:
        switch = _environment_change(table, read, unread) or _switched(table, harness_arguments, cwd)
        if switch is not None:
            return switch
    return None


# A value the command text and the hook's environment do not settle.
_UNSETTLED = object()
_REFERENCE = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")
# What is left of an expansion or of quoting after the variable references are replaced.
_UNRESOLVED = frozenset("$`{}*?[]'\"\\")
_CLEARS_THE_ENVIRONMENT = frozenset({"-", "-i", "--ignore-environment"})


def _assigned_name(word: Word) -> str | None:
    """Return the variable an assignment-shaped word names, whatever kind of assignment it is."""
    if not shell_words.is_assignment(word.value):
        return None
    return word.value.partition("=")[0].rstrip("+").partition("[")[0]


def _removals(words: list[Word]) -> Iterator[tuple[str | None, str]]:
    """Yield each variable `unset` or `env` removes among one command's words, `None` for every variable.

    Every word after the program is read, not only its options, so a removal
    behind an option that takes a value is found; a false match refuses.
    """
    for index, word in enumerate(words):
        program = bash_commands.program_name(word.value)
        arguments = [each.value for each in words[index + 1 :]]
        if program == "unset":
            yield from ((name, f"unset {name}") for name in arguments if not name.startswith("-"))
        elif program == "env":
            yield from _env_removals(arguments)


def _env_removals(arguments: list[str]) -> Iterator[tuple[str | None, str]]:
    """Yield what `env` removes: `-u NAME` and `--unset=NAME` one variable, `-i` and `-` all of them."""
    for index, word in enumerate(arguments):
        following = arguments[index + 1] if index + 1 < len(arguments) else ""
        if word in _CLEARS_THE_ENVIRONMENT:
            yield None, f"env {word}"
        elif word == "--unset" and following:
            yield following, f"env {word} {following}"
        elif word.startswith("--unset="):
            yield word.partition("=")[2], f"env {word}"
        elif re.fullmatch(r"-[A-Za-z]\S*", word):
            # A group of short options: `i` clears, and `u` takes the rest of the word or the next word.
            before, unsets, name = word[1:].partition("u")
            if "i" in before:
                yield None, f"env {word}"
            if unsets and (name or following):
                yield name or following, f"env {word}" + ("" if name else f" {following}")


def _assigned_value(word: Word, table: HarnessCommands, changed: set[str] | None, *, raw: bool) -> object:
    """Return the value an assignment gives its variable, or `_UNSETTLED`.

    A reference to a variable resolves against the hook's environment, unless
    the command changes that variable and it is not one of the harness's own:
    a change to one of those is judged by itself, so its value still holds
    where the command is not refused. `changed` is `None` when the command
    clears the environment. `raw` marks a word of text that has no reading.
    """
    name, _, text = word.value.partition("=")
    if name.endswith("+") or "[" in name:
        return _UNSETTLED
    if word.kind != "unresolvable" and not raw:
        return text
    judged = {*table.switch_variables, *table.location_variables}

    def referenced(match: re.Match[str]) -> str:
        variable = match.group(1) or match.group(2)
        if changed is None or variable not in os.environ or (variable in changed and variable not in judged):
            raise KeyError(variable)
        return os.environ[variable]

    try:
        text = _REFERENCE.sub(referenced, text)
    except KeyError:
        return _UNSETTLED
    if _UNRESOLVED & set(text) or (text.startswith("~") and text != "~" and not text.startswith("~/")):
        return _UNSETTLED
    return expand_user(text, HOME)


def _effective(table: HarnessCommands, name: str, value: str | None) -> str | None:
    """Return what a variable amounts to: a switch's value, or the directory a location variable has read.

    An unset location variable reads its recorded default, and is `None` where none is recorded.
    """
    if name in table.switch_variables:
        return value
    if value is None:
        value = table.location_variables[name] or None
    return None if value is None else os.path.normpath(expand_user(value, HOME))


def _differs(table: HarnessCommands, name: str, value: object) -> bool:
    """Return whether `value` gives `name` another effective value than the hook's environment does."""
    if value is _UNSETTLED:
        return True
    ours = _effective(table, name, os.environ.get(name))
    theirs = _effective(table, name, value)  # type: ignore[arg-type]
    if ours is None or theirs is None or name in table.switch_variables:
        return ours != theirs
    return not set(spellings(ours)) & set(spellings(theirs))


def _environment_change(table: HarnessCommands, read: list[list[Word]], unread: list[list[Word]]) -> str | None:
    """Return a change that gives one of the harness's variables another effective value than the session has.

    Each assignment and each removal is judged by itself, wherever it stands,
    so a command that changes a variable and restores it is refused too.
    """
    judged = {*table.switch_variables, *table.location_variables}
    commands = [(words, False) for words in read] + [(words, True) for words in unread]
    removals = [removal for words, _ in commands for removal in _removals(words)]
    changed: set[str] | None = None
    if all(name is not None for name, _ in removals):
        assigned = {name for words, _ in commands for word in words if (name := _assigned_name(word)) is not None}
        changed = assigned | {name for name, _ in removals if name is not None}
    for words, raw in commands:
        for word in words:
            name = _assigned_name(word)
            if name in judged and _differs(table, name, _assigned_value(word, table, changed, raw=raw)):
                return word.value
    for name, spelling in removals:
        if any(_differs(table, each, None) for each in (judged if name is None else judged & {name})):
            return spelling
    return None


def _switched(table: HarnessCommands, arguments: list[Word], cwd: str | None) -> str | None:
    """Return an option among the arguments that switches the hooks off, up to a `--`."""
    for index, word in enumerate(arguments):
        if word.value == "--":
            break
        switch = _switch_named(table, word.value) or _switch_with_value(table, arguments, index, cwd)
        if switch is not None:
            return switch
    return None


def _switch_named(table: HarnessCommands, word: str) -> str | None:
    """Return the switch `word` names, alone or with a value attached."""
    for switch in table.switches:
        if word == switch or _attached_value(switch, word) is not None:
            return switch
    return None


def _switch_with_value(table: HarnessCommands, arguments: list[Word], index: int, cwd: str | None) -> str | None:
    """Return the value switch at `arguments[index]` whose value, or the file it names, switches the hooks off."""
    for switch, pattern in table.value_switches.items():
        value = _switch_value(switch, arguments, index)
        if value is not None and (pattern.search(value) or pattern.search(_file_text(value, cwd))):
            return f"{switch} {value}"
    return None


def _switch_value(switch: str, arguments: list[Word], index: int) -> str | None:
    """Return the value `arguments[index]` gives `switch`: the next word, after `=`, or attached to a short option."""
    word = arguments[index].value
    if word == switch:
        return arguments[index + 1].value if index + 1 < len(arguments) else None
    return _attached_value(switch, word)


def _attached_value(switch: str, word: str) -> str | None:
    """Return the value `word` attaches to `switch`: after `=` on a long option, or after a short option's letter."""
    if switch.startswith("--"):
        return word[len(switch) + 1 :] if word.startswith(f"{switch}=") else None
    if len(switch) == 2 and word.startswith(switch) and len(word) > 2:
        return word[2:]
    return None


def _file_text(value: str, cwd: str | None) -> str:
    """Return the text of the file a switch value names, or `""` where it names none the hook can read."""
    path = os.path.expanduser(value)
    if not os.path.isabs(path):
        if cwd is None:
            return ""
        path = os.path.join(cwd, path)
    # A device or a pipe could block the read, so only a regular file is opened.
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read(_SETTINGS_READ_LIMIT)
    except OSError:
        return ""
