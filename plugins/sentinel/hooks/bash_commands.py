"""Classify a lexed Bash command: what it reads, what it runs, what it destroys.

`shell_words` produces the words; this module reads them. It applies no policy
and judges no path, so a caller supplies the declarations that decide whether a
named path matters.

`read()` classifies in one pass, and `Reading.stopping_syntax()` reports from
that same pass why the command was not recognized. A second pass would let the
two disagree and name a reason the classifier never reached.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
import re
from typing import Literal

from hook_response import Instruction
import shell_words
from shell_words import Segment, Word

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_DESCRIPTOR = re.compile(r"(?:[0-9]+-?|-)")

# Allow utilities that only read the files their words name; exclude helper
# execution and write-capable options. `echo` and `printf` are harmless
# separators.
READ_ONLY_UTILITIES = frozenset(
    {
        "basename", "cat", "cksum", "column", "comm", "cut", "diff", "dirname",
        "du", "echo", "egrep", "fgrep", "file", "find", "fold", "grep", "head",
        "jq", "ls", "md5sum", "nl", "od", "printf", "readlink", "realpath",
        "rev", "rg", "sha1sum", "sha256sum", "shasum", "sort", "stat", "strings",
        "tail", "tr", "wc",
    }
)  # fmt: skip

# Options that make one of the above write, run something, load a program or
# module, or read files named in a list, from a file or standard input, rather
# than in its words, as (short
# letters, whole tokens). A letter is sought anywhere in a cluster, so `-no`
# catches `-o`.
WRITE_OPTIONS = {
    # A checksum check reads every file its list names.
    "cksum": ("c", ("--check",)),
    "md5sum": ("c", ("--check",)),
    "sha1sum": ("c", ("--check",)),
    "sha256sum": ("c", ("--check",)),
    "shasum": ("c", ("--check",)),
    "du": ("", ("--files0-from",)),
    # A program file or a library path lets jq load a module its words do not name.
    "jq": ("fL", ("--from-file", "--library-path")),
    "find": (
        "",
        ("-delete", "-exec", "-execdir", "-ok", "-okdir", "-fls", "-fprint",
         "-fprint0", "-fprintf", "-files0-from"),
    ),
    "file": ("zZCf", ("--uncompress", "--uncompress-noreport", "--compile", "--files-from")),
    "rg": ("z", ("--pre", "--search-zip", "--hostname-bin")),
    "sort": ("oT", ("--output", "--temporary-directory", "--compress-program", "--files0-from")),
    "wc": ("", ("--files0-from",)),
}  # fmt: skip

# These read further arguments, and so further file names, from the file an
# argument starting with `@` names.
RESPONSE_FILE_UTILITIES = frozenset({"strings"})

# A jq program that holds one of these loads a file from the module search path.
_JQ_MODULE_DIRECTIVE = re.compile(r"\b(?:import|include)\b")

# The recognized reads that take only content from standard input, never file
# names, arguments, or a program, so a here-document they read is data. A
# recognized read keeps a here-document as data only when it is listed here.
DATA_READERS = frozenset(
    {
        "cat", "cksum", "column", "cut", "egrep", "fgrep", "fold", "grep",
        "head", "md5sum", "nl", "od", "rev", "sha1sum", "sha256sum", "shasum",
        "sort", "tail", "tr", "wc",
    }
)  # fmt: skip

# For these commands, the specified option must come first.
REQUIRED_FIRST_OPTION = {"rg": "--no-config"}

INTERPRETERS = frozenset(
    {
        "bash", "deno", "node", "perl", "python", "python3", "ruby", "Rscript",
        "sh", "uv", "uvx", "zsh",
    }
)  # fmt: skip

# `program_name` folds case, so a folded name is matched against folded entries such as `rscript`.
_FOLDED_INTERPRETERS = frozenset(name.casefold() for name in INTERPRETERS)

# These options pass program text to an interpreter.
INLINE_CODE_OPTIONS = frozenset({"-c", "--command", "-e", "--eval", "--exec"})
# Shells whose `-c` code is read. Only those in INTERPRETERS count as running a script.
SHELLS = frozenset({"bash", "csh", "dash", "fish", "ksh", "mksh", "sh", "tcsh", "yash", "zsh"})
_SHELL_CODE_CLUSTER = re.compile(r"-[A-Za-z]*c[A-Za-z]*")
# A shell option word. Any other word after `-c` is read as the code, so a misread asks instead of hiding code.
_SHELL_OPTION = re.compile(r"[-+][A-Za-z]+")
READ_WRAPPERS = frozenset({"time", "timeout", "stdbuf", "setsid"})

# Accept executable files and known script suffixes.
SCRIPT_SUFFIXES = frozenset({".bash", ".cjs", ".js", ".mjs", ".pl", ".py", ".r", ".rb", ".sh", ".ts", ".zsh"})

# A segment holding one of these says less about what it runs than its words do.
# A redirection target is not among them: the command text names it, and a
# caller judges it by direction, an input as a read and an output as a write.
OPAQUE_KINDS = frozenset({"unresolvable", "assignment"})

# Privilege wrappers, with the options that take a value.
_PRIVILEGE_WRAPPERS = {"sudo": {"-u", "-g", "-U", "-h", "-p", "-C", "-D", "-r", "-t"}, "doas": {"-u", "-C"}}
_GIT_VALUE_OPTIONS = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"})
_ACL_FLAG = re.compile(r"^[-+=]a\S*$")
FIND_EXEC_ACTIONS = frozenset({"-exec", "-execdir", "-ok", "-okdir"})
_FIND_ACTIONS = FIND_EXEC_ACTIONS | {"-delete"}
_FIND_LEADING_OPTIONS = frozenset({"-H", "-L", "-P", "-E", "-X", "-d", "-s", "-x"})
_UNZIP_INSPECTS = frozenset({"-l", "-t", "-v", "-Z", "-z", "-Z1"})

# The classifier stops on the program or on the command's shape. Substituting a
# program clears the first; the second stays whatever program runs.
UNKNOWN_PROGRAM = "a command or argument outside the recognized read and run forms"
# A shape stop the agent can resolve: the same command with each path absolute is judged in full.
RELATIVE_PATH = "a relative path after a directory change or without a known directory"
UNREAD_HERE_DOCUMENT = (
    "a here-document read by a program that may act on it: a program other than a data reader "
    f"({', '.join(sorted(DATA_READERS))}) or a record sink, "
    "or one run with an editor option, a wrapper, an assignment, or a pipe"
)


def read_forms() -> str:
    """Describe the reads this module recognizes, for a refusal that offers one."""
    required_first = "".join(
        f" {utility} requires {option} as its first option."
        for utility, option in sorted(REQUIRED_FIRST_OPTION.items())
    )
    return " Recognized reads use: " + ", ".join(sorted(READ_ONLY_UTILITIES)) + "." + required_first


def accepted_forms() -> str:
    """Describe the commands this module reads or runs, for a refusal that offers an alternative."""
    return (
        read_forms()
        + " Existing scripts can run directly or as file arguments to: "
        + ", ".join(sorted(INTERPRETERS))
        + ". A redirection's target is judged by direction: an input as a read, an output as a write. "
        "A variable is read as its value where the command sets it once, in an assignment of literal text "
        "that is a command of its own, before the use. "
        "The classifier rejects an assignment before a program, an assignment to one of bash's own variables, "
        "to a name this session exports, or to a name programs read as a setting, inline code, any other variable, command substitutions, "
        "and brace expansions. "
        "Globs such as `*.md` are checked against their current matches. "
        "Name paths absolutely, especially after a directory change."
    )


def offers_accepted_forms(syntax: str) -> bool:
    """Whether recognition stopped on the program rather than the command's shape."""
    return syntax == UNKNOWN_PROGRAM


def asks_for_absolute_paths(syntax: str) -> bool:
    """Whether recognition stopped only on relative paths whose directory is unknown."""
    return syntax == RELATIVE_PATH


def refusal_instruction(syntax: str) -> Instruction:
    """Choose the instruction a refusal for `syntax` ends with, per `hook-interface` `BlockAIGuidance`."""
    if offers_accepted_forms(syntax):
        return Instruction.RETRY
    if asks_for_absolute_paths(syntax):
        return Instruction.ABSOLUTE_PATH
    return Instruction.STOP


ABSOLUTE_PATH_HINT = " Name every path absolutely; the restated command is judged in full."


def descriptor_redirect(word: Word) -> bool:
    """Whether a redirection operand duplicates or closes a descriptor instead of naming a file."""
    return (word.redirection or "").endswith("&") and _DESCRIPTOR.fullmatch(word.value) is not None


def redirect_writes(word: Word) -> bool:
    """Whether a redirection opens the file it names for writing, as `>`, `>>`, `&>`, and `<>` do.

    The operator decides, not the word's kind: a target the lexer cannot
    resolve is still opened for writing.
    """
    return ">" in (word.redirection or "") and not descriptor_redirect(word)


# A segment of only these and redirections runs nothing; its redirections are its whole effect.
_NO_OP_PROGRAMS = frozenset({":", "true", "exec"})


def only_redirects(segment: list[Word]) -> bool:
    """Return whether a segment does nothing but redirect, as `> file`, `: > file`, and `exec 3> file` do."""
    words = [word for word in segment if word.kind != "redirection target"]
    return not words or (len(words) == 1 and words[0].kind == "command" and words[0].value in _NO_OP_PROGRAMS)


def word_paths(word: Word, cwd: str | None) -> list[str]:
    """Paths named by a word, retaining unresolved text for fragment checks.

    A `here-document` word is input text, so it names no path; a body that
    expands is `unresolvable` and keeps its written paths.
    """
    if descriptor_redirect(word) or word.kind == "here-document":
        return []
    if word.kind == "unresolvable":
        return list(word.paths)
    value = word.value
    candidates = []
    if word.kind in {"path candidate", "redirection target", "pattern"} or (
        word.kind == "command" and any(char in value for char in "/\\~")
    ):
        candidates.append(value)
    if "=" in value and (word.kind in {"option", "assignment"} or shell_words.is_assignment(value)):
        candidates.append(os.path.expanduser(value.split("=", 1)[1]))
    if word.kind == "option" and not value.startswith("--") and len(value) > 2:
        candidates.append(os.path.expanduser(value[2:]))
    return [
        os.path.join(cwd, candidate) if not os.path.isabs(candidate) and cwd is not None else candidate
        for candidate in candidates
    ]


def program_name(value: str) -> str:
    """Return the program a command word names, in lowercase, for a check that a match makes stricter.

    macOS's default filesystem finds a program whatever the case of its name, so `CLAUDE` runs `claude`.
    A check that a match makes looser, such as `read_only`, compares the exact name,
    because on another filesystem a name in another case can be another program.
    """
    return os.path.basename(value).casefold()


def invocation(segment: list[Word], *, read_only: bool = False) -> list[Word]:
    """Find the program after assignments and supported execution wrappers."""
    words = [word for word in segment if not shell_words.leads_as_assignment(word)]
    wrappers = READ_WRAPPERS if read_only else READ_WRAPPERS | {"env", "nice", "command", "exec", "nohup", "builtin"}
    name_of = os.path.basename if read_only else program_name
    while words and name_of(words[0].value) in wrappers:
        if read_only and ("/" in words[0].value or "\\" in words[0].value):
            return []
        wrapper_word = words.pop(0)
        wrapper = name_of(wrapper_word.value)
        operands = {
            "env": _ENV_VALUE_OPTIONS,
            "nice": {"-n", "--adjustment"},
            "exec": {"-a"},
            "timeout": {"-s", "--signal", "-k", "--kill-after"},
            "stdbuf": {"-i", "--input", "-o", "--output", "-e", "--error"},
            "time": {"-f", "--format", "-o", "--output"},
        }.get(wrapper, set())
        while words:
            value = words[0].value
            if value == "--":
                words.pop(0)
                break
            # `env -S` splits its argument into a new command line, so `env` is the program that runs it.
            if wrapper == "env" and _env_split(value) is not None:
                return [wrapper_word, *words]
            if value.startswith("-"):
                if read_only and wrapper == "time" and value not in {"-p", "--portability"}:
                    return []
                words.pop(0)
                if (value in operands or (wrapper == "env" and _env_value_follows(value))) and words:
                    words.pop(0)
            elif wrapper == "env" and shell_words.is_assignment(value):
                words.pop(0)
            else:
                break
        if wrapper == "timeout" and words:
            words.pop(0)
    return words


def program_text(segment: list[Word]) -> list[str]:
    """Extract text the segment runs now, or installs for the shell to run later, including in a command it launches."""
    words = invoked(segment)
    if not words:
        return []
    launched = launched_arguments(words)
    if launched:
        return [text for arguments in launched for text in program_text(arguments)]
    return own_program_text(words)


def own_program_text(words: list[Word]) -> list[str]:
    """Extract the text the program `words` invoke runs itself, not counting a command it launches."""
    name = program_name(words[0].value)
    if name == "su":
        return _su_code(words)
    if name == "trap":
        arguments = words[1:]
        # `--` ends the options, so the body follows it.
        if arguments and arguments[0].value == "--":
            arguments = arguments[1:]
            if not arguments or arguments[0].value == "-":
                return []
        # `trap -p` lists handlers and `trap -` resets them; neither installs a body.
        elif not arguments or arguments[0].value.startswith("-"):
            return []
        return [" ".join(word.value for word in arguments)]
    if name == "eval":
        # `--` ends the options, so the text follows it.
        arguments = words[2:] if words[1:2] and words[1].value == "--" else words[1:]
        return [" ".join(word.value for word in arguments)]
    if name == "env":
        return _env_split_text(words)
    if name == "git":
        programs = []
        for index, word in enumerate(words[1:], 1):
            if words[index - 1].value != "-c":
                continue
            key, _, value = word.value.partition("=")
            # Git reads section and variable names whatever their case.
            key = key.lower()
            if key in {"core.pager", "core.editor", "sequence.editor", "diff.external"}:
                programs.append(value)
            elif key.startswith("alias.") and value.startswith("!"):
                programs.append(value[1:])
        return programs
    if name in SHELLS:
        return _shell_code(words)
    if name not in _FOLDED_INTERPRETERS:
        return []
    return _inline_code(words)


# The `env` options that take a value: GNU `-u`, `-C`, and `-a` and their long names, and BSD `-u` and `-P`.
_ENV_VALUE_OPTIONS = frozenset({"-u", "--unset", "-C", "--chdir", "-a", "--argv0", "-P"})
_ENV_VALUE_LETTERS = frozenset(option[1] for option in _ENV_VALUE_OPTIONS if not option.startswith("--"))


def _env_split(value: str) -> str | None:
    """Return the text an `env` option word attaches to `-S`, "" for none, or `None` when the word holds no `-S`.

    Short options group, as `-iS`, and the letters after the `S` are its value.
    A letter that takes a value ends the group, so `-uS` unsets the variable `S`.
    GNU reads any start of a long option's name that no other option shares, and `--s` is unique to
    `--split-string`.
    """
    name, _, attached = value.removeprefix("--").partition("=")
    if value.startswith("--s") and "split-string".startswith(name):
        return attached
    if value.startswith("--") or not value.startswith("-"):
        return None
    for index, letter in enumerate(value[1:], 1):
        if letter == "S":
            return value[index + 1 :]
        if letter in _ENV_VALUE_LETTERS:
            return None
    return None


def _env_value_follows(value: str) -> bool:
    """Return whether a group of `env` short options ends in one that takes the next word as its value."""
    if value.startswith("--"):
        return False
    letters = value[1:]
    index = next((index for index, letter in enumerate(letters) if letter in _ENV_VALUE_LETTERS), None)
    return index == len(letters) - 1


def _env_split_text(words: list[Word]) -> list[str]:
    """Return the command line `env -S` builds: its argument, split as shell words, then the words after it.

    `env` reads the split words as its own arguments, so the text starts with `env` and an option
    in it, as in `-S'-i claude'`, is read as one.
    """
    for index, word in enumerate(words[1:], 1):
        attached = _env_split(word.value)
        if attached is not None:
            return [" ".join(["env", *([attached] if attached else []), *(each.value for each in words[index + 1 :])])]
    return []


def _shell_code(words: list[Word]) -> list[str]:
    """Extract the code a shell's `-c` passes it, from the words after the options that follow `-c`.

    A shell reads options after `-c` as well as before it, as `bash -c -x '<code>'`
    does, and `--` or `-` ends the options.
    """
    values = [word.value for word in words[1:]]
    for index, value in enumerate(values):
        if value.startswith("--command="):
            return [value.partition("=")[2]]
        if value == "--command":
            return _code_candidates(values[index + 1 :])
        if _SHELL_CODE_CLUSTER.fullmatch(value):
            return _code_candidates(values[index + 1 :], takes_name=_takes_name(value))
    return []


def _code_candidates(values: list[str], *, takes_name: bool = False) -> list[str]:
    """Return the words that may be a shell's code: the first operand, and the name after each `-o` or `-O` before it.

    Shells differ on which options take a name: `bash -O` takes one, and `zsh -O`
    does not, so `zsh` runs the word after it as the code.
    """
    candidates = []
    for index, value in enumerate(values):
        if takes_name:
            candidates.append(value)
            takes_name = False
        elif value in {"--", "-"}:
            return candidates + values[index + 1 : index + 2]
        elif _SHELL_OPTION.fullmatch(value):
            takes_name = _takes_name(value)
        else:
            return [*candidates, value]
    return candidates


def _takes_name(option: str) -> bool:
    """Whether a shell option word holds an option that takes a name, as `-o` and `-O` do in some shell."""
    return not {"o", "O"}.isdisjoint(option[1:])


def _inline_code(words: list[Word]) -> list[str]:
    """Extract the code an interpreter's options pass it inline."""
    programs = []
    for index, word in enumerate(words[1:], 1):
        following = words[index + 1].value if index + 1 < len(words) else None
        option, separator, value = word.value.partition("=")
        if option in INLINE_CODE_OPTIONS:
            code = value if separator else following
        elif not word.value.startswith("--") and word.value[:2] in {"-c", "-e"}:
            code = word.value[2:]
        else:
            code = None
        if code is not None:
            programs.append(code)
    return programs


# Bash's tables of hashed command paths and of aliases; writing either rebinds a name.
_LOOKUP_TABLES = re.compile(r"\bBASH_(?:CMDS|ALIASES)\b")
# Options that make `enable` only list builtins.
_ENABLE_LISTS = frozenset({"-a", "-p", "-s"})


def rebinds_command(segment: Segment) -> bool:
    """Return whether this segment can change which program a command name runs.

    A function definition binds a name to a body; `hash -p` binds it to a path;
    `alias` with a value, or a write to `BASH_CMDS` or `BASH_ALIASES`, rebinds
    it; `enable` swaps a builtin for a program or for one loaded from a file.
    `eval` and `trap` run text this reading cannot see, which may do any of these.
    """
    if segment.defines_function or any(_LOOKUP_TABLES.search(word.value) for word in segment):
        return True
    words = invoked(segment)
    if not words:
        return False
    # A program the reading cannot name, as `$E` or `$(echo eval)` is, may be any
    # of these; `((…))` and `[[ … ]]` run no program.
    if words[0].kind == "unresolvable":
        return not segment.loop_header and not words[0].value.startswith(("((", "[["))
    name, args = words[0].value, words[1:]
    if name == "hash":
        return any(arg.value.startswith("-") and "p" in arg.value for arg in args)
    if name == "alias":
        return any("=" in arg.value for arg in args)
    if name == "enable":
        return not all(arg.value in _ENABLE_LISTS for arg in args)
    # Listing or resetting a trap installs no code.
    return name in {"eval", "trap"} and bool(program_text(segment))


def _su_code(words: list[Word]) -> list[str]:
    """Return the text `su -c` or `su --command` passes to the target user's shell."""
    for index, word in enumerate(words[1:], 1):
        if word.value.startswith("--command="):
            return [word.value.partition("=")[2]]
        if word.value in {"-c", "--command"} and index + 1 < len(words):
            return [words[index + 1].value]
    return []


def _privileged_shell(segment: list[Word]) -> bool:
    """Whether `sudo -s`, `sudo -i`, or `doas -s` starts a shell with no command, which reads its standard input."""
    values = {word.value for word in segment}
    wrapped = any(program_name(value) in _PRIVILEGE_WRAPPERS for value in values)
    return wrapped and bool(values & {"-s", "--shell", "-i", "--login"})


def reads_stdin_program(segment: list[Word]) -> bool:
    """Whether a shell segment takes its program text from standard input."""
    words = invoked(segment)
    if not words:
        return _privileged_shell(segment)
    if program_name(words[0].value) == "su":
        return not _su_code(words)
    if program_name(words[0].value) not in SHELLS:
        return False
    args = words[1:]
    return any(word.value in {"-s", "--stdin", "-"} for word in args) or not any(
        word.kind not in {"option", "redirection target", "here-document"} for word in args
    )


def _builder(segment: Segment) -> bool:
    """Whether the segment builds or runs text this reading cannot see."""
    if rebinds_command(segment):
        return True
    words = invoked(segment)
    if not words:
        return segment.piped_in
    name = program_name(words[0].value)
    if segment.piped_in and (words[0].value != name or name not in READ_ONLY_UTILITIES):
        return True
    if name in {"xargs", "eval"} or program_text(segment):
        return True
    return reads_stdin_program(segment)


def _git_record_sink(args: list[Word]) -> bool:
    """Whether `git` with `args` commits or tags with its message read from standard input.

    `-C` is the only option admitted before the subcommand, since `-c` can set
    an editor or a hook path. After it, `-e`, `--edit`, `-c`, and
    `--reedit-message` open the message in the configured editor, a program
    that may act on it. Any short-option cluster holding `e` or `c`, and any
    long option that abbreviates `--edit` or `--reedit-message`, is refused,
    because git accepts both forms.
    """
    index = 0
    while index < len(args) and args[index].value.startswith("-"):
        if args[index].value != "-C":
            return False
        index += 2
    if index >= len(args) or args[index].value not in {"commit", "tag"}:
        return False
    rest = args[index + 1 :]
    for arg in rest:
        value = arg.value
        if (
            value.startswith("--")
            and value != "--"
            and any(option.startswith(value.split("=", 1)[0]) for option in ("--edit", "--reedit-message"))
        ):
            return False
        if value.startswith("-") and not value.startswith("--") and set(value[1:]) & {"e", "c"}:
            return False
    return _option_value(rest, "-F", "--file") == "-"


def _keeps_here_document_as_data(segment: Segment) -> bool:
    """Whether the segment's program keeps its here-document as data.

    The readers are the data readers run with no option that writes or runs,
    and the sinks that keep their input as a record: `git commit` or `git tag` with `-F -`, `gh pr` or `gh issue`
    with `--body-file -`, and `tee`. The reader is the segment's first word,
    with no assignment or wrapper before it, since either may pick another
    program; and its output does not go to another program.
    """
    if segment.pipes_out or any(word.kind == "assignment" for word in segment):
        return False
    words = [word for word in segment if not word.redirection]
    if not words or words[0].kind != "command":
        return False
    name, args = words[0].value, words[1:]
    if name in DATA_READERS:
        # Whether the reader only reads rests on its own words: the body may expand, and each
        # redirection target is judged by its direction.
        return read_only(words)
    if name == "tee":
        return True
    if name == "git":
        return _git_record_sink(args)
    if name == "gh":
        return bool(args) and args[0].value in {"pr", "issue"} and _option_value(args, "--body-file") == "-"
    return False


def unread_here_document(segments: list[Segment]) -> bool:
    """Return whether any here-document is read by a program that may act on it.

    Such a command has no reading: a caller judges its whole text, the body
    included, as text it cannot lex. In a command that can rebind a name, or
    that sources a file which may, every here-document counts as read by such
    a program: the reader's name does not say which program runs, and a loop
    can run a rebinding written after the reader before the reader's next pass.
    """
    rebound = any(rebinds_command(segment) or _sources(segment) for segment in segments)
    return any(
        any("<<" in (word.redirection or "") for word in segment)
        and (rebound or not _keeps_here_document_as_data(segment))
        for segment in segments
    )


def _sources(segment: Segment) -> bool:
    """Return whether the segment runs a file in the current shell, as `source` and `.` do."""
    words = invoked(segment)
    return bool(words) and words[0].value in {"source", "."}


def read_only(segment: list[Word]) -> bool:
    """Return whether one pipeline segment runs a utility that reads only the files its words name.

    Redirections are left to the caller, which judges each target by direction.
    A here-document body is input, not an argument.
    """
    words = [word for word in segment if word.kind not in {"redirection target", "here-document"}]
    # `invocation` only drops leading words, so one check covers what it returns.
    if any(word.kind in OPAQUE_KINDS for word in words):
        return False
    words = invocation(words, read_only=True)
    if not words:
        return False
    name, *args = words
    # A path-qualified name picks which binary runs.
    if "/" in name.value or "\\" in name.value:
        return False
    if name.value not in READ_ONLY_UTILITIES:
        return False
    required = REQUIRED_FIRST_OPTION.get(name.value)
    if required is not None and (not args or args[0].value != required):
        return False
    if name.value in RESPONSE_FILE_UTILITIES and any(arg.value.startswith("@") for arg in args):
        return False
    if name.value == "jq" and any(_JQ_MODULE_DIRECTIVE.search(arg.value) for arg in args):
        return False
    letters, whole = WRITE_OPTIONS.get(name.value, ("", ()))
    for arg in args:
        if arg.kind != "option":
            continue
        if arg.value in whole or any(arg.value.startswith(f"{token}=") for token in whole):
            return False
        # GNU utilities accept any unambiguous prefix of a long option.
        stem = arg.value.split("=", 1)[0]
        if len(stem) > 2 and stem.startswith("--") and any(token.startswith(stem) for token in whole):
            return False
        if letters and not arg.value.startswith("--") and any(letter in arg.value[1:] for letter in letters):
            return False
    return True


def run_targets(segment: list[Word]) -> list[str]:
    """Programs `segment` would run: a path as the command, or an interpreter's operands."""
    words = [word for word in segment if not descriptor_redirect(word)]
    if not words:
        return []
    name, *args = words
    targets = [name.value] if "/" in name.value or name.value.startswith("~") else []
    if name.value in INTERPRETERS:
        targets.extend(word.value for word in args if word.kind == "path candidate")
    return targets


def _operands(args: list[Word]) -> list[str]:
    return [arg.value for arg in args if arg.kind != "option"]


def _option_value(args: list[Word], *names: str) -> str | None:
    """Return the value given to the first of `names`, written separately or after `=`."""
    for index, arg in enumerate(args):
        for name in names:
            if arg.value == name and index + 1 < len(args):
                return args[index + 1].value
            if name.startswith("--") and arg.value.startswith(name + "="):
                return arg.value.split("=", 1)[1]
    return None


def _destination(args: list[Word]) -> list[str]:
    """Return the destination of `cp`, `install`, or `ln`: the `-t` value, or the last operand."""
    target = _option_value(args, "--target-directory")
    if target:
        return [target]
    for index, arg in enumerate(args):
        value = arg.value
        if value.startswith("-") and not value.startswith("--") and "t" in value[1:]:
            # `t` takes the rest of its cluster, or the next word when it ends the cluster.
            rest = value[value.index("t", 1) + 1 :]
            if rest:
                return [rest]
            if index + 1 < len(args):
                return [args[index + 1].value]
    return _operands(args)[-1:]


def _after_mode(args: list[Word]) -> list[str]:
    """Operands after the mode, owner, or flags; every operand after `--reference` or an ACL flag."""
    values = [arg.value for arg in args]
    if any(value.startswith("--reference") or _ACL_FLAG.match(value) for value in values):
        return _operands(args)
    return _operands(args)[1:]


def _find_roots(args: list[Word], implicit: str | None) -> list[str]:
    """Return the starting points of a `find` that deletes or runs a program."""
    if not any(arg.value in _FIND_ACTIONS for arg in args):
        return []
    roots = []
    for arg in args:
        if not roots and arg.value in _FIND_LEADING_OPTIONS:
            continue
        if arg.value.startswith(("-", "(", "!")):
            break
        roots.append(arg.value)
    return roots or ([implicit] if implicit else [])


def _tar_extracts(args: list[Word]) -> bool:
    for index, arg in enumerate(args):
        value = arg.value
        if value in {"--extract", "--get"}:
            return True
        if value.startswith("-") and not value.startswith("--") and "x" in value[1:]:
            return True
        if index == 0 and not value.startswith("-") and "x" in value:
            return True
    return False


def _tar_target(args: list[Word], implicit: str | None) -> list[str]:
    """Where an extracting `tar` writes."""
    if not _tar_extracts(args):
        return []
    directory = _option_value(args, "-C", "--directory") or implicit
    return [directory] if directory else []


def _unzip_target(args: list[Word], implicit: str | None) -> list[str]:
    """Where `unzip` writes, unless it only lists or tests."""
    if any(arg.value in _UNZIP_INSPECTS for arg in args):
        return []
    directory = _option_value(args, "-d") or implicit
    return [directory] if directory else []


def _git_targets(args: list[Word], cwd_known: bool) -> list[str]:
    """Paths a git command reverts, removes, or detaches."""
    base = _option_value(args, "-C")
    index = 0
    while index < len(args) and args[index].value.startswith("-"):
        index += 2 if args[index].value in _GIT_VALUE_OPTIONS else 1
    if index >= len(args):
        return []
    subcommand, rest = args[index].value, args[index + 1 :]
    if subcommand == "stash":
        if not rest or rest[0].value not in {"push", "save"}:
            return []
        rest = rest[1:]
    elif subcommand == "worktree":
        if not rest or rest[0].value != "remove":
            return []
        rest = rest[1:]
    elif subcommand not in {"checkout", "restore", "rm", "clean"}:
        return []
    values = [arg.value for arg in rest]
    if "--" in values:
        targets = values[values.index("--") + 1 :]
    elif cwd_known:
        # A revision name resolves beneath the working directory and encloses nothing.
        targets = _operands(rest)
    else:
        targets = []
    return [os.path.join(base, target) if base and not os.path.isabs(target) else target for target in targets]


def _strip_privilege(words: list[Word]) -> list[Word]:
    while words and program_name(words[0].value) in _PRIVILEGE_WRAPPERS:
        value_options = _PRIVILEGE_WRAPPERS[program_name(words.pop(0).value)]
        while words and words[0].value.startswith("-"):
            if words.pop(0).value in value_options and words:
                words.pop(0)
    return words


# The wrappers and launchers with options that take a value, which `possible_commands` does not trust
# this module to read. `command` and `builtin` take no value, so `invoked` reads them exactly.
_COMMAND_RUNNERS = frozenset({*_PRIVILEGE_WRAPPERS, *READ_WRAPPERS, "env", "nice", "exec", "nohup", "xargs", "watch"})


def possible_commands(segment: list[Word]) -> list[list[Word]]:
    """Return each command a wrapper or launcher at the start of `segment` may run, for a check a match makes stricter.

    A grouped option, an abbreviated one, or one missing from this module's lists takes a value that
    `invoked` would read as the program. So each word that can be an option's value starts a
    possible command, and so does the first word after those, which no option can take.
    A false match refuses or asks; a check that a match makes looser uses `invoked` alone.
    """
    words = [word for word in segment if not shell_words.leads_as_assignment(word)]
    if not words or program_name(words[0].value) not in _COMMAND_RUNNERS:
        return []
    commands = []
    for index in range(1, len(words)):
        if words[index].value.startswith("-"):
            continue
        commands.append(words[index:])
        if not words[index - 1].value.startswith("-"):
            break
    return commands


def invoked(segment: list[Word]) -> list[Word]:
    """Return the program and its arguments, past privilege and execution wrappers in any order and nesting."""
    words = list(segment)
    while True:
        words = _strip_privilege([word for word in words if not shell_words.leads_as_assignment(word)])
        # `command -v` and `command -V` name a program without running it.
        if shell_words.command_position(words) is None:
            return []
        unwrapped = invocation(words)
        if unwrapped == words:
            return unwrapped
        words = unwrapped


# Options that take a separate value, for the programs that launch a command from their arguments.
# GNU `-e`, `-i`, and `-l` take only an attached value, so they are absent.
_XARGS_VALUE_OPTIONS = frozenset(
    {
        "-a", "--arg-file", "-d", "--delimiter", "-E", "--eof", "-I", "--replace", "-J", "-L",
        "--max-lines", "-n", "--max-args", "-P", "--max-procs", "-R", "-S", "-s", "--max-chars",
        "--process-slot-var",
    }
)  # fmt: skip
_WATCH_VALUE_OPTIONS = frozenset({"-n", "--interval"})


def _after_options(words: list[Word], value_options: frozenset[str]) -> list[Word]:
    """Return the words from the first operand on, skipping options and the values listed options take."""
    index = 0
    while index < len(words) and words[index].value.startswith("-") and words[index].value != "-":
        if words[index].value == "--":
            return words[index + 1 :]
        index += 1 + (words[index].value in value_options)
    return words[index:]


def launched_arguments(words: list[Word]) -> list[list[Word]]:
    """Return the argument lists a launcher (`xargs`, `find` actions) executes directly."""
    name = program_name(words[0].value) if words else ""
    if name == "xargs":
        return [_after_options(words[1:], _XARGS_VALUE_OPTIONS)]
    if name != "find":
        return []
    commands, current = [], None
    for word in words[1:]:
        if current is None:
            current = [] if word.value in FIND_EXEC_ACTIONS else None
        elif word.value in {";", "+"}:
            commands.append(current)
            current = None
        else:
            current.append(word)
    return commands


def watch_script(words: list[Word]) -> list[str]:
    """Return the text `watch` runs: its arguments joined for `sh -c`, which loses their quoting."""
    if not words or program_name(words[0].value) != "watch":
        return []
    return [" ".join(word.value for word in _after_options(words[1:], _WATCH_VALUE_OPTIONS))]


def destroyed_operands(segment: list[Word], *, cwd_known: bool = True, directory: str | None = "") -> list[str]:
    """Return the operands `segment` removes, renames, replaces, or changes the permissions of.

    `directory` is where earlier `cd`s left the shell: `""` for none, `None` if unknown.
    """
    words = _strip_privilege([word for word in segment if word.kind != "redirection target"])
    base = directory
    if words and program_name(words[0].value) == "env":
        chdir = _option_value(words[1:], "-C", "--chdir")
        if chdir is not None:
            base = os.path.join(base or "", chdir) if base is not None else None
    words = invocation(words)
    if not words:
        return []
    name, args = program_name(words[0].value), words[1:]
    extract = _OPERAND_EXTRACTORS.get(name)
    if extract is None:
        return []
    targets = extract(args, cwd_known, "." if base is not None else None)
    return [os.path.join(base, target) if base and not os.path.isabs(target) else target for target in targets]


# Programs that can take a tree away, mapped to the operands they act on.
# A program missing here passes on an ancestor.
_OPERAND_EXTRACTORS = {
    **dict.fromkeys(
        ("mv", "rm", "rmdir", "shred", "unlink", "trash", "xattr", "setfacl"), lambda a, _c, _i: _operands(a)
    ),
    **dict.fromkeys(("cp", "install", "ln"), lambda a, _c, _i: _destination(a)),
    **dict.fromkeys(("truncate", "ditto", "rsync"), lambda a, _c, _i: _operands(a)[-1:]),
    **dict.fromkeys(("chmod", "chown", "chgrp", "chflags"), lambda a, _c, _i: _after_mode(a)),
    "find": lambda a, _c, implicit: _find_roots(a, implicit),
    **dict.fromkeys(("tar", "bsdtar", "gtar"), lambda a, _c, implicit: _tar_target(a, implicit)),
    "unzip": lambda a, _c, implicit: _unzip_target(a, implicit),
    "git": lambda a, cwd_known, _i: _git_targets(a, cwd_known),
}
DESTRUCTIVE = frozenset(_OPERAND_EXTRACTORS)


# How far a plain assignment reaches: the name stays in the shell that assigns it, bash
# itself acts on the name, the name is exported and every later program receives the value,
# or the name is one programs read as a setting, which a shell may export out of the hook's sight.
Reach = Literal["shell", "bash", "exported", "setting"]

# Names programs read as settings. An agent's shell exports names its hooks do not hold, the
# proxy and Git names among them. The dynamic loader's names, and the names an interpreter
# reads when it starts, make a program run code the command text does not show.
_SETTING_NAMES = frozenset({"PERL5OPT", "PERL5LIB", "JAVA_TOOL_OPTIONS", "NODE_OPTIONS", "RUBYOPT", "RUBYLIB"})
_SETTING_PREFIXES = ("LD_", "DYLD_", "GIT_", "PYTHON")
_SETTING_SUFFIXES = ("_PROXY", "_proxy")


def assignment_reach(words: list[Word]) -> tuple[tuple[str, Reach], ...]:
    """Return each name a segment of plain assignments sets, with how far the assignment reaches.

    Empty unless every word is `NAME=value` with a value the lexer resolved:
    a segment that runs a program, redirects, appends with `+=`, or assigns
    an array element is not one. A name the hook's own environment holds is
    exported, since the hook starts from the environment the agent's shell does.
    """
    reaches: list[tuple[str, Reach]] = []
    for word in words:
        name = word.value.partition("=")[0]
        if word.kind != "assignment" or not _NAME.match(name):
            return ()
        if shell_words.is_bash_variable(name):
            reaches.append((name, "bash"))
        elif name in _SETTING_NAMES or name.startswith(_SETTING_PREFIXES) or name.endswith(_SETTING_SUFFIXES):
            reaches.append((name, "setting"))
        else:
            reaches.append((name, "exported" if name in os.environ else "shell"))
    return tuple(reaches)


@dataclass(frozen=True)
class SegmentReading:
    """One pipeline segment, with what its words say it does."""

    words: Segment
    rebinds_command: bool
    programs: tuple[str, ...]
    builder: bool
    read_only: bool
    run_targets: tuple[str, ...]
    destroyed: tuple[str, ...]
    # False after a `cd` the words do not resolve.
    anchored: bool = True
    # Each name the segment assigns and its reach, where the segment holds only plain assignments.
    assigned: tuple[tuple[str, Reach], ...] = ()

    @property
    def stays_in_the_shell(self) -> bool:
        """Whether the segment only assigns names that no program receives and bash does not act on."""
        return bool(self.assigned) and all(reach == "shell" for _, reach in self.assigned)


@dataclass(frozen=True)
class Reading:
    """What a Bash command runs.

    `segments` is empty and `unlexable` names the syntax where the lexer has no
    reading for the command at all; `nests_too_deep` is true where it gave up
    because the command's expansions nest deeper than it reads.
    """

    command: str
    segments: tuple[SegmentReading, ...]
    piped_programs: tuple[str, ...]
    unlexable: str | None
    nests_too_deep: bool = False

    @property
    def has_builder(self) -> bool:
        """Whether any segment builds or runs text this reading cannot see."""
        return any(segment.builder for segment in self.segments)

    def stopping_syntax(self) -> str:
        """Name what kept this command from being read as a read or a run."""
        if self.unlexable is not None:
            return self.unlexable
        if any(segment.rebinds_command for segment in self.segments):
            return "a function definition, `hash -p`, `alias`, or `enable`, which rebinds a command name"
        if any(segment.programs for segment in self.segments):
            return "program text to an interpreter, eval, or trap"
        if self.has_builder:
            return "a command builder or a shell reading standard input"
        for segment in self.segments:
            for name, reach in segment.assigned:
                if reach == "bash":
                    return (
                        f"an assignment to `{name}`, one of bash's own variables, which changes how bash runs the rest"
                    )
                if reach == "exported":
                    return f"an assignment to `{name}`, which this session exports, so every later program receives it"
                if reach == "setting":
                    return f"an assignment to `{name}`, a name programs read as a setting, which a later program may receive"
        if any(
            word.kind == "assignment" for segment in self.segments if not segment.assigned for word in segment.words
        ):
            return "an environment assignment"
        unresolved = [word.value for segment in self.segments for word in segment.words if word.kind == "unresolvable"]
        if unresolved and not any(char in value for value in unresolved for char in "$`{*?["):
            return RELATIVE_PATH
        if unresolved:
            return "an unresolved substitution, variable, glob, or brace expansion"
        return UNKNOWN_PROGRAM


def _piped_programs(segments: list[SegmentReading]) -> tuple[str, ...]:
    """Text emitted by echo or printf into a shell's standard input.

    The producers are the commands before the shell back to the start of the
    pipelines around it. A compound command can join pipelines, so this may
    take in an earlier pipeline's text too, which only adds text to judge.
    """
    programs = []
    for index, segment in enumerate(segments):
        if segment.programs or not segment.words.piped_in or not reads_stdin_program(segment.words):
            continue
        source = index - 1
        while source >= 0 and (segments[source].words.pipes_out or segments[source].words.piped_in):
            earlier = segments[source].words
            producer = invoked(earlier)
            if earlier.pipes_out and producer and program_name(producer[0].value) in {"echo", "printf"}:
                programs.append(" ".join(word.value for word in producer[1:]))
            source -= 1
    return tuple(programs)


def _unlexable_syntax(command: str) -> str:
    """Name what kept the lexer from reading `command`, so a refusal can say what to rewrite."""
    if "\r" in command:
        return "a carriage return"
    # A command reads the same on one line and across lines, so the reason does not depend on newlines.
    return "unresolvable shell syntax: an unclosed quote or here-document, or a form the lexer does not read"


def read(command: str, cwd: str | None = None) -> Reading:
    """Read what `command` runs, in the one pass that also names why recognition stopped."""
    lexed = shell_words.lex(command, cwd)
    if lexed is None:
        # Lexing first keeps every hook on one reading.
        return Reading(command, (), (), _unlexable_syntax(command), shell_words.last_lex_nested_too_deep())
    if unread_here_document(lexed):
        return Reading(command, (), (), UNREAD_HERE_DOCUMENT)
    segments = []
    for words in lexed:
        directories = (None,) if words.directories is None else words.directories
        destroyed = (
            target
            for directory in directories
            for target in destroyed_operands(words, cwd_known=cwd is not None, directory=directory)
        )
        segments.append(
            SegmentReading(
                words=words,
                rebinds_command=rebinds_command(words),
                programs=tuple(program_text(words)),
                builder=_builder(words),
                read_only=read_only(words),
                run_targets=tuple(run_targets(words)),
                destroyed=tuple(dict.fromkeys(destroyed)),
                anchored=words.directories is not None,
                assigned=assignment_reach(words),
            )
        )
    return Reading(command, tuple(segments), _piped_programs(segments), None)


# Program text and launched commands are read this many levels deep, each level of either kind counting one.
NESTING_LIMIT = 4
_UNREAD_QUOTING = re.compile(r"[\"'\\]")
_UNREAD_COMMAND_BREAKS = re.compile(r"[;&|()<>`\n]+")
_UNREAD_WORD_BREAKS = re.compile(r"\s+")
_ANSI_C_QUOTED = re.compile(r"\$'((?:[^'\\]|\\.)*)'")


@dataclass(frozen=True)
class Nesting:
    """What a command runs, read through program text and launchers up to `NESTING_LIMIT` levels.

    `readings` holds the command's reading and the reading of each program text it runs.
    `invocations` holds each command found, past its wrappers.
    `unread` holds the commands that text within the limit may run where it has no reading:
    text the lexer cannot read, a backtick substitution, or a shell that reads its standard input.
    A check judges them word by word, and a match there favors refusing.
    `past_limit` holds text nested deeper than the limit, which no check reads.
    """

    readings: tuple[Reading, ...]
    invocations: tuple[list[Word], ...]
    unread: tuple[list[Word], ...]
    past_limit: tuple[str, ...]


def nesting(reading: Reading, cwd: str | None) -> Nesting:
    """Read what `reading` runs, through each level of program text and each launcher, up to `NESTING_LIMIT`."""
    walk = _NestingWalk(cwd)
    walk.reading(reading, 0)
    return Nesting(tuple(walk.readings), tuple(walk.invocations), tuple(walk.unread), tuple(walk.past_limit))


def unread_commands(text: str) -> list[list[Word]]:
    """Split text that has no reading into the commands it may run, with quoting removed.

    `$'…'` quoting is decoded as Bash decodes it, and removing quoting joins `o'p'` into `op`.
    A command ends at each shell operator, parenthesis, redirection, backtick, or newline,
    quoted or not, so text a quoted body runs is split too, and a match favors refusing.
    Words split at whitespace alone, so `--context=$CTX` stays one option.
    """
    decoded = _ANSI_C_QUOTED.sub(lambda quoted: shell_words.ansi_c(quoted.group(1)), text)
    commands = _UNREAD_COMMAND_BREAKS.split(_UNREAD_QUOTING.sub("", decoded))
    words = (
        [Word(value, "plain word") for value in _UNREAD_WORD_BREAKS.split(command) if value] for command in commands
    )
    return [command for command in words if command]


def _substitution_bodies(segment: Segment) -> list[str]:
    """Return the text each `$(…)` in the segment's words runs."""
    return [
        body
        for word in segment
        if word.kind == "unresolvable"
        for body in shell_words.command_substitutions(word.value)
    ]


def _hides_its_program(segment: SegmentReading) -> bool:
    """Whether a segment runs text its words do not show: a backtick substitution, or a shell reading its input."""
    backticked = any(word.kind == "unresolvable" and "`" in word.value for word in segment.words)
    return backticked or (reads_stdin_program(segment.words) and not segment.programs)


class _NestingWalk:
    """Collect what one command runs; `nesting` returns the result."""

    def __init__(self, cwd: str | None) -> None:
        self.cwd = cwd
        self.readings: list[Reading] = []
        self.invocations: list[list[Word]] = []
        self.unread: list[list[Word]] = []
        self.past_limit: list[str] = []
        # The first word of each possible command walked, and of each program reached with its depth, so a
        # chain of wrappers walks each start once and reads each program once at each depth.
        self.started: set[int] = set()
        self.reached: set[tuple[int, int]] = set()

    def text(self, text: str, depth: int) -> None:
        if depth > NESTING_LIMIT:
            self.past_limit.append(text)
        else:
            self.reading(read(text, self.cwd), depth)

    def reading(self, reading: Reading, depth: int) -> None:
        self.readings.append(reading)
        if reading.unlexable is not None:
            # Text with no reading is scanned word by word at any depth, so its nesting matters only
            # where the lexer gave up because of it, which is far past the limit.
            if reading.nests_too_deep:
                self.past_limit.append(reading.command)
            else:
                self.unread += unread_commands(reading.command)
            return
        for text in reading.piped_programs:
            self.text(text, depth + 1)
        if any(_hides_its_program(segment) for segment in reading.segments):
            self.unread += unread_commands(reading.command)
        for segment in reading.segments:
            for body in _substitution_bodies(segment.words):
                self.text(body, depth + 1)
            self.words(segment.words, depth)

    def words(self, words: list[Word], depth: int) -> None:
        if depth > NESTING_LIMIT:
            self.past_limit.append(" ".join(word.value for word in words))
            return
        for command in possible_commands(words):
            if id(command[0]) not in self.started:
                self.started.add(id(command[0]))
                self.words(command, depth)
        words = invoked(words)
        # A launcher is reached as a possible command and through `launched_arguments` one level deeper,
        # so each depth counts, and the deeper reach still meets the nesting limit.
        if not words or (id(words[0]), depth) in self.reached:
            return
        self.reached.add((id(words[0]), depth))
        self.invocations.append(words)
        for text in own_program_text(words) + watch_script(words):
            self.text(text, depth + 1)
        for arguments in launched_arguments(words):
            self.words(arguments, depth + 1)
