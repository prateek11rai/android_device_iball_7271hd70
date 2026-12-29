#!/usr/bin/env python3
"""Keep the kernel repository's list of tests true.

  tested.py REPORT.json           write the result of tests/tablet/check.py --report REPORT.json into .github/TESTED.md
  tested.py --check               only say whether that list belongs to the code in kernel/COMMIT

The table between the two markers is replaced, everything else in the file stays as it is.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "local/kernel"
PAGE = KERNEL / ".github/TESTED.md"
START, END = "<!-- checks: written by a script, don't edit -->", "<!-- end of checks -->"
# Checks of Android itself, not of the kernel.
NOT_KERNEL = ("home screen after a turn", "lock screen: direction", "radio: 3G mobile data, played")
STATES = {"PASS": "✅", "FAIL": "❌", "SKIP": "⚪ not in this run:"}


def detail(text: str) -> str:
    """Without the strongest radio station, which hints at where the tablet is, and without this port's names."""
    return text.partition("; average")[0].replace("not in the small build", "this system was built without it")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", KERNEL, *args], check=True, capture_output=True, text=True).stdout.strip()


def same_code(one: str, other: str) -> bool:
    """Texts may differ: they don't change what was tested."""
    return not git("diff", "--name-only", one, other, "--", ".", ":!*.md", ":!.github", ":!tools/iball-7271hd70")


def check(commit: str) -> int:
    tested = PAGE.read_text().partition(START)[2].partition("/commit/")[2][:40] if PAGE.exists() else ""
    if len(tested) == 40 and same_code(tested, commit):
        print("PASS  the kernel's list of tests belongs to this kernel")
        return 0
    print(f"FAIL  the kernel's list of tests is for {tested[:8] or 'no commit'}, not {commit[:8]}. "
          "Run tests/tablet/check.py --report local/tested.json on the tablet, then tests/tested.py local/tested.json")
    return 1


def main() -> int:
    commit = (ROOT / "kernel/COMMIT").read_text().strip()
    if sys.argv[1:] == ["--check"]:
        return check(commit)
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    rows: list[dict[str, str]] = json.loads(Path(sys.argv[1]).read_text())["checks"]
    if any(row["state"] == "FAIL" for row in rows):
        sys.exit("a check failed: repair that first")
    if len(rows) < 25:
        sys.exit("that was only a part of the checks: run all of them")
    rows = [row for row in rows if row["check"] not in NOT_KERNEL]
    passed = sum(row["state"] == "PASS" for row in rows)
    lines = [START, f"Kernel [`{commit[:8]}`](https://github.com/prateek11rai/android_kernel_iball_7271hd70/commit/{commit}), "
             f"{time.strftime('%-d %B %Y')}: **{passed} passed, none failed, {len(rows) - passed} not in this run.**", "",
             "| Part | Result |", "|---|---|"]
    lines += [f"| {row['check'][0].upper()}{row['check'][1:]} | {STATES[row['state']]} {detail(row['detail'])} |" for row in rows]
    page = PAGE.read_text()
    before, _, rest = page.partition(START)
    _, found, after = rest.partition(END)
    if not found:
        sys.exit(f"{PAGE} has lost its markers")
    PAGE.write_text(before + "\n".join(lines) + "\n" + END + after)
    print(f"{PAGE.relative_to(ROOT)}: {len(rows)} checks. Read it, then commit it in the kernel's repository")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
