#!/usr/bin/env python3
"""Enumerate live OpenZeppelin AccessControl role holders for a contract by
replaying RoleGranted / RoleRevoked events, and resolve each named role hash.

Usage: roles.py <chainid> <addr> [role_name ...]
Extra role_name args are hashed (keccak) and labeled; DEFAULT_ADMIN_ROLE (0x00)
is always included.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import chain as C
from eth_utils import keccak

ROLE_GRANTED = "0x" + keccak(text="RoleGranted(bytes32,address,address)").hex()
ROLE_REVOKED = "0x" + keccak(text="RoleRevoked(bytes32,address,address)").hex()

DEFAULT_NAMES = [
    "MINTER_ROLE", "BURNER_ROLE", "PAUSER_ROLE", "MANAGER_ROLE",
    "ADMIN_ROLE", "OPERATOR_ROLE", "DEFAULT_ADMIN_ROLE",
    "LRT_MINTER", "LRT_BURNER",
]


def main():
    chain = int(sys.argv[1])
    addr = sys.argv[2].lower()
    names = sys.argv[3:] or DEFAULT_NAMES
    role_map = {"0x" + "00" * 32: "DEFAULT_ADMIN_ROLE"}
    for n in names:
        if n == "DEFAULT_ADMIN_ROLE":
            continue
        role_map["0x" + keccak(text=n).hex()] = n

    cre = C.get_creation(addr, chain)
    fb = int(cre["blockNumber"]) if cre.get("blockNumber") else 0

    holders = {}
    for topic, add in [(ROLE_GRANTED, True), (ROLE_REVOKED, False)]:
        for e in C.get_logs(address=addr, topic0=topic, from_block=fb, chain=chain):
            role = e["topics"][1]
            acct = ("0x" + e["topics"][2][-40:]).lower()
            s = holders.setdefault(role, set())
            s.add(acct) if add else s.discard(acct)

    out = {"address": addr, "chain": chain, "creation_block": fb, "roles": {}}
    for role, accts in holders.items():
        label = role_map.get(role, role)
        out["roles"][label] = sorted(accts)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
