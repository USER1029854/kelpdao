#!/usr/bin/env python3
"""Resolve a LayerZero DVN's real authority state from chain events:
   - live quorum / signerSize
   - active signer set (net of UpdateSigner(add/remove) events)
   - DEFAULT_ADMIN_ROLE / ADMIN_ROLE / MESSAGE_LIB_ROLE holders
     (net of RoleGranted / RoleRevoked events)

A DVN's trust = {signer set, quorum, admins}. Two DVNs sharing signers or
admins are not the independent verifiers the mesh assumes them to be.

Usage: dvn_resolve.py <chainid> <dvn_addr>
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import chain as C
from eth_utils import keccak

UPDATE_SIGNER = "0x" + keccak(text="UpdateSigner(address,bool)").hex()
UPDATE_QUORUM = "0x" + keccak(text="UpdateQuorum(uint64)").hex()
ROLE_GRANTED = "0x" + keccak(text="RoleGranted(bytes32,address,address)").hex()
ROLE_REVOKED = "0x" + keccak(text="RoleRevoked(bytes32,address,address)").hex()

DEFAULT_ADMIN_ROLE = "0x" + "00" * 32
ADMIN_ROLE = "0x" + keccak(text="ADMIN_ROLE").hex()
MESSAGE_LIB_ROLE = "0x" + keccak(text="MESSAGE_LIB_ROLE").hex()
ROLE_NAMES = {DEFAULT_ADMIN_ROLE: "DEFAULT_ADMIN_ROLE", ADMIN_ROLE: "ADMIN_ROLE",
              MESSAGE_LIB_ROLE: "MESSAGE_LIB_ROLE"}


def topic_addr(t):
    return "0x" + t[-40:]


def main():
    chain = int(sys.argv[1])
    dvn = sys.argv[2].lower()
    out = {"dvn": dvn, "chain": chain}

    out["quorum"] = C.read_uint(dvn, "quorum()", chain)
    out["signerSize"] = C.read_uint(dvn, "signerSize()", chain)
    out["vid"] = C.read_uint(dvn, "vid()", chain)

    cre = C.get_creation(dvn, chain)
    from_block = 0
    if cre.get("blockNumber"):
        from_block = int(cre["blockNumber"])
    out["creation_block"] = from_block
    out["creator"] = (cre.get("contractCreator") or "").lower() or None

    # --- signers: net of UpdateSigner(address,bool) ---
    # signer is NOT indexed in this event -> in data. addr(32) + bool(32)
    logs = C.get_logs(address=dvn, topic0=UPDATE_SIGNER, from_block=from_block, chain=chain)
    signers = {}
    for lg in logs:
        data = lg["data"][2:]
        addr = "0x" + data[24:64]
        active = int(data[64:128], 16) == 1
        signers[addr.lower()] = active
    out["active_signers"] = sorted([a for a, v in signers.items() if v])
    out["removed_signers"] = sorted([a for a, v in signers.items() if not v])

    # --- roles: net of RoleGranted / RoleRevoked (role, account, sender all indexed) ---
    role_holders = {}  # role -> set(account)
    for topic, add in [(ROLE_GRANTED, True), (ROLE_REVOKED, False)]:
        lg = C.get_logs(address=dvn, topic0=topic, from_block=from_block, chain=chain)
        for e in lg:
            role = e["topics"][1]
            acct = topic_addr(e["topics"][2]).lower()
            s = role_holders.setdefault(role, set())
            if add:
                s.add(acct)
            else:
                s.discard(acct)
    out["roles"] = {ROLE_NAMES.get(r, r): sorted(v) for r, v in role_holders.items()}

    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
