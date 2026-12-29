#!/usr/bin/env python3
# Use rsync to create stub testing files locally

import subprocess
import argparse
from pathlib import Path
import shlex
import sys


def stub_directories(ini: Path, distros: list) -> list:
    """Find the fixed directory prefix of each selected location glob."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import genisolist

    sections = genisolist.select_distros(genisolist.process_ini(ini), distros)
    aliases = list(sections.get("%alias%", {}).items())
    directories = set()
    for name, section in sections.items():
        if name.startswith("%"):
            continue
        for location in genisolist.get_locations(section, aliases):
            path = Path(location)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f"Expected a mirror-relative location: {location}")
            directory = Path()
            for part in path.parts[:-1]:
                if any(char in part for char in "*?["):
                    break
                directory /= part
            if not directory.parts:
                raise ValueError(f"No fixed mirror directory in location: {location}")
            directories.add(directory)

    # rsync already lists all descendants of each requested directory.
    return sorted(d for d in directories if directories.isdisjoint(d.parents))


def main(upstream: str, dist: Path, extra_args: list) -> None:
    p = subprocess.run(
        ["rsync", "-a", "--no-motd", "-r", "--list-only", *extra_args, upstream],
        stdout=subprocess.PIPE,
        text=True,
    )
    if p.returncode != 0:
        print("Failed to run rsync")
        exit(1)
    for line in p.stdout.splitlines():
        line = line.strip()
        splitted = line.split(maxsplit=4)
        perm = splitted[0]
        path = splitted[-1]
        if perm.startswith("d"):
            dist.joinpath(path).mkdir(parents=True, exist_ok=True)
        elif perm.startswith("l"):
            # well that's a bit tricky
            path = path.split(" -> ", maxsplit=1)
            target = path[1]
            symlink = dist.joinpath(path[0])
            try:
                symlink.symlink_to(target)
            except FileExistsError:
                # check if the symlink is the same as the target
                if symlink.is_symlink():
                    symlink_target = symlink.readlink()
                    if str(symlink_target) == target:
                        continue
                    else:
                        print(symlink_target, target)
                print(
                    "Symlink already exists -- maybe you should nuke the dist directory first?"
                )
                print("Symlink:", symlink)
                print("Target:", target)
                exit(-1)
        else:
            dist.joinpath(path).touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate stub files for testing rsync"
    )
    parser.add_argument(
        "upstream",
        type=str,
        help="Upstream URL, e.g. rsync://example.com/ubuntu/ or rsync://example.com/ with --ini",
    )
    parser.add_argument(
        "--dist",
        type=Path,
        default=Path("."),
        help="Path to save stub files, defaults to current directory",
    )
    parser.add_argument(
        "--extra-args",
        type=str,
        default="",
        help="Extra arguments to pass to rsync (split by shlex)",
    )
    parser.add_argument("--ini", type=Path, help="Read locations from this ini file")
    parser.add_argument(
        "-T",
        "--test",
        nargs="+",
        metavar="DISTRO",
        help="Only fetch listings for the specified distros (requires --ini)",
    )
    args = parser.parse_args()

    extra_args = shlex.split(args.extra_args)
    if not args.ini and not args.test:
        main(args.upstream, args.dist, extra_args)
    elif not args.ini or not args.test:
        parser.error("--ini and --test must be used together")
    else:
        try:
            directories = stub_directories(args.ini, args.test)
        except ValueError as e:
            parser.error(str(e))
        for directory in directories:
            upstream = f"{args.upstream.rstrip('/')}/{directory.as_posix()}/"
            main(upstream, args.dist / directory, extra_args)
