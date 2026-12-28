"""Run a Drumstick utility with ``python -m drumstick_py.utils``."""

from __future__ import annotations

import importlib
import sys

_UTILITIES = {
    "drumgrid": "drumgrid",
    "guiplayer": "guiplayer",
    "vpiano": "vpiano",
    "dumpsmf": "dumpsmf",
    "dumpwrk": "dumpwrk",
    "dumprmi": "dumprmi",
    "dumpmid": "dumpmid",
    "playsmf": "playsmf",
    "metronome": "metronome",
    "sysinfo": "sysinfo",
}


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"-h", "--help"}:
        print("Usage: python -m drumstick_py.utils <utility> [options]")
        print("Utilities:", ", ".join(sorted(_UTILITIES)))
        return 0
    name = args.pop(0)
    module_name = _UTILITIES.get(name)
    if module_name is None:
        sys.stderr.write(f"Unknown utility: {name}\n")
        return 2
    module = importlib.import_module(f"drumstick_py.utils.{module_name}")
    return int(module.main(args))


if __name__ == "__main__":
    raise SystemExit(main())
