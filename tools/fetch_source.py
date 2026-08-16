#!/usr/bin/env python3
"""Fetch a verified contract's source from Etherscan V2 and write it as a real
file tree, resolving proxies to their implementation.

Usage: fetch_source.py <address> <chainid> <dest_dir> [label]

Writes:
  <dest_dir>/<label-or-name>/...    the actual .sol files (multi-file layout
                                     preserved; single-file -> Contract.sol)
  <dest_dir>/<...>/_meta.json       compiler, license, proxy, impl, ctor args

Prints a JSON line describing what it found (name, verified, proxy, impl,
addresses discovered in ABI/source) so the caller can keep walking the graph.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import chain as C


def slug(s):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", s or "unknown")


def write_sources(src_field, dest, contract_name):
    """Etherscan SourceCode field is one of:
       - JSON standard-input wrapped in {{ }}  -> multi file
       - plain JSON {sources:...}              -> multi file (rare)
       - raw solidity string                   -> single file
    Returns list of written relative paths.
    """
    written = []
    s = src_field or ""
    parsed = None
    if s.startswith("{{") and s.endswith("}}"):
        parsed = json.loads(s[1:-1])
    elif s.startswith("{") and '"sources"' in s[:200]:
        try:
            parsed = json.loads(s)
        except Exception:
            parsed = None

    if parsed and "sources" in parsed:
        for path, obj in parsed["sources"].items():
            rel = path.lstrip("/")
            # avoid escaping dest
            rel = rel.replace("..", "__")
            fp = os.path.join(dest, rel)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            content = obj.get("content", "")
            with open(fp, "w") as f:
                f.write(content)
            written.append(rel)
        # stash settings for compilation
        if "settings" in parsed:
            with open(os.path.join(dest, "_standard_input_settings.json"), "w") as f:
                json.dump({"language": parsed.get("language"), "settings": parsed["settings"]}, f, indent=2)
    else:
        fp = os.path.join(dest, slug(contract_name) + ".sol")
        os.makedirs(dest, exist_ok=True)
        with open(fp, "w") as f:
            f.write(s)
        written.append(os.path.basename(fp))
    return written


ADDR_RE = re.compile(r"0x[a-fA-F0-9]{40}")


def discover_addresses_in_source(dest):
    """Scan written source for hardcoded addresses (constants, immutables set
    in-line). Cheap heuristic to catch deps not exposed as getters."""
    found = set()
    for root, _, files in os.walk(dest):
        for fn in files:
            if not fn.endswith(".sol"):
                continue
            try:
                txt = open(os.path.join(root, fn)).read()
            except Exception:
                continue
            for m in ADDR_RE.findall(txt):
                if int(m, 16) != 0:
                    found.add(m.lower())
    return sorted(found)


def main():
    addr = sys.argv[1].lower()
    chainid = int(sys.argv[2])
    dest_root = sys.argv[3]
    label = sys.argv[4] if len(sys.argv) > 4 else None

    src = C.get_source(addr, chainid)
    name = src.get("ContractName") or "unknown"
    is_verified = bool(src.get("SourceCode"))
    proxy = src.get("Proxy") == "1"
    impl = (src.get("Implementation") or "").lower()

    folder = slug(label or name or addr)
    dest = os.path.join(dest_root, folder)
    os.makedirs(dest, exist_ok=True)

    result = {
        "address": addr,
        "chain": chainid,
        "name": name,
        "verified": is_verified,
        "proxy": proxy,
        "implementation": impl or None,
        "dest": dest,
        "compiler": src.get("CompilerVersion"),
        "evm": src.get("EVMVersion"),
        "optimizer": f"{src.get('OptimizationUsed')}/{src.get('Runs')}",
        "license": src.get("LicenseType"),
        "ctor_args": src.get("ConstructorArguments"),
        "written": [],
        "hardcoded_addresses": [],
    }

    if is_verified:
        result["written"] = write_sources(src.get("SourceCode"), dest, name)
        result["hardcoded_addresses"] = discover_addresses_in_source(dest)
        # save ABI + meta
        try:
            abi = json.loads(src.get("ABI")) if src.get("ABI", "").startswith("[") else src.get("ABI")
        except Exception:
            abi = src.get("ABI")
        with open(os.path.join(dest, "_abi.json"), "w") as f:
            json.dump(abi, f, indent=2)
    else:
        # save whatever we can: bytecode
        code = C.get_code(addr, chainid)
        with open(os.path.join(dest, "_UNVERIFIED_bytecode.txt"), "w") as f:
            f.write(code)
        result["bytecode_len"] = (len(code) - 2) // 2

    with open(os.path.join(dest, "_meta.json"), "w") as f:
        json.dump(result, f, indent=2)

    print(json.dumps(result))


if __name__ == "__main__":
    main()
