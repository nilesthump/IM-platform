"""Verify each registered reference in a restored PostgreSQL + A01 snapshot."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("volume", type=Path)
    args = parser.parse_args()
    if not args.volume.is_dir():
        raise NotADirectoryError(args.volume)
    query = """SELECT json_build_array(plugin_id,version,package_hash)
               FROM plugin_artifacts ORDER BY plugin_id,version"""
    rows = subprocess.check_output(
        ["psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-c", query],
    )
    damaged = 0
    total = 0
    for line in rows.splitlines():
        # Frame psql records before decoding UTF-8. A Unicode line separator is JSON data.
        plugin, version, expected = json.loads(line.decode("utf-8"))
        total += 1
        result = "unverifiable digest"
        if re.fullmatch("[0-9a-fA-F]{64}", expected):
            expected = expected.lower()
            try:
                with (args.volume / expected).open("rb") as blob:
                    actual = hashlib.file_digest(blob, "sha256").hexdigest()
            except FileNotFoundError:
                result = "missing"
            else:
                result = "ok" if actual == expected else "damaged"
        if result != "ok":
            damaged += 1
        print(json.dumps(dict(pluginId=plugin, version=version, result=result)))
    print(f"Checked {total} registered versions, {damaged} failed", file=sys.stderr)
    return int(bool(damaged))


if __name__ == "__main__":
    sys.exit(main())
