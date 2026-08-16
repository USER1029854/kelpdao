#!/usr/bin/env python3
"""Resolve the live LayerZero V2 configuration for an OApp.

This is the heart of the audit: it reads, from current chain state, the peer
set, the send/receive message libraries, and the ULN (DVN) config for every
active channel -- required DVNs, optional DVN count/threshold, and block
confirmations. The receive-side ULN config governs whether a forged inbound
message can trigger the adapter's unlock path; a 1-of-1 required DVN is exactly
the configuration that was exploited.

Usage: lz_config.py <oapp_addr> <chainid> <endpoint_addr> > evidence.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import chain as C
from eth_abi import decode as abi_decode
from eth_abi import encode as abi_encode

# LayerZero V2 endpoint ids -> human chain name (mainnet mesh).
EIDS = {
    30101: "Ethereum", 30102: "BSC", 30106: "Avalanche", 30109: "Polygon",
    30110: "Arbitrum", 30111: "Optimism", 30112: "Fantom", 30125: "Celo",
    30145: "Gnosis", 30151: "Metis", 30153: "Coredao", 30165: "Zora",
    30176: "Kava", 30177: "Mantle-legacy", 30181: "Mantle", 30183: "Linea",
    30184: "Base", 30195: "zkSync", 30214: "Scroll", 30217: "Manta",
    30231: "Aurora", 30243: "Blast", 30255: "Fraxtal", 30260: "Mode",
    30265: "Zircuit", 30267: "Xai", 30274: "XLayer", 30280: "Sei",
    30284: "Iota", 30290: "Hemi", 30294: "Berachain", 30295: "ApeChain",
    30312: "Swell", 30320: "Bitlayer", 30332: "Sonic", 30338: "Corn",
    30346: "Ink-alt", 30362: "Unichain", 30375: "Story",
    30339: "Ink", 30320: "Bitlayer",
}

CONFIG_TYPE_EXECUTOR = 1
CONFIG_TYPE_ULN = 2


def peers(oapp, chain):
    """Return {eid: peer_bytes32_hex} for every non-zero configured peer."""
    out = {}
    for eid in EIDS:
        ok, r = C.try_call(oapp, C.sel("peers(uint32)") + hex(eid)[2:].rjust(64, "0"), chain=chain)
        if ok and r and r != "0x" and int(r, 16) != 0:
            out[eid] = r
    return out


def _call_addr(to, data, chain):
    ok, r = C.try_call(to, data, chain=chain)
    if not ok or not r or r == "0x":
        return None
    return C.addr_from_word(r)


def get_send_library(endpoint, oapp, dst_eid, chain):
    data = (C.sel("getSendLibrary(address,uint32)") +
            oapp[2:].rjust(64, "0").lower() + hex(dst_eid)[2:].rjust(64, "0"))
    return _call_addr(endpoint, data, chain)


def get_receive_library(endpoint, oapp, src_eid, chain):
    # returns (address lib, bool isDefault)
    data = (C.sel("getReceiveLibrary(address,uint32)") +
            oapp[2:].rjust(64, "0").lower() + hex(src_eid)[2:].rjust(64, "0"))
    ok, r = C.try_call(endpoint, data, chain=chain)
    if not ok or not r or r == "0x":
        return None, None
    raw = bytes.fromhex(r[2:])
    lib = "0x" + raw[12:32].hex()
    is_default = int.from_bytes(raw[32:64], "big") == 1
    return lib, is_default


def get_config(endpoint, oapp, lib, eid, cfg_type, chain):
    """endpoint.getConfig(oapp, lib, eid, configType) -> bytes"""
    data = (C.sel("getConfig(address,address,uint32,uint32)") +
            oapp[2:].rjust(64, "0").lower() +
            lib[2:].rjust(64, "0").lower() +
            hex(eid)[2:].rjust(64, "0") +
            hex(cfg_type)[2:].rjust(64, "0"))
    ok, r = C.try_call(endpoint, data, chain=chain)
    if not ok or not r or r == "0x":
        return None, ("err:" + r if not ok else None)
    # bytes return: offset(32) + len(32) + data
    raw = bytes.fromhex(r[2:])
    off = int.from_bytes(raw[0:32], "big")
    ln = int.from_bytes(raw[off:off + 32], "big")
    payload = raw[off + 32: off + 32 + ln]
    return payload, None


def decode_uln(payload):
    """UlnConfig: (uint64 confirmations, uint8 requiredDVNCount, uint8
    optionalDVNCount, uint8 optionalDVNThreshold, address[] requiredDVNs,
    address[] optionalDVNs)"""
    if not payload:
        return None
    try:
        # getConfig returns abi.encode(ulnConfig): a single dynamic tuple with a
        # leading offset word. Decode as a tuple type so offsets resolve.
        (t,) = abi_decode(
            ["(uint64,uint8,uint8,uint8,address[],address[])"],
            payload,
        )
    except Exception as e:
        return {"decode_error": str(e), "raw": payload.hex()}
    return {
        "confirmations": t[0],
        "requiredDVNCount": t[1],
        "optionalDVNCount": t[2],
        "optionalDVNThreshold": t[3],
        "requiredDVNs": [a.lower() for a in t[4]],
        "optionalDVNs": [a.lower() for a in t[5]],
    }


def decode_executor(payload):
    """ExecutorConfig: (uint32 maxMessageSize, address executor)"""
    if not payload:
        return None
    try:
        vals = abi_decode(["uint32", "address"], payload)
    except Exception as e:
        return {"decode_error": str(e), "raw": payload.hex()}
    return {"maxMessageSize": vals[0], "executor": vals[1]}


def main():
    oapp = sys.argv[1].lower()
    chain = int(sys.argv[2])
    endpoint = sys.argv[3].lower()

    result = {"oapp": oapp, "chain": chain, "endpoint": endpoint,
              "delegate": None, "channels": {}}

    # delegate
    data = C.sel("delegates(address)") + oapp[2:].rjust(64, "0").lower()
    result["delegate"] = _call_addr(endpoint, data, chain)

    ps = peers(oapp, chain)
    for eid, peer in sorted(ps.items()):
        entry = {"eid": eid, "chain_name": EIDS.get(eid, "?"), "peer": peer,
                 "peer_addr": "0x" + peer[-40:]}
        # RECEIVE side (inbound -> unlock path)
        rlib, is_def = get_receive_library(endpoint, oapp, eid, chain)
        entry["receive_library"] = rlib
        entry["receive_library_is_default"] = is_def
        if rlib and int(rlib, 16) != 0:
            uln_payload, err = get_config(endpoint, oapp, rlib, eid, CONFIG_TYPE_ULN, chain)
            entry["receive_uln"] = decode_uln(uln_payload) if uln_payload else {"error": err}
        # SEND side (outbound)
        slib = get_send_library(endpoint, oapp, eid, chain)
        entry["send_library"] = slib
        if slib and int(slib, 16) != 0:
            suln, serr = get_config(endpoint, oapp, slib, eid, CONFIG_TYPE_ULN, chain)
            entry["send_uln"] = decode_uln(suln) if suln else {"error": serr}
            sexec, xerr = get_config(endpoint, oapp, slib, eid, CONFIG_TYPE_EXECUTOR, chain)
            entry["send_executor"] = decode_executor(sexec) if sexec else {"error": xerr}
        result["channels"][str(eid)] = entry

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
