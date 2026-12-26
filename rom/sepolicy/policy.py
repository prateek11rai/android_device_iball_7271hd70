#!/usr/bin/env python3
"""Read and extend a compiled SELinux policy (version 30, Android 8.1), without its source.

  policy.py add POLICY RULES.te... --out FILE     add types and rules
  policy.py ask POLICY SOURCE TARGET CLASS        what SOURCE may do with TARGET
  policy.py types POLICY [WORD]                   types and their attributes

Rules are a small part of the usual language, one statement per line:

  type NAME, ATTRIBUTE...;
  typeattribute NAME ATTRIBUTE...;
  allow SOURCE TARGET:CLASS { PERMISSION... };     (TARGET may be self)
  service NAME ATTRIBUTE...;      a program that init starts: the types NAME and NAME_exec (for its file), what
                                  every program may do with itself, and init's right to start and stop it
  data NAME;                      files in /data: a type that init may create and label
"""
import argparse
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

ALLOW, TRANSITION, XPERMS = 0x1, 0x10, 0x700
READ, RUN = "getattr open read ioctl lock map", "getattr open read execute map"
SERVICE = f"""
type NAME, domain, ATTRIBUTES;
type NAME_exec, exec_type, file_type;
type_transition init NAME_exec:process NAME;
allow init NAME:process {{ transition siginh rlimitinh sigkill signal getpgid }};
allow init NAME_exec:file {{ {RUN} }};
allow NAME NAME_exec:file {{ {RUN} entrypoint ioctl }};
allow NAME init:process {{ sigchld }};
allow NAME self:process {{ fork sigchld sigkill sigstop signull signal getsched setsched getsession getpgid setpgid getcap getattr setrlimit }};
allow NAME self:fd {{ use }};
allow NAME self:dir {{ getattr open read search }};
allow NAME self:lnk_file {{ getattr open read }};
allow NAME self:file {{ {READ} write append }};
allow NAME self:fifo_file {{ {READ} write append }};
allow NAME self:unix_dgram_socket {{ create connect read write getattr getopt setopt sendto }};
allow NAME self:unix_stream_socket {{ create connect read write getattr getopt setopt bind listen accept shutdown connectto }};
"""
DATA = """
type NAME, file_type, data_file_type;
allow init NAME:dir { getattr setattr open read search create relabelto };
allow init NAME:file { getattr setattr relabelto };
allow init NAME:sock_file { getattr setattr relabelto };
"""
NAMES = 5  # a constraint's part that lists types


class Reader:
    def __init__(self, data: bytes) -> None:
        self.data, self.at = data, 0

    def words(self, count: int) -> list[int]:
        values = struct.unpack_from(f"<{count}I", self.data, self.at)
        self.at += 4 * count
        return list(values)

    def word(self) -> int:
        return self.words(1)[0]

    def raw(self, size: int) -> bytes:
        self.at += size
        return self.data[self.at - size:self.at]

    def bits(self) -> set[int]:
        """An ebitmap: 64 bits at a time."""
        _, _, count = self.words(3)
        found: set[int] = set()
        for _ in range(count):
            start, value = struct.unpack("<IQ", self.raw(12))
            found.update(start + i for i in range(64) if value >> i & 1)
        return found

    def level_range(self) -> None:
        count = self.word()
        self.words(count)
        for _ in range(count):
            self.bits()

    def context(self) -> None:
        self.words(3)
        self.level_range()


def bits(found: set[int]) -> bytes:
    blocks: dict[int, int] = {}
    for bit in found:
        blocks[bit // 64 * 64] = blocks.get(bit // 64 * 64, 0) | 1 << bit % 64
    end = max(blocks) + 64 if blocks else 0
    return struct.pack("<3I", 64, end, len(blocks)) + b"".join(struct.pack("<IQ", start, blocks[start]) for start in sorted(blocks))


Key = tuple[int, int, int, int]  # source, target, class, kind


@dataclass
class Rule:
    key: Key
    value: int = 0
    extra: bytes = b""  # a list of ioctl numbers, kept as it is


@dataclass
class Policy:
    """The parts that change are taken apart, `raw` holds the bytes between them in order."""
    raw: list[bytes | tuple[str, int]] = field(default_factory=list)
    classes: dict[str, tuple[int, dict[str, int]]] = field(default_factory=dict)
    lists: list[tuple[set[int], set[int]]] = field(default_factory=list)  # types in a constraint, and as written
    roles: dict[int, set[int]] = field(default_factory=dict)
    role_r: int = 0
    types: dict[str, int] = field(default_factory=dict)
    attributes: set[str] = field(default_factory=set)
    type_order: list[tuple[str, int, int, int]] = field(default_factory=list)  # name, value, properties, bounds
    type_count: int = 0
    rules: list[Rule] = field(default_factory=list)
    member: list[set[int]] = field(default_factory=list)  # for each type its own bit and its attributes'

    # reading

    @classmethod
    def read(cls, data: bytes) -> "Policy":
        policy, source = cls(), Reader(data)
        magic, size = source.words(2)
        name = source.raw(size)
        version, _, symbols, contexts = source.words(4)
        if (magic, name, version, symbols, contexts) != (0xF97CFF8C, b"SE Linux", 30, 8, 7):
            raise SystemExit("not a policy of version 30")
        source.bits()
        source.bits()
        commons = policy._read_commons(source)
        mark = policy._read_classes(source, commons)
        mark = policy._read_roles(source, mark)
        policy.raw.append(data[mark:source.at])
        policy._read_types(source)
        mark = source.at
        policy._skip_users(source)
        policy.raw.append(data[mark:source.at])
        policy._read_rules(source)
        mark = source.at
        policy._skip_contexts(source)
        policy.raw.append(data[mark:source.at])
        policy.raw.append(("member", 0))
        policy.member = [source.bits() for _ in range(policy.type_count)]
        if source.at != len(data) or policy.write() != data:
            raise SystemExit("this policy isn't understood completely")
        return policy

    def _read_commons(self, source: Reader) -> dict[str, dict[str, int]]:
        commons: dict[str, dict[str, int]] = {}
        _, count = source.words(2)
        for _ in range(count):
            size, _, _, permissions = source.words(4)
            name = source.raw(size).decode()
            commons[name] = self._permissions(source, permissions)
        return commons

    @staticmethod
    def _permissions(source: Reader, count: int) -> dict[str, int]:
        found: dict[str, int] = {}
        for _ in range(count):
            size, value = source.words(2)
            found[source.raw(size).decode()] = 1 << value - 1
        return found

    def _read_classes(self, source: Reader, commons: dict[str, dict[str, int]]) -> int:
        mark = 0
        _, count = source.words(2)
        for _ in range(count):
            size, common_size, value, _, permissions, constraints = source.words(6)
            name, common = source.raw(size).decode(), source.raw(common_size).decode()
            own = self._permissions(source, permissions)
            self.classes[name] = value, {**commons.get(common, {}), **own}
            mark = self._read_constraints(source, constraints, mark)
            mark = self._read_constraints(source, source.word(), mark)
            source.words(4)  # defaults for new objects
        return mark

    def _read_constraints(self, source: Reader, count: int, mark: int) -> int:
        for _ in range(count):
            _, parts = source.words(2)
            for _ in range(parts):
                kind, _, _ = source.words(3)
                if kind != NAMES:
                    continue
                self.raw += [source.data[mark:source.at], ("list", len(self.lists))]
                expanded = source.bits()
                mark = source.at
                self.lists.append((expanded, source.bits()))
                source.bits()
                source.word()
        return mark

    def _read_roles(self, source: Reader, mark: int) -> int:
        _, count = source.words(2)
        for _ in range(count):
            size, value, _ = source.words(3)
            if source.raw(size) == b"r":
                self.role_r = value
            source.bits()
            self.raw += [source.data[mark:source.at], ("role", value)]
            self.roles[value] = source.bits()
            mark = source.at
        return mark

    def _read_types(self, source: Reader) -> None:
        self.raw.append(("types", 0))
        self.type_count, count = source.words(2)
        for _ in range(count):
            size, value, properties, bounds = source.words(4)
            name = source.raw(size).decode()
            self.type_order.append((name, value, properties, bounds))
            self.types[name] = value
            if properties & 2:
                self.attributes.add(name)

    @staticmethod
    def _skip_users(source: Reader) -> None:
        """Users, switches, levels and categories."""
        _, count = source.words(2)
        for _ in range(count):
            size, _, _ = source.words(3)
            source.raw(size)
            source.bits()
            source.level_range()
            source.word()
            source.bits()
        _, count = source.words(2)
        for _ in range(count):
            _, _, size = source.words(3)
            source.raw(size)
        _, count = source.words(2)
        for _ in range(count):
            size, _ = source.words(2)
            source.raw(size)
            source.word()
            source.bits()
        _, count = source.words(2)
        for _ in range(count):
            size, _, _ = source.words(3)
            source.raw(size)

    def _read_rules(self, source: Reader) -> None:
        self.raw.append(("rules", 0))
        for _ in range(source.word()):
            key = struct.unpack("<4H", source.raw(8))
            if key[3] & XPERMS:
                self.rules.append(Rule(key, extra=source.raw(34)))
            else:
                self.rules.append(Rule(key, source.word()))

    @staticmethod
    def _skip_contexts(source: Reader) -> None:
        if source.word():
            raise SystemExit("rules that depend on a switch aren't supported")
        source.words(4 * source.word())
        source.words(2 * source.word())
        for _ in range(source.word()):
            source.raw(source.word())
            source.words(4)
        for kind in range(7):
            for _ in range(source.word()):
                if kind in (1, 3):
                    source.raw(source.word())
                    source.context()
                elif kind == 5:
                    source.word()
                    source.raw(source.word())
                else:
                    source.words({0: 1, 2: 3, 4: 2, 6: 8}[kind])
                source.context()
        for _ in range(source.word()):
            source.raw(source.word())
            for _ in range(source.word()):
                source.raw(source.word())
                source.word()
                source.context()
        for _ in range(source.word()):
            source.words(3)
            source.level_range()

    # writing

    def write(self) -> bytes:
        out: list[bytes] = []
        for part in self.raw:
            if isinstance(part, bytes):
                out.append(part)
                continue
            what, index = part
            if what == "list":
                out.append(bits(self.lists[index][0]))
            elif what == "role":
                out.append(bits(self.roles[index]))
            elif what == "types":
                out.append(struct.pack("<2I", self.type_count, len(self.type_order)))
                out += [struct.pack("<4I", len(name), *numbers) + name.encode() for name, *numbers in self.type_order]
            elif what == "rules":
                out.append(struct.pack("<I", len(self.rules)))
                out += [struct.pack("<4H", *rule.key) + (rule.extra or struct.pack("<I", rule.value)) for rule in self.rules]
            else:
                out += [bits(found) for found in self.member]
        return b"".join(out)

    # changing

    def add_type(self, name: str, attributes: list[str]) -> None:
        if name in self.types:
            raise SystemExit(f"{name} exists already")
        self.type_count += 1
        self.types[name] = self.type_count
        self.type_order.append((name, self.type_count, 1, 0))
        self.member.append({self.type_count - 1})
        self.join(name, attributes)

    def join(self, name: str, attributes: list[str]) -> None:
        own = self.types[name] - 1
        for attribute in attributes:
            if attribute not in self.attributes:
                raise SystemExit(f"{attribute} is not an attribute")
            bit = self.types[attribute] - 1
            self.member[own].add(bit)
            for expanded, written in self.lists:
                if bit in written:
                    expanded.add(own)
            if attribute == "domain":
                self.roles[self.role_r].add(own)

    def _put(self, key: Key, value: int) -> None:
        for rule in self.rules:
            if rule.key == key:
                if key[3] == TRANSITION and rule.value != value:
                    raise SystemExit(f"another transition for {key} exists")
                rule.value |= value
                return
        self.rules.append(Rule(key, value))

    def add(self, text: str, where: str) -> None:
        for number, line in enumerate(text.splitlines(), 1):
            line = line.partition("#")[0].strip()
            if not line:
                continue
            try:
                self._statement(line)
            except (KeyError, ValueError, SystemExit) as error:
                raise SystemExit(f"{where}:{number}: {line}: {error}") from None

    def _statement(self, line: str) -> None:
        if not line.endswith(";"):
            raise SystemExit("no ; at the end")
        kind, _, rest = line[:-1].partition(" ")
        words = re.findall(r"[\w.-]+", rest)
        if kind == "service":
            self.add(SERVICE.replace("ATTRIBUTES", ", ".join(words[1:])).replace("NAME", words[0]), "service")
        elif kind == "data":
            self.add(DATA.replace("NAME", words[0]), "data")
        elif kind == "type":
            self.add_type(words[0], words[1:])
        elif kind == "typeattribute":
            self.join(words[0], words[1:])
        elif kind in ("allow", "type_transition"):
            source, target, name, *permissions = words
            number, known = self.classes[name]
            key = self.types[source], self.types[source if target == "self" else target], number
            if kind == "allow":
                self._put((*key, ALLOW), sum(known[one] for one in set(permissions)))
            else:
                self._put((*key, TRANSITION), self.types[permissions[0]])
        else:
            raise SystemExit("unknown statement")

    # asking

    def allowed(self, source: str, target: str, name: str) -> set[str]:
        number, known = self.classes[name]
        sources = {bit + 1 for bit in self.member[self.types[source] - 1]}
        targets = {bit + 1 for bit in self.member[self.types[target] - 1]}
        value = 0
        for rule in self.rules:
            if rule.key[2] == number and rule.key[3] == ALLOW and rule.key[0] in sources and rule.key[1] in targets:
                value |= rule.value
        return {permission for permission, bit in known.items() if value & bit}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("do", choices=("add", "ask", "types"))
    parser.add_argument("policy", type=Path)
    parser.add_argument("words", nargs="*")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    policy = Policy.read(args.policy.read_bytes())
    if args.do == "ask":
        print(*sorted(policy.allowed(*args.words)))
    elif args.do == "types":
        names = {value: name for name, value in policy.types.items()}
        for name in sorted(policy.types):
            if name not in policy.attributes and all(word in name for word in args.words):
                own = policy.types[name] - 1
                print(name + ":", *sorted(names[bit + 1] for bit in policy.member[own] if bit != own))
    else:
        for file in args.words:
            policy.add(Path(file).read_text(), file)
        args.out.write_bytes(policy.write())
    return 0


if __name__ == "__main__":
    sys.exit(main())
