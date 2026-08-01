#!/usr/bin/env python3
"""treemd: print a repo tree as clean markdown, respecting .gitignore."""

import argparse
import os
import re
import sys

MARKER_START = "<!-- tree -->"
MARKER_END = "<!-- /tree -->"


class Pattern(object):
    def __init__(self, raw):
        self.negated = raw.startswith("!")
        if self.negated:
            raw = raw[1:]
        self.dir_only = raw.endswith("/")
        if self.dir_only:
            raw = raw[:-1]
        # a pattern containing a slash anywhere but the end is anchored to the gitignore's dir
        self.anchored = "/" in raw
        if raw.startswith("/"):
            raw = raw[1:]
        self.raw = raw
        self.regex = re.compile(self._translate(raw))

    @staticmethod
    def _translate(pat):
        """gitignore glob to regex: ** crosses separators, * and ? do not."""
        out = ["^"]
        i = 0
        n = len(pat)
        while i < n:
            ch = pat[i]
            if pat.startswith("**/", i):
                out.append("(?:.*/)?")
                i += 3
            elif pat.startswith("/**", i):
                out.append("/.*")
                i += 3
            elif pat.startswith("**", i):
                out.append(".*")
                i += 2
            elif ch == "*":
                out.append("[^/]*")
                i += 1
            elif ch == "?":
                out.append("[^/]")
                i += 1
            elif ch == "[":
                end = pat.find("]", i)
                if end == -1:
                    out.append(re.escape(ch))
                    i += 1
                else:
                    body = pat[i + 1:end].replace("!", "^", 1) if pat[i + 1:i + 2] == "!" else pat[i + 1:end]
                    out.append("[" + body + "]")
                    i = end + 1
            else:
                out.append(re.escape(ch))
                i += 1
        out.append("$")
        return "".join(out)

    def matches(self, relpath, is_dir):
        if self.dir_only and not is_dir:
            return False
        if self.anchored:
            return bool(self.regex.match(relpath))
        # unanchored patterns match at any depth, against the basename or any trailing segment
        if self.regex.match(os.path.basename(relpath)):
            return True
        parts = relpath.split("/")
        for i in range(len(parts)):
            if self.regex.match("/".join(parts[i:])):
                return True
        return False


class GitIgnore(object):
    """Collects patterns from .gitignore files, keyed by the directory they live in."""

    def __init__(self, root):
        self.root = root
        self.rules = []  # (dir_relpath, [Pattern])
        for dirpath, dirnames, names in os.walk(root):
            dirnames[:] = [d for d in dirnames if d != ".git"]
            if ".gitignore" not in names:
                continue
            rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
            rel = "" if rel == "." else rel
            self.rules.append((rel, self._load(os.path.join(dirpath, ".gitignore"))))
        self.rules.sort(key=lambda r: len(r[0]))

    @staticmethod
    def _load(path):
        patterns = []
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    line = line.rstrip("\n").rstrip()
                    if not line or line.startswith("#"):
                        continue
                    patterns.append(Pattern(line))
        except OSError:
            pass
        return patterns

    def ignored(self, relpath, is_dir):
        """Last matching pattern wins, so a later ! can un-ignore an earlier match."""
        verdict = False
        for base, patterns in self.rules:
            if base:
                if not (relpath == base or relpath.startswith(base + "/")):
                    continue
                scoped = relpath[len(base) + 1:]
            else:
                scoped = relpath
            if not scoped:
                continue
            for pattern in patterns:
                if pattern.matches(scoped, is_dir):
                    verdict = not pattern.negated
        return verdict


def count_files(path):
    total = 0
    for _root, _dirs, names in os.walk(path):
        total += len(names)
    return total


def build(root, ignore, depth, dirs_only, counts, annotate):
    lines = [os.path.basename(os.path.abspath(root)) + "/"]

    def walk(path, prefix, level):
        if depth is not None and level >= depth:
            return
        try:
            entries = sorted(os.listdir(path), key=lambda s: (not os.path.isdir(os.path.join(path, s)), s.lower()))
        except OSError:
            return
        kept = []
        for name in entries:
            if name == ".git":
                continue
            full = os.path.join(path, name)
            is_dir = os.path.isdir(full)
            if dirs_only and not is_dir:
                continue
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if ignore and ignore.ignored(rel, is_dir):
                continue
            kept.append((name, full, is_dir))

        for index, (name, full, is_dir) in enumerate(kept):
            last = index == len(kept) - 1
            branch = "`-- " if last else "|-- "
            label = name + "/" if is_dir else name
            suffix = ""
            if counts and is_dir:
                suffix = "  (%d files)" % count_files(full)
            if annotate and level == 0:
                suffix += "  # "
            lines.append(prefix + branch + label + suffix)
            if is_dir:
                walk(full, prefix + ("    " if last else "|   "), level + 1)

    walk(root, "", 0)
    return lines


def inject(target, block):
    try:
        with open(target, "r", encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        sys.stderr.write("cannot read %s: %s\n" % (target, exc))
        return 1
    if MARKER_START not in text or MARKER_END not in text:
        sys.stderr.write("add %s and %s to %s first\n" % (MARKER_START, MARKER_END, target))
        return 1
    head, rest = text.split(MARKER_START, 1)
    _old, tail = rest.split(MARKER_END, 1)
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(head + MARKER_START + "\n" + block + "\n" + MARKER_END + tail)
    print("updated %s" % target)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="treemd",
        description="Print your repo tree as clean markdown, respecting .gitignore.")
    ap.add_argument("path", nargs="?", default=".", help="root directory (default: .)")
    ap.add_argument("--depth", type=int, help="maximum depth to descend")
    ap.add_argument("--dirs-only", action="store_true", help="directories only")
    ap.add_argument("--all", action="store_true", help="ignore .gitignore, show everything but .git")
    ap.add_argument("--annotate", action="store_true", help="leave a trailing comment slot on top level entries")
    ap.add_argument("--counts", action="store_true", help="show file counts per directory")
    ap.add_argument("--out", metavar="FILE", help="write the block to FILE")
    ap.add_argument("--in-place", action="store_true",
                    help="with --out, inject between <!-- tree --> markers instead of overwriting")
    args = ap.parse_args(argv)

    root = os.path.abspath(args.path)
    if not os.path.isdir(root):
        sys.stderr.write("%s is not a directory\n" % root)
        return 1

    ignore = None if args.all else GitIgnore(root)
    lines = build(root, ignore, args.depth, args.dirs_only, args.counts, args.annotate)
    block = "```\n" + "\n".join(lines) + "\n```"

    if args.out and args.in_place:
        return inject(args.out, block)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(block + "\n")
        print("wrote %s" % args.out)
        return 0
    print(block)
    return 0


if __name__ == "__main__":
    sys.exit(main())
