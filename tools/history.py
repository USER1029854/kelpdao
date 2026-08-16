#!/usr/bin/env python3
"""Pull historical evidence for the adapter:
   1. OFTReceived events (every unlock/credit the adapter performed)
   2. rsETH Transfer events OUT of the adapter (the actual token movement)
   3. UlnConfigSet events on the receive library naming the adapter (DVN config
      history -- shows the 1-of-1 -> 4-of-4 transition)

Usage: history.py <mode>  where mode in {unlocks, drain, ulnhistory}
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import chain as C
from eth_utils import keccak
from eth_abi import decode as abi_decode

ADAPTER = "0x85d456b2dff1fd8245387c0bfb64dfb700e98ef3"
RSETH = "0xa1290d69c65a6fe4df752f95823fae25cb99e5a7"
RECVLIB = "0xc02ab410f0734efa3f14628780e6e695156024c2"
CREATE_BLOCK = 19166120

OFT_RECEIVED = "0x" + keccak(text="OFTReceived(bytes32,uint32,address,uint256)").hex()
OFT_SENT = "0x" + keccak(text="OFTSent(bytes32,uint32,address,uint256,uint256)").hex()
TRANSFER = "0x" + keccak(text="Transfer(address,address,uint256)").hex()
ULN_CONFIG_SET = "0x" + keccak(text="UlnConfigSet(address,uint32,(uint64,uint8,uint8,uint8,address[],address[]))").hex()


def pad(addr):
    return "0x" + addr[2:].rjust(64, "0").lower()


def unlocks():
    # OFTReceived: topic0 sig, srcEid indexed? In OFTCore, event OFTReceived(bytes32 indexed guid, uint32 srcEid, address indexed toAddress, uint256 amountReceivedLD)
    logs = C.get_logs(address=ADAPTER, topic0=OFT_RECEIVED, from_block=CREATE_BLOCK, chain=1)
    out = []
    for lg in logs:
        # guid indexed(t1), toAddress indexed(t2); data = srcEid(32) + amount(32)
        data = bytes.fromhex(lg["data"][2:])
        src_eid = int.from_bytes(data[0:32], "big")
        amount = int.from_bytes(data[32:64], "big")
        to = "0x" + lg["topics"][2][-40:]
        out.append({"block": int(lg["blockNumber"], 16), "tx": lg["transactionHash"],
                    "srcEid": src_eid, "to": to, "amount": amount,
                    "amount_rseth": amount / 1e18})
    out.sort(key=lambda x: -x["amount"])
    return out


def drain():
    logs = C.get_logs(address=RSETH, topic0=TRANSFER, from_block=CREATE_BLOCK, chain=1,
                      extra={"topic1": pad(ADAPTER)})  # from == adapter
    out = []
    for lg in logs:
        amount = int(lg["data"], 16)
        to = "0x" + lg["topics"][2][-40:]
        out.append({"block": int(lg["blockNumber"], 16), "tx": lg["transactionHash"],
                    "to": to, "amount": amount, "amount_rseth": amount / 1e18})
    out.sort(key=lambda x: -x["amount"])
    return out


def uln_history():
    logs = C.get_logs(address=RECVLIB, topic0=ULN_CONFIG_SET, from_block=CREATE_BLOCK, chain=1)
    out = []
    for lg in logs:
        data = bytes.fromhex(lg["data"][2:])
        try:
            oapp, eid, cfg = abi_decode(
                ["address", "uint32", "(uint64,uint8,uint8,uint8,address[],address[])"], data)
        except Exception as e:
            continue
        if oapp.lower() != ADAPTER:
            continue
        out.append({"block": int(lg["blockNumber"], 16), "tx": lg["transactionHash"],
                    "eid": eid, "confirmations": cfg[0], "requiredDVNCount": cfg[1],
                    "optionalDVNCount": cfg[2], "optionalDVNThreshold": cfg[3],
                    "requiredDVNs": [a.lower() for a in cfg[4]],
                    "optionalDVNs": [a.lower() for a in cfg[5]]})
    out.sort(key=lambda x: x["block"])
    return out


if __name__ == "__main__":
    mode = sys.argv[1]
    print(json.dumps({"unlocks": unlocks, "drain": drain, "ulnhistory": uln_history}[mode](), indent=2))
