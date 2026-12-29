#!/usr/bin/env python3
"""Check the repository's own files, in a second: nothing to build, no tablet.

  sources.py                every file that git knows or would add
  sources.py selftest       see that each kind of fault is found
"""
import ast
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
# A path in this repository, as texts and scripts name it. Not the end of a longer one, and not one with a placeholder.
OWN_PATH = re.compile(r"(?<![\w./~$}<-])((?:tests|rom|install|kernel|debug|docs|firmware)/[\w./+@-]*\w)(?![\w*{<$/-]|\.\w)")
LINK = re.compile(r"\]\((?!https?:|mailto:)([^)#\s]*)(?:#([^)\s]+))?\)")


def listed(root: Path) -> list[str]:
    done = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], check=True, capture_output=True, text=True)
    return [name for name in done.stdout.split("\0") if name and not name.startswith("vendor/") and (root / name).is_file()]


def shebang(path: Path) -> str:
    with path.open("rb") as file:
        first = file.readline(60)
    return first.decode(errors="replace").strip() if first.startswith(b"#!") else ""


def python(root: Path, names: list[str]) -> list[str]:
    wrong = []
    for name in (name for name in names if name.endswith(".py")):
        text = (root / name).read_text()
        try:
            tree = ast.parse(text)
        except SyntaxError as error:
            wrong.append(f"{name}:{error.lineno}: {error.msg}")
            continue
        wrong += [f"{name}:{node.lineno}: {node.name}() has no exact types" for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
                  and (node.returns is None or any(a.annotation is None and a.arg not in ("self", "cls") for a in node.args.args))]
        wrong += [f"{name}:{node.lineno}: Any is not an exact type" for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "Any"]
    return wrong


def shell(root: Path, names: list[str]) -> list[str]:
    wrong = []
    for name in names:
        if name.endswith(".sh") or re.search(r"\bsh$", shebang(root / name)):
            done = subprocess.run(["sh", "-n", str(root / name)], capture_output=True, text=True)
            if done.returncode:
                wrong.append(f"{name}: {done.stderr.strip().removeprefix(str(root / name) + ': ')}")
    return wrong


def data(root: Path, names: list[str]) -> list[str]:
    wrong = []
    for name in names:
        try:
            if name.endswith((".xml", ".svg")):
                ElementTree.parse(root / name)
            elif name.endswith(".json"):
                json.loads((root / name).read_text())
        except (ElementTree.ParseError, json.JSONDecodeError) as error:
            wrong.append(f"{name}: {error}")
    return wrong


def anchors(path: Path) -> set[str]:
    """The names GitHub gives to the headings of a page."""
    heads = re.findall(r"^#+ +(.+)$", path.read_text(), re.M)
    plain = [re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", head) for head in heads]
    return {re.sub(r"[^\w\- ]", "", head.lower()).strip().replace(" ", "-") for head in plain}


def links(root: Path, names: list[str]) -> list[str]:
    wrong = []
    for name in (name for name in names if name.endswith(".md")):
        for goal, anchor in LINK.findall((root / name).read_text()):
            target = (root / name).parent / goal if goal else root / name
            if not target.exists():
                wrong.append(f"{name}: links to {goal}, which isn't there")
            elif anchor and target.suffix == ".md" and anchor not in anchors(target):
                wrong.append(f"{name}: {goal} has no heading #{anchor}")
    return wrong


def paths(root: Path, names: list[str]) -> list[str]:
    """Files move, and the texts and scripts that name them stay behind."""
    wrong = []
    for name in names:
        if name.endswith((".md", ".py", ".sh", ".yml", ".c")) or shebang(root / name):
            for number, line in enumerate((root / name).read_text(errors="replace").splitlines(), 1):
                wrong += [f"{name}:{number}: names {path}, which isn't there" for path in OWN_PATH.findall(line) if not (root / path).exists()]
    return wrong


def kernel(root: Path, names: list[str]) -> list[str]:
    """Others can only build a kernel that has been pushed."""
    if "kernel/COMMIT" not in names:
        return []
    commit, clone = (root / "kernel/COMMIT").read_text().strip(), root / "local/kernel"
    if not re.fullmatch("[0-9a-f]{40}", commit):
        return ["kernel/COMMIT doesn't hold the full name of a commit"]
    if not clone.is_dir():
        return []
    done = subprocess.run(["git", "-C", str(clone), "branch", "-r", "--contains", commit], capture_output=True, text=True)
    return [] if done.stdout.strip() else [f"kernel/COMMIT: {commit[:8]} isn't pushed yet"]


CHECKS: dict[str, Callable[[Path, list[str]], list[str]]] = {
    "Python": python, "shell scripts": shell, "XML and JSON": data, "links": links, "paths in texts and scripts": paths, "kernel/COMMIT": kernel}


def selftest() -> int:
    faults = {"Python": ("a.py", "def f(x: int) -> int\n"), "Python, types": ("b.py", "def f(x) -> int:\n    return x\n"), "shell scripts": ("c.sh", "if true; then\n"),
              "XML and JSON": ("d.xml", "<a>"), "links": ("e.md", "[x](nothing.md)"), "links, heading": ("f.md", "# One\n[x](#two)"),
              "paths in texts and scripts": ("g.md", "run `rom/" "gone.sh` now"), "kernel/COMMIT": ("kernel/COMMIT", "abc")}
    missed = 0
    for what, (name, text) in faults.items():
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, name)
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
            found = CHECKS[what.partition(", ")[0]](Path(folder), [name])
        missed += not found
        print("found " if found else "MISSED", what)
    print(f"{len(faults) - missed} of {len(faults)} as expected")
    return int(missed > 0)


def main(args: list[str]) -> int:
    if args == ["selftest"]:
        return selftest()
    if args:
        print(__doc__)
        return 2
    names, bad = listed(ROOT), 0
    for what, check in CHECKS.items():
        wrong = check(ROOT, names)
        bad += len(wrong)
        print(*(f"FAIL  {what}: {line}" for line in wrong), sep="\n", end="\n" if wrong else "")
    print(f"{len(names)} files, {bad or 'no'} fault{'s' * (bad != 1)}")
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
