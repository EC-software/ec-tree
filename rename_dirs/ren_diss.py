#!/usr/bin/env python3
"""
tidify_folders.py -- normalise folder names across a directory tree.

For every folder in the tree (top-down, depth-first) each immediate sub-folder
name is rewritten so that it:

  1. has underscores replaced by spaces           ("my_folder" -> "My Folder")
  2. has runs of whitespace collapsed to one space, and ends trimmed
  3. is in title case, every word starting upper  ("littel richard" -> "Littel Richard")
  4. is made unique: if the wanted name is already taken in that folder,
     "_1", "_2", ... is appended so nothing is merged or overwritten.

Only folders are renamed. Files are never touched, but they *do* reserve their
names, so a folder is never renamed on top of an existing file.

The root you pass in is not itself renamed -- only its contents.

Examples
--------
    python tidify_folders.py --dry-run ~/Music      # preview
    python tidify_folders.py ~/Music                # do it

Works on Linux, macOS and Windows (pathlib + os.rename). On Windows the
260-character path limit still applies; names that are too long simply fail
and are reported.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from pathlib import Path


# --------------------------------------------------------------------------- #
# Name rules
# --------------------------------------------------------------------------- #

def _title_word(word: str) -> str:
    """Title-case a single word: first letter upper, the rest lower.

    Words that begin with a digit keep their first letter lower so that
    "2nd" stays "2nd" instead of becoming "2Nd".
    """
    low = word.lower()
    for i, ch in enumerate(low):
        if ch.isalpha():
            if i > 0 and low[i - 1].isdigit():
                return low                      # 2nd, 3d, 4th ...
            return low[:i] + ch.upper() + low[i + 1:]
    return low                                  # no letters at all ("---", "42")


def normalise_name(name: str) -> str:
    """Apply all renaming rules to a folder name. May return ""."""
    # replace('_', ' ') first, then split() on *any* whitespace (spaces, tabs...)
    # and join with a single space -- that collapses runs and trims the ends.
    words = name.replace("_", " ").split()
    return " ".join(_title_word(w) for w in words)


# --------------------------------------------------------------------------- #
# Filesystem helpers
# --------------------------------------------------------------------------- #

def safe_rename(src: Path, dst: Path) -> None:
    """os.rename with a fallback for case-only renames.

    A few filesystems refuse to rename "foo" -> "Foo" in one step; hopping
    through a temporary name handles those.
    """
    try:
        os.rename(src, dst)
        return
    except OSError:
        if src.name.casefold() != dst.name.casefold():
            raise                               # a real failure, not a case hop

    tmp = src.with_name(f".{src.name}.{os.getpid()}.rename-tmp")
    os.rename(src, tmp)
    try:
        os.rename(tmp, dst)
    except OSError:
        try:                                    # try to put it back
            os.rename(tmp, src)
        except OSError:
            pass
        raise


# --------------------------------------------------------------------------- #
# The walker / renamer
# --------------------------------------------------------------------------- #

class TreeRenamer:
    def __init__(self, *, dry_run=False, include_hidden=False,
                 exact_collisions=False, out=None, err=None):
        self.dry_run = dry_run
        self.include_hidden = include_hidden
        self.exact_collisions = exact_collisions
        self.out = out or sys.stdout
        self.err = err or sys.stderr
        self.renamed = 0
        self.failed = 0
        self.skipped = 0

    # -- helpers -----------------------------------------------------------

    def _key(self, name: str) -> str:
        """Comparison key for collision detection.

        By default names are compared case-insensitively, which matches how
        Windows and default macOS filesystems behave; on Linux it is merely a
        little stricter (it also keeps "Foo" from landing next to "foo").
        """
        return name if self.exact_collisions else name.casefold()

    def _warn(self, msg: str) -> None:
        print(f"warning: {msg}", file=self.err)

    def _report(self, src: Path, new_name: str) -> None:
        prefix = "[dry-run] " if self.dry_run else ""
        print(f"{prefix}rename  {src}  ->  {new_name}", file=self.out)

    # -- traversal ---------------------------------------------------------

    def run(self, root: Path) -> None:
        """Walk the tree top-down using an explicit stack (no recursion limit)."""
        stack = [root]
        while stack:
            current = stack.pop()
            children = self._process(current)
            # reversed() so the stack pops them in sorted order (nicer output)
            stack.extend(reversed(children))

    def _process(self, directory: Path) -> list[Path]:
        """Rename the immediate sub-folders of *directory*; return their new paths."""
        try:
            with os.scandir(directory) as it:
                entries = list(it)
        except OSError as exc:
            self._warn(f"cannot list {directory}: {exc}")
            self.failed += 1
            return []

        # Everything currently in the folder reserves its name -- files too.
        taken = Counter(self._key(e.name) for e in entries)

        folders = [
            e for e in entries
            if e.is_dir(follow_symlinks=False)          # never follow symlinks
            and (self.include_hidden or not e.name.startswith("."))
        ]

        plan = [(e, normalise_name(e.name)) for e in folders]
        # Folders that are already correctly named keep their name, so they are
        # handled first; the rest go in a stable alphabetical order.
        plan.sort(key=lambda item: (item[1] != item[0].name, item[0].name))

        children: list[Path] = []
        for entry, wanted in plan:
            new_name = entry.name
            if not wanted:
                # e.g. a folder called "___" or " " -- nothing sensible to rename to
                self.skipped += 1
                self._warn(f"skipping {directory / entry.name}: name is empty after cleanup")
            elif wanted != entry.name:
                new_name = self._rename(directory, entry, wanted, taken)
            children.append(directory / new_name)
        return children

    def _rename(self, directory: Path, entry: os.DirEntry, wanted: str,
                taken: Counter) -> str:
        # Free up the old name before looking for a free target name.
        old_key = self._key(entry.name)
        taken[old_key] -= 1
        if taken[old_key] <= 0:
            del taken[old_key]

        # Pick a free name: "Wanted", then "Wanted_1", "Wanted_2", ...
        new_name = wanted
        if taken.get(self._key(new_name), 0):
            n = 1
            while taken.get(self._key(f"{wanted}_{n}"), 0):
                n += 1
            new_name = f"{wanted}_{n}"

        src = directory / entry.name
        dst = directory / new_name

        if self.dry_run:
            self._report(src, new_name)
            taken[self._key(new_name)] += 1
            self.renamed += 1
            return new_name

        try:
            safe_rename(src, dst)
        except OSError as exc:
            taken[old_key] += 1                     # roll back the bookkeeping
            self.failed += 1
            self._warn(f"cannot rename {src} -> {new_name}: {exc}")
            return entry.name

        taken[self._key(new_name)] += 1
        self.renamed += 1
        self._report(src, new_name)
        return new_name


# --------------------------------------------------------------------------- #
# Command line
# --------------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tidify_folders.py",
        description="Rename every folder under ROOT to Title Case, "
                    "with underscores turned into spaces and runs of "
                    "whitespace collapsed. Collisions get a _1, _2, ... suffix.",
    )
    parser.add_argument("root", type=Path,
                        help="top folder to work in (the folder itself is not renamed)")
    parser.add_argument("-n", "--dry-run", action="store_true",
                        help="show what would happen without renaming anything")
    parser.add_argument("--include-hidden", action="store_true",
                        help="also process folders whose name starts with '.'")
    parser.add_argument("--exact-collisions", action="store_true",
                        help="compare names case-sensitively when checking for "
                             "collisions (default: case-insensitive, which is "
                             "what Windows/macOS filesystems do)")
    args = parser.parse_args(argv)

    root: Path = args.root
    if not root.exists():
        parser.error(f"{root} does not exist")
    if not root.is_dir():
        parser.error(f"{root} is not a directory")

    renamer = TreeRenamer(
        dry_run=args.dry_run,
        include_hidden=args.include_hidden,
        exact_collisions=args.exact_collisions,
    )
    renamer.run(root)

    verb = "would be renamed" if args.dry_run else "renamed"
    summary = f"{renamer.renamed} folder(s) {verb}"
    if renamer.skipped:
        summary += f", {renamer.skipped} skipped"
    if renamer.failed:
        summary += f", {renamer.failed} failed"
    print(summary)

    return 1 if renamer.failed else 0


if __name__ == "__main__":
    sys.exit(main())
