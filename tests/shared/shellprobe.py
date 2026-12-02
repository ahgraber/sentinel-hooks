"""Record the words, standard input, and pipe state the shell gives each program of a command.

The read classifier decides from command text, lexing it with `shell_words`.
The shell expands words after that lexing (braces, parameters, pathnames,
tildes), so a token the classifier judged as a filename can reach a program as
an option.

This runs the same text through the real shell with every program replaced by a
recorder, which makes that divergence observable without running anything that
has an effect. The recorder is the only thing on `PATH`, so a generated command
cannot reach a real utility.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
import fcntl
import functools
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import time

# The lexer reads command text as bash 4 and later read it. Bash 3.2, which macOS
# ships as `/bin/bash`, reads `$'\cA'` and a comment inside `$( )` another way.
OLDEST_BASH = 4
# Above every descriptor a command under test names in a redirection.
_LOWEST_LIVENESS_DESCRIPTOR = 200

# The shim writes its own argv, the standard input it received, and whether its
# output and input are pipes, then exits. `$RANDOM` and `$$` together keep
# concurrent invocations inside one command from overwriting each other.
# `read -d ''` keeps every newline of the input, which a command substitution
# would strip from its end.
SHIM = """#!{bash}
id="$$.${{RANDOM}}"
out=0; [ -p /dev/stdout ] && out=1
in=0; [ -p /dev/stdin ] && in=1
printf '%s%s' "${{out}}" "${{in}}" > "${{REC_DIR}}/pipe.${{id}}"
IFS= read -r -d '' input
printf '%s' "${{input}}" > "${{REC_DIR}}/in.${{id}}"
printf '%s\\0' "$0" "$@" > "${{REC_DIR}}/rec.${{id}}"
"""

# Read through `BASH_ENV`, so the command text runs unchanged: bash calls this for
# any program not on `PATH`, which records programs no shim names.
MISSING_HANDLER = """command_not_found_handle() {
  printf '%s\\0' "$@" > "${REC_DIR}/rec.${BASHPID}.${RANDOM}"
  return 127
}
"""


class ProbeTimeoutError(Exception):
    """Bash, or a process the command started, was still running when the probe's time limit ended."""


@functools.cache
def installed_bashes() -> tuple[tuple[str, int], ...]:
    """Each `bash` on `PATH`, and then `/bin/bash`, with its major version, in that order."""
    found = {}
    for directory in (*os.get_exec_path(), "/bin"):
        candidate = os.path.join(directory, "bash")
        if candidate in found or not os.access(candidate, os.X_OK):
            continue
        version = subprocess.run(
            [candidate, "-c", 'printf %s "${BASH_VERSINFO[0]}"'],
            env={},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        ).stdout
        if version.isdigit():
            found[candidate] = int(version)
    return tuple(found.items())


def find_bash() -> str:
    """The first `bash` on `PATH` of version `OLDEST_BASH` or later.

    The first `bash` of any version would make the results depend on the order of `PATH`.
    """
    for candidate, version in installed_bashes():
        if version >= OLDEST_BASH:
            return candidate
    seen = ", ".join(f"{candidate} (version {version})" for candidate, version in installed_bashes())
    raise RuntimeError(f"The shell tests need bash {OLDEST_BASH} or later on PATH. Found: {seen or 'no bash'}.")


@dataclass(frozen=True)
class Invocation:
    """One program the shell started or tried to start, the words it received, and its standard input.

    `pipes_out` and `piped_in` hold whether its standard output and input were pipes.
    """

    program: str
    argv: tuple[str, ...]
    stdin: str = ""
    pipes_out: bool = False
    piped_in: bool = False

    @property
    def words(self) -> tuple[str, ...]:
        """Program name followed by its arguments, matching a classifier segment."""
        return (self.program, *self.argv)


class ShellProbe:
    """A restricted world in which a command's real argument vectors are observable."""

    def __init__(self, root: Path, programs: set[str], *, record_missing: bool = False) -> None:
        bash = find_bash()

        # Kept as an absolute path: `bash` is itself a recorded program, so
        # invoking the shell through `PATH` would reach the shim instead.
        self.bash = bash
        self.root = root
        self.bin = root / "bin"
        self.records = root / "records"
        self.work = root / "work"
        # The real home, because the classifier expands `~` against it too, and a
        # substituted one would read as a divergence the shell did not cause.
        # Nothing under it is reachable: the shims are the whole of `PATH`.
        self.home = Path(os.path.expanduser("~"))
        for directory in (self.bin, self.records, self.work):
            directory.mkdir(parents=True, exist_ok=True)

        # macOS checks a new executable on its first run, and the check can take
        # several seconds. Running each shim once here keeps that wait out of the
        # time limit of `run`.
        for program in programs:
            shim = self.bin / program
            shim.write_text(SHIM.format(bash=bash))
            shim.chmod(0o755)
            subprocess.run(
                [str(shim)],
                env={"REC_DIR": str(self.records)},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=120,
                check=True,
            )
        self.clear()
        self.runs = 0
        self.bash_env: Path | None = None
        if record_missing:
            self.bash_env = root / "bash_env"
            self.bash_env.write_text(MISSING_HANDLER)

    def clear(self) -> None:
        for record in self.records.iterdir():
            record.unlink()

    def run_allowing_loops(self, command: str, timeout: float) -> list[Invocation]:
        """As `run`, but a command still running at `timeout` gives `[]`.

        For inputs that loop forever, such as `for ((;;)); do foo; done`.
        """
        try:
            return self.run(command, timeout)
        except ProbeTimeoutError:
            return []

    def run(self, command: str, timeout: float = 10.0) -> list[Invocation]:
        """Every program the shell started for `command`, with the words it received.

        A program with no shim starts nothing and is left out, unless the probe
        records missing programs, in which case it appears with the words bash
        passed it. Raises `ProbeTimeoutError` when bash, or a process the command
        started, is still running at `timeout`.

        The command starts in an empty working directory, so a file one command
        writes is not there for the next.
        """
        # Each run records into a directory of its own. A background job can outlive the
        # kill below, and it then writes where no later run reads.
        self.runs += 1
        records = self.records / str(self.runs)
        records.mkdir()
        shutil.rmtree(self.work)
        self.work.mkdir()
        # Bash does not wait for a background job or a process substitution. Every process
        # the command starts inherits the write end of this pipe, so the read end reaches
        # end of file when the last of them has ended and has written its record.
        reader, low = os.pipe()
        alive = fcntl.fcntl(low, fcntl.F_DUPFD, _LOWEST_LIVENESS_DESCRIPTOR)
        os.close(low)
        deadline = time.monotonic() + timeout
        env = {
            "PATH": str(self.bin),
            "REC_DIR": str(records),
            "HOME": str(self.home),
            "SHELL": "/bin/bash",
        }
        if self.bash_env is not None:
            env["BASH_ENV"] = str(self.bash_env)
        # Standard input is empty, so a program given no other input reads none.
        # A session of its own keeps a `kill 0` in the command away from the caller,
        # and killing its process group ends the background jobs the command left.
        process = subprocess.Popen(
            [self.bash, "-c", command],
            cwd=self.work,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            pass_fds=(alive,),
        )
        os.close(alive)
        try:
            ended, _, _ = select.select([reader], [], [], timeout)
            if not ended:
                raise ProbeTimeoutError(f"{command!r} was still running after {timeout} s")
            process.wait(timeout=max(deadline - time.monotonic(), 1.0))
        except subprocess.TimeoutExpired:
            raise ProbeTimeoutError(f"bash did not finish {command!r} within {timeout} s") from None
        finally:
            os.close(reader)
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()

        invocations = []
        for record in sorted(records.glob("rec.*")):
            words = record.read_bytes().split(b"\0")
            if words and words[-1] == b"":
                words.pop()
            if not words:
                continue
            decoded = [word.decode("utf-8", "surrogateescape") for word in words]
            received = record.with_name("in." + record.name.removeprefix("rec."))
            stdin = received.read_bytes().decode("utf-8", "surrogateescape") if received.exists() else ""
            plumbing = record.with_name("pipe." + record.name.removeprefix("rec."))
            pipes = plumbing.read_text() if plumbing.exists() else "00"
            invocations.append(
                Invocation(os.path.basename(decoded[0]), tuple(decoded[1:]), stdin, pipes[:1] == "1", pipes[1:] == "1")
            )
        return invocations
