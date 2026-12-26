"""The form for proving commands that run at the same time (#173, ADR 0033's amendment).

The `verify` skill gives one shell line. This module reads that line, and the two pieces that
add a third command, from the skill's own text, and runs them in each shell a session may have.
So the text and the test cannot drift apart. `test_prose.py` pins the words around the form.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import os
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Sequence

SKILL = Path(__file__).resolve().parent.parent / "skills" / "verify" / "SKILL.md"
SHELLS = ["sh"] + [shell for shell in ("bash", "zsh") if shutil.which(shell)]

PASS = "true"
FAST_FAIL = "sh -c 'exit 3'"
SLOW_FAIL = "sh -c 'sleep 0.1; exit 3'"
SLOW_PASS = "sh -c 'sleep 0.1; exit 0'"
PLACE = re.compile(r"\b(one|two|three)\b(?= &)")


def two_form() -> str:
    """The one line of the skill that starts with the form."""
    lines = [line.strip() for line in SKILL.read_text().splitlines()
             if line.strip().startswith("one & a=$!")]
    if len(lines) != 1:
        raise AssertionError(f"the verify skill has {len(lines)} lines with the form, not 1")
    return lines[0]


def three_form() -> str:
    """The form with a third command, added as the skill's next sentence says."""
    text = " ".join(SKILL.read_text().split())
    added = re.search(r"A third command adds `([^`]+)` and `([^`]+)`\.", text)
    if added is None:
        raise AssertionError("the verify skill does not say how to add a third command")
    start, wait = added.groups()
    form = two_form()
    for anchor in (" s=0;", " exit $s"):
        if form.count(anchor) != 1:
            raise AssertionError(f"the form holds {anchor!r} {form.count(anchor)} times, not once")
    return form.replace(" s=0;", f" {start} s=0;").replace(" exit $s", f" {wait} exit $s")


def fill(form: str, *commands: str) -> str:
    """FORM with a real command in each place."""
    names = PLACE.findall(form)
    if names != ["one", "two", "three"][:len(names)] or len(names) != len(commands):
        raise AssertionError(f"places {names} for {len(commands)} commands in {form!r}")
    places: dict[str, str] = dict(zip(names, commands))
    return PLACE.sub(lambda match: places[match.group(1)], form)


class TestParallelForm(unittest.TestCase):
    def assertExit(self, code: int, line: str, shells: Sequence[str] = tuple(SHELLS)) -> None:
        for shell in shells:
            with self.subTest(shell=shell, line=line):
                proc = subprocess.run([shell, "-c", line], env=dict(os.environ), timeout=30,
                                      stdin=subprocess.DEVNULL, capture_output=True, text=True)
                self.assertEqual(proc.returncode, code, proc.stderr)

    def assertFormJudges(self, form: str, places: int) -> None:
        self.assertExit(0, fill(form, *[PASS] * places))
        self.assertExit(0, fill(form, *[SLOW_PASS] * places))
        for failure in (FAST_FAIL, SLOW_FAIL):
            for other in (PASS, SLOW_PASS):
                for place in range(places):
                    commands = [other] * places
                    commands[place] = failure
                    self.assertExit(1, fill(form, *commands))
        self.assertExit(1, fill(form, *[FAST_FAIL, SLOW_FAIL, FAST_FAIL][:places]))

    def test_two_commands(self):
        """SC-001: exit 0 when both pass, exit 1 when either one or both fail."""
        self.assertFormJudges(two_form(), 2)

    def test_three_commands(self):
        """SC-001: the same with the third command that the skill's text adds."""
        self.assertFormJudges(three_form(), 3)

    def test_the_two_wrong_forms_hide_a_failure(self):
        """SC-002: the forms the skill tells a session never to cite."""
        # The failure comes late: zsh reports it when it ends before the second command starts.
        late_fail = "sh -c 'sleep 1; exit 3'"
        self.assertExit(0, f"{late_fail} & {PASS} & wait")
        self.assertExit(0, f"{late_fail} & a=$!; {PASS} & b=$!; wait $a $b")

    def test_a_sequence_an_or_list_or_a_pipe_in_one_place_hides_a_failure(self):
        """SC-002: why the skill says to put one command in each place."""
        for hidden in ("false; true", "false || true", "false | cat"):
            self.assertExit(0, fill(two_form(), hidden, PASS))
            self.assertExit(0, fill(two_form(), PASS, hidden))

    def test_a_command_may_write_to_its_own_file(self):
        """FR-006: a redirect in a place keeps the exit code."""
        with tempfile.TemporaryDirectory() as tmp:
            out = f"> {shlex.quote(os.path.join(tmp, 'out.txt'))} 2>&1"
            self.assertExit(0, fill(two_form(), f"{SLOW_PASS} {out}", PASS))
            self.assertExit(1, fill(two_form(), f"{SLOW_FAIL} {out}", PASS))
            self.assertExit(1, fill(two_form(), PASS, f"{SLOW_FAIL} {out}"))

    def test_a_cd_goes_in_each_place(self):
        """FR-003: `(cd <dir> && one)` runs each command in the directory, and a failed `cd`
        fails the call."""
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "here").touch()
            directory = shlex.quote(tmp)
            inside = f"(cd {directory} && test -f here)"
            self.assertExit(0, fill(two_form(), inside, inside))
            for failing in (f"(cd {directory} && test -f absent)",
                            f"(cd {directory}/absent && true)"):
                self.assertExit(1, fill(two_form(), failing, inside))
                self.assertExit(1, fill(two_form(), inside, failing))

    @unittest.skipUnless("bash" in SHELLS, "zsh runs the `cd` for each command")
    def test_a_cd_before_the_form_reaches_only_the_first_command(self):
        """FR-003: why the skill puts the `cd` in each place."""
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "here").touch()
            for second, code in (("true", 0), ("test -f here", 1)):
                line = f"cd {shlex.quote(tmp)} && " + fill(two_form(), "test -f here", second)
                self.assertExit(code, line, shells=["bash"])


if __name__ == "__main__":
    unittest.main()
