#!/usr/bin/env python3
# Reject duplicate JSON object keys and non-object / malformed top level.
# Exit 0 = structurally valid with no duplicate keys; exit 2 otherwise.
# Import-free, stdlib-only, reads the file path from argv[1]. Never prints the
# body; prints only a one-line diagnostic category on failure.
import json
import sys


def dup_hook(pairs):
    # Reject duplicate keys anywhere in the tree.
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"duplicate key: {k}")
        d[k] = v
    return d


try:
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        data = json.load(f, object_pairs_hook=dup_hook)
except json.JSONDecodeError:
    print("malformed")
    sys.exit(2)
except ValueError as e:
    print("duplicate-key")
    sys.exit(2)
if not isinstance(data, dict):
    print("non-object")
    sys.exit(2)
print("valid")
sys.exit(0)
