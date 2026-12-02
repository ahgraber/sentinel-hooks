"""Hold the lexer's two readings of an ANSI-C quote to the bash each one models.

Bash 3.2, which macOS ships as `/bin/bash`, decodes some escapes another way
than bash 4 and later. Each case decodes every quote body of up to four
characters of an alphabet of escape characters, and compares the result with the
word a real bash of that version passes.
"""

from __future__ import annotations

import itertools
from pathlib import Path
import subprocess

import pytest
from shell_words import ansi_c
from shellprobe import OLDEST_BASH, installed_bashes

BACKSLASH = "\\"
ALPHABET = (BACKSLASH, "c", "?", "u", "U", "x", "0", "4", "1", "A", "e")
# A body that ends in an odd number of backslashes would escape the quote that closes it.
BODIES = [
    body
    for length in range(1, 5)
    for body in map("".join, itertools.product(ALPHABET, repeat=length))
    if (len(body) - len(body.rstrip(BACKSLASH))) % 2 == 0
]


@pytest.mark.parametrize("legacy", [False, True], ids=["bash 4 and later", "bash 3.2"])
def test_each_reading_of_an_ansi_c_quote_is_the_word_its_bash_passes(tmp_path: Path, legacy: bool) -> None:
    """Validates: AQuotedWordIsResolved, AnEscapeThatBashVersionsDecodeDifferentlyIsUnresolvable."""
    bash = next(
        (path for path, version in installed_bashes() if (version < OLDEST_BASH) == legacy),
        None,
    )
    if bash is None:
        pytest.skip("no bash older than version 4 is installed")
    # The reading for bash 4 and later is the one a UTF-8 locale gives. In another
    # locale, bash writes a code point it cannot encode as an escape of its own.
    installed = subprocess.run(["locale", "-a"], capture_output=True, text=True, check=False).stdout.split()
    locale = next((name for name in ("C.UTF-8", "en_US.UTF-8") if name in installed), None)
    if locale is None:
        pytest.skip("no UTF-8 locale is installed")
    script = tmp_path / "bodies.sh"
    script.write_text("".join(f"printf '%s\\0' $'{body}'\n" for body in BODIES))

    output = subprocess.run(
        [bash, str(script)], env={"LC_ALL": locale}, capture_output=True, timeout=120, check=True
    ).stdout
    passed = [word.decode("utf-8", "surrogateescape") for word in output.split(b"\0")[:-1]]

    assert len(passed) == len(BODIES)
    differing = [
        (body, word, ansi_c(body, legacy=legacy))
        for body, word in zip(BODIES, passed, strict=True)
        if word != ansi_c(body, legacy=legacy)
    ]
    assert not differing, differing[:20]
