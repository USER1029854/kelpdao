#!/usr/bin/env python3
"""Fetch a batch of contracts into the tree, auto-resolving proxy -> impl.

Reads a JSON list of {addr, chain, dest_root, label} on argv[1] (a file).
For proxies, also fetches the implementation into <label>_impl and records the
link. Emits a summary JSON to stdout.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(__file__)


def fetch(addr, chain, dest_root, label):
    r = subprocess.run(
        [sys.executable, os.path.join(HERE, "fetch_source.py"), addr, str(chain), dest_root, label],
        capture_output=True, text=True,
    )
    line = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "{}"
    try:
        return json.loads(line)
    except Exception:
        return {"address": addr, "error": r.stderr[-400:] or "no output", "label": label}


def main():
    jobs = json.load(open(sys.argv[1]))
    summary = []
    for j in jobs:
        addr, chain = j["addr"], j["chain"]
        dest_root, label = j["dest_root"], j["label"]
        res = fetch(addr, chain, dest_root, label)
        res["label"] = label
        summary.append(res)
        # resolve proxy implementation
        impl = res.get("implementation")
        if res.get("proxy") and impl and int(impl, 16) != 0:
            ires = fetch(impl, chain, dest_root, label + "_impl")
            ires["label"] = label + "_impl"
            ires["is_impl_of"] = addr
            summary.append(ires)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
