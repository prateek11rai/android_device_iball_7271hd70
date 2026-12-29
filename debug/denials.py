#!/usr/bin/env python3
"""What SELinux refused since the tablet started, one line per rule, with an example of what was wanted.

  denials.py [--clear]     --clear also empties the logs, so the next run shows only what is new

The lines look like rules for rom/sepolicy/iball.te. Don't copy them without a thought: mostly a file has
the wrong label, which belongs in rom/sepolicy/file_contexts. The kernel's log is short: run this right after a
start too. Some refusals are never logged; tests/tablet/check.py finds what they break.
"""
import re
import subprocess
import sys

LINE = re.compile(r"avc: +denied +\{ ([^}]*)\} for (.*?) ?scontext=u:r:([\w.-]+):\S+ tcontext=u:\w+:([\w.-]+):\S+ tclass=(\w+)(.*)")


def main() -> int:
    log = subprocess.run(["adb", "shell", "dmesg; logcat -d -b all"], capture_output=True, check=True).stdout.decode(errors="replace")
    found: dict[tuple[str, str, str], tuple[set[str], set[str]]] = {}
    for wanted, about, source, target, kind, end in LINE.findall(log):
        permissions, examples = found.setdefault((source, target, kind), (set(), set()))
        permissions.update(wanted.split())
        what = re.search(r'(?:path|name|property|interface|capability|service)=("[^"]*"|\S+)', about)
        program = re.search(r'comm=("[^"]*"|\S+)', about)
        examples.add(" ".join(part[1].strip('"') for part in (program, what) if part) + ("" if "permissive=1" in end else " REFUSED"))
    for (source, target, kind), (permissions, examples) in sorted(found.items()):
        print(f"allow {source} {target}:{kind} {{ {' '.join(sorted(permissions))} }};  # {', '.join(sorted(examples)[:4])}")
    settings = sorted(set(re.findall(r'Unable to set property "([^"]*)" to .*error code: 0x18', log)))
    for name in settings:
        print(f"setting {name} REFUSED: it may need a line in rom/sepolicy/property_contexts")
    print(len(found) + len(settings), "kinds of refusal")
    if "--clear" in sys.argv:
        subprocess.run(["adb", "shell", "dmesg -c > /dev/null; logcat -b all -c"], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
