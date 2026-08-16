#!/usr/bin/env python3
"""Consolidated live state + configuration snapshot for the whole graph.
Writes evidence/STATE_SNAPSHOT.json. All values are read from current chain
state; block heights are recorded for reproducibility.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import chain as C

ADAPTER = "0x85d456b2dff1fd8245387c0bfb64dfb700e98ef3"
RSETH = "0xa1290d69c65a6fe4df752f95823fae25cb99e5a7"
REMOTES = {
    "Arbitrum": (42161, "0x4186bfc76e2e237523cbc30fd220fe055156b41f"),
    "Mantle": (5000, "0x4186bfc76e2e237523cbc30fd220fe055156b41f"),
    "Base": (8453, "0x1bc71130a0e39942a7658878169764bbd8a45993"),
    "Ink": (57073, "0xc3eacf0612346366db554c991d7858716db09f58"),
}


def wei(v):
    return v / 1e18 if v is not None else None


def main():
    snap = {"blocks": {}, "target": {}, "solvency": {}, "authority": {}, "config": {}}
    snap["blocks"]["ethereum"] = C.block_number(1)

    locked = C.read_uint(RSETH, "balanceOf(address)", 1)  # wrong sig arg; do proper
    # balanceOf needs arg
    data = C.sel("balanceOf(address)") + ADAPTER[2:].rjust(64, "0").lower()
    ok, r = C.try_call(RSETH, data, chain=1)
    locked = int(r, 16) if ok else None

    snap["target"] = {
        "adapter": ADAPTER,
        "locked_rseth": wei(locked),
        "token": C.read_addr(ADAPTER, "token()", 1),
        "endpoint": C.read_addr(ADAPTER, "endpoint()", 1),
        "owner": C.read_addr(ADAPTER, "owner()", 1),
        "msgInspector": C.read_addr(ADAPTER, "msgInspector()", 1),
        "decimalConversionRate": C.read_uint(ADAPTER, "decimalConversionRate()", 1),
        "approvalRequired": None,
    }
    # endpoint delegate
    d = C.sel("delegates(address)") + ADAPTER[2:].rjust(64, "0").lower()
    ok, r = C.try_call("0x1a44076050125825900e736c501f859c50fe728c", d, chain=1)
    snap["authority"]["endpoint_delegate"] = ("0x" + r[-40:]) if ok and r != "0x" else None
    snap["authority"]["adapter_owner"] = snap["target"]["owner"]

    remote_total = 0.0
    snap["solvency"]["remotes"] = {}
    for name, (cid, addr) in REMOTES.items():
        try:
            b = C.block_number(cid)
        except Exception:
            b = None
        snap["blocks"][name.lower()] = b
        ok, r = C.try_call(addr, C.sel("totalSupply()"), chain=cid)
        ts = int(r, 16) if ok and r not in (None, "0x") else None
        snap["solvency"]["remotes"][name] = {"oft": addr, "chain": cid, "totalSupply": wei(ts)}
        if ts:
            remote_total += ts / 1e18

    snap["solvency"]["locked_rseth_ethereum"] = wei(locked)
    snap["solvency"]["sum_remote_oft_supply"] = round(remote_total, 6)
    snap["solvency"]["surplus_locked_minus_remote"] = round((wei(locked) or 0) - remote_total, 6)
    snap["solvency"]["solvent"] = (wei(locked) or 0) >= remote_total

    # rsETH supply
    ok, r = C.try_call(RSETH, C.sel("totalSupply()"), chain=1)
    snap["config"]["rseth_total_supply_ethereum"] = wei(int(r, 16)) if ok else None

    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidence/STATE_SNAPSHOT.json"), "w") as f:
        json.dump(snap, f, indent=2)
    print(json.dumps(snap, indent=2))


if __name__ == "__main__":
    main()
