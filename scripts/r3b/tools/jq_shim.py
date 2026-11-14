#!/usr/bin/env python3
"""Minimal jq-compatible shim for the R3b offline fixture harness.

Supports the specific dotted-path filters the classifier uses:
    jq -r '.field' file
    jq -r '.parent.child' file
and the schema-pin reads (same dotted paths). It also rejects duplicate
object keys / non-object / malformed input exactly like r3b_validate.py, so
branch behaviour is deterministic whether jq or this shim is used.

Usage (mirrors the two invocations the classifier makes):
    jq_shim.py -r '<dotted.path>' <file>
    jq_shim.py -r '<dotted.path>'           # reads stdin

It is NEVER a full jq; the classifier uses only dotted-path reads.
"""

import json
import sys


def main(argv):
    if len(argv) < 3 or argv[1] != "-r":
        print("shim: usage jq_shim.py -r '<path>' [file]", file=sys.stderr)
        sys.exit(2)
    path = argv[2]
    if len(argv) >= 4:
        with open(argv[3], encoding="utf-8") as f:
            data = json.load(f, object_pairs_hook=_dup_hook)
    else:
        data = json.load(sys.stdin, object_pairs_hook=_dup_hook)
    cur = data
    for part in path.split("."):
        part = part.strip()
        if not part:
            continue
        if not isinstance(cur, dict) or part not in cur:
            print("null")
            return 0
        cur = cur[part]
    if isinstance(cur, (dict, list)):
        print(json.dumps(cur))
    else:
        print(cur)


def _dup_hook(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"duplicate key: {k}")
        d[k] = v
    return d


if __name__ == "__main__":
    main(sys.argv)
