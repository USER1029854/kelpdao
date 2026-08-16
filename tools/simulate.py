#!/usr/bin/env python3
"""Simulate state-changing calls from an ARBITRARY UNPRIVILEGED address against
current chain state (eth_call with a random `from`). Records, for each
value-moving / authority path, whether an unprivileged caller reverts and with
what reason -- the empirical proof of who can actually reach what.

Usage: simulate.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import chain as C
from eth_utils import keccak

RANDO = "0x00000000000000000000000000000000deadbeef"  # unprivileged caller
ADAPTER = "0x85d456b2dff1fd8245387c0bfb64dfb700e98ef3"
ENDPOINT = "0x1a44076050125825900e736c501f859c50fe728c"
RSETH = "0xa1290d69c65a6fe4df752f95823fae25cb99e5a7"
ARB_OFT = "0x4186bfc76e2e237523cbc30fd220fe055156b41f"


def enc_addr(a):
    return a[2:].rjust(64, "0").lower()


def enc_uint(n):
    return hex(n)[2:].rjust(64, "0")


def sim(label, to, data, chain, frm=RANDO, value=None, note=""):
    ok, res = C.try_call(to, data, chain=chain, frm=frm, value=value)
    verdict = "REACHED (no revert)" if ok else "REVERTED"
    reason = ""
    if not ok:
        # extract revert selector/string
        reason = res[-200:]
    print(json.dumps({"check": label, "to": to, "chain": chain, "from": frm,
                      "result": verdict, "detail": reason[:160], "note": note}))


def main():
    print("# Unprivileged-caller simulations (from = %s)" % RANDO)

    # 1. setPeer on adapter -> must revert (onlyOwner). Try to point ETH->ARB peer at attacker.
    sim("adapter.setPeer(30110, attacker)  [hijack peer]",
        ADAPTER,
        C.sel("setPeer(uint32,bytes32)") + enc_uint(30110) + enc_addr(RANDO),
        1, note="expect revert: OwnableUnauthorizedAccount")

    # 2. setDelegate on adapter -> must revert (onlyOwner)
    sim("adapter.setDelegate(attacker)  [seize LZ config authority]",
        ADAPTER,
        C.sel("setDelegate(address)") + enc_addr(RANDO),
        1, note="expect revert: onlyOwner")

    # 3. setConfig on endpoint for adapter -> must revert (only delegate)
    #    setConfig(address oapp, address lib, SetConfigParam[]) — encode empty array
    setcfg = (C.sel("setConfig(address,address,(uint32,uint32,bytes)[])") +
              enc_addr(ADAPTER) + enc_addr("0xc02ab410f0734efa3f14628780e6e695156024c2") +
              enc_uint(96) + enc_uint(0))
    sim("endpoint.setConfig(adapter, recvLib, [])  [rewrite DVN config]",
        ENDPOINT, setcfg, 1, note="expect revert: only delegate can set config")

    # 4. lzReceive directly on adapter -> must revert (OnlyEndpoint) since from != endpoint
    #    lzReceive((uint32,bytes32,uint64) origin, bytes32 guid, bytes message, address executor, bytes extraData)
    origin = enc_uint(30110) + enc_addr(ARB_OFT) + enc_uint(1)  # srcEid, sender, nonce
    lzr = (C.sel("lzReceive((uint32,bytes32,uint64),bytes32,bytes,address,bytes)") +
           origin + "11".rjust(64, "0") +      # guid
           enc_uint(160) +                      # offset message
           enc_addr(RANDO) +                    # executor
           enc_uint(288) +                      # offset extraData
           enc_uint(0) +                        # message len 0
           enc_uint(0))                         # extraData len 0
    sim("adapter.lzReceive(...)  [forge unlock directly]",
        ADAPTER, lzr, 1, note="expect revert: OnlyEndpoint (msg.sender != endpoint)")

    # 5. send() on adapter from rando with no approval/balance -> must revert
    #    just probe the debit path fails without tokens
    sim("adapter.approvalRequired() [read, sanity]",
        ADAPTER, C.sel("approvalRequired()"), 1, note="read-only sanity")

    # 6. rsETH.mint from rando -> must revert (MINTER_ROLE)
    sim("rsETH.mint(attacker, 1e24)  [mint locked asset]",
        RSETH, C.sel("mint(address,uint256)") + enc_addr(RANDO) + enc_uint(10**24),
        1, note="expect revert: not MINTER_ROLE")

    # 7. Arbitrum OFT setPeer from rando -> must revert
    sim("arbOFT.setPeer(30101, attacker)  [hijack ETH peer from ARB]",
        ARB_OFT, C.sel("setPeer(uint32,bytes32)") + enc_uint(30101) + enc_addr(RANDO),
        42161, note="expect revert: onlyOwner")

    # 8. Arbitrum OFT lzReceive direct -> must revert OnlyEndpoint
    sim("arbOFT.lzReceive(...)  [forge mint directly on ARB]",
        ARB_OFT, lzr, 42161, note="expect revert: OnlyEndpoint")


if __name__ == "__main__":
    main()
