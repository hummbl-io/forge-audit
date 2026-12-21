"""forge-audit CLI.

python -m forge_audit list gh --org hummbl-io -o gh.json
python -m forge_audit drift gh.json gitea.json
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def _gh_inventory(org: str) -> dict[str, str]:
    """Read-only repo inventory via `gh`. Requires gh auth."""
    proc = subprocess.run(
        [
            "gh",
            "api",
            f"orgs/{org}/repos?per_page=100",
            "--paginate",
            "--jq",
            r'.[] | "\(.name)\t\(.pushed_at)"',
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    inv: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        name, _, pushed = line.partition("\t")
        if not name or not pushed or pushed == "null" or "\t" in pushed or name in inv:
            raise ValueError("invalid inventory row")
        inv[name] = pushed
    return inv


def _save_inventory(path: Path, text: str) -> None:
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("expected a regular file")
    # Keep the previous snapshot until the complete replacement is closed.
    staged = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as output:
            staged = Path(output.name)
            output.write(text + "\n")
        staged.replace(path)
    except BaseException:
        if staged is not None:
            staged.unlink(missing_ok=True)
        raise


def cmd_list(args) -> int:
    if args.forge != "gh":
        print(
            f"forge '{args.forge}' not yet supported (gh only in v0.1)", file=sys.stderr
        )
        return 2
    try:
        inv = _gh_inventory(args.org)
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Could not collect a complete inventory.", file=sys.stderr)
        return 1
    text = json.dumps(inv, indent=2, sort_keys=True)
    if args.out:
        try:
            _save_inventory(Path(args.out), text)
        except (OSError, ValueError):
            print("Could not save inventory.", file=sys.stderr)
            return 1
        print(f"wrote {len(inv)} repos")
    else:
        print(text)
    return 0


def cmd_drift(args) -> int:
    from .inventory import drift, load_inventory, summarize

    print(summarize(drift(load_inventory(args.primary), load_inventory(args.mirror))))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="forge-audit", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    listing = sub.add_parser("list", help="inventory a forge's repos")
    listing.add_argument("forge", choices=["gh"])
    listing.add_argument("--org", required=True)
    listing.add_argument("-o", "--out")
    listing.set_defaults(fn=cmd_list)

    d = sub.add_parser("drift", help="compare two saved inventories")
    d.add_argument("primary")
    d.add_argument("mirror")
    d.set_defaults(fn=cmd_drift)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
