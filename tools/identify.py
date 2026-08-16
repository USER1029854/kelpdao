#!/usr/bin/env python3
"""Quick 'what is this address' probe: code size (EOA vs contract), Etherscan
verified name/proxy, and a few common getters (owner, admin, multisig
threshold). Used to triage every address the graph surfaces before deciding how
deeply to resolve it.

Usage: identify.py <chainid> <addr> [<addr> ...]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import chain as C


def probe(addr, chain):
    addr = addr.lower()
    out = {"address": addr, "chain": chain}
    code = C.get_code(addr, chain)
    out["is_contract"] = code not in (None, "0x", "0x0")
    out["code_size"] = (len(code) - 2) // 2 if out["is_contract"] else 0

    if out["is_contract"]:
        src = C.get_source(addr, chain)
        out["name"] = src.get("ContractName") or None
        out["verified"] = bool(src.get("SourceCode"))
        out["proxy"] = src.get("Proxy") == "1"
        out["impl"] = (src.get("Implementation") or "").lower() or None
        # common authority getters
        for sig, key in [
            ("owner()", "owner"),
            ("admin()", "admin"),
            ("getOwners()", "_has_getOwners"),
            ("getThreshold()", "threshold"),
            ("VERSION()", "safe_version"),
            ("quorum()", "quorum"),
            ("proxiableUUID()", "_proxiable"),
        ]:
            if sig in ("owner()", "admin()"):
                a = C.read_addr(addr, sig, chain)
                if a and int(a, 16) != 0:
                    out[key] = a
            elif sig in ("getThreshold()", "quorum()"):
                v = C.read_uint(addr, sig, chain)
                if v is not None:
                    out[key] = v
            elif sig == "VERSION()":
                ok, r = C.try_call(addr, C.sel(sig), chain=chain)
                if ok and r and r != "0x":
                    try:
                        # string
                        raw = bytes.fromhex(r[2:])
                        ln = int.from_bytes(raw[32:64], "big")
                        out[key] = raw[64:64 + ln].decode(errors="replace")
                    except Exception:
                        pass
            elif sig == "getOwners()":
                ok, r = C.try_call(addr, C.sel(sig), chain=chain)
                if ok and r and r != "0x" and len(r) > 66:
                    # decode address[]
                    raw = bytes.fromhex(r[2:])
                    n = int.from_bytes(raw[32:64], "big")
                    owners = []
                    for i in range(n):
                        w = raw[64 + i * 32: 96 + i * 32]
                        owners.append("0x" + w[-20:].hex())
                    out["safe_owners"] = owners
                    out["safe_owner_count"] = n
    else:
        out["name"] = "EOA"
    return out


def main():
    chain = int(sys.argv[1])
    res = [probe(a, chain) for a in sys.argv[2:]]
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
