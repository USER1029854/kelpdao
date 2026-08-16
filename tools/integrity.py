#!/usr/bin/env python3
"""Diff the target's embedded shared building blocks against REAL upstream
(LayerZero-Labs/LayerZero-v2 and OpenZeppelin), not the project's own copy.
A doctored baseline (e.g. a weakened OAppReceiver guard or a tampered
SafeERC20) makes a diff-based review blind by construction, so this compares
the security-critical files byte-for-byte after normalizing comments and
whitespace.

Usage: integrity.py
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADAPTER = os.path.join(ROOT, "src/ethereum/RSETH_OFTAdapter")

LZ = "https://raw.githubusercontent.com/LayerZero-Labs/LayerZero-v2/main/packages/layerzero-v2/evm/oapp/contracts"
OZ = "https://raw.githubusercontent.com/OpenZeppelin/openzeppelin-contracts/v5.0.1/contracts"

# (local path under ADAPTER, upstream url) for the security-critical shared code
PAIRS = [
    ("@layerzerolabs/lz-evm-oapp-v2/contracts/oapp/OAppReceiver.sol", f"{LZ}/oapp/OAppReceiver.sol"),
    ("@layerzerolabs/lz-evm-oapp-v2/contracts/oapp/OAppCore.sol", f"{LZ}/oapp/OAppCore.sol"),
    ("@layerzerolabs/lz-evm-oapp-v2/contracts/oapp/OAppSender.sol", f"{LZ}/oapp/OAppSender.sol"),
    ("@layerzerolabs/lz-evm-oapp-v2/contracts/oapp/OApp.sol", f"{LZ}/oapp/OApp.sol"),
    ("@layerzerolabs/lz-evm-oapp-v2/contracts/oft/OFTCore.sol", f"{LZ}/oft/OFTCore.sol"),
    ("@layerzerolabs/lz-evm-oapp-v2/contracts/oft/OFTAdapter.sol", f"{LZ}/oft/OFTAdapter.sol"),
    ("@layerzerolabs/lz-evm-oapp-v2/contracts/oft/libs/OFTMsgCodec.sol", f"{LZ}/oft/libs/OFTMsgCodec.sol"),
    ("@openzeppelin/contracts/access/Ownable.sol", f"{OZ}/access/Ownable.sol"),
    ("@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol", f"{OZ}/token/ERC20/utils/SafeERC20.sol"),
    ("@openzeppelin/contracts/utils/Address.sol", f"{OZ}/utils/Address.sol"),
]


def norm(src):
    # strip // and /* */ comments, blank lines, collapse whitespace
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"//[^\n]*", "", src)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in src.splitlines()]
    return "\n".join(l for l in lines if l)


def fetch(url):
    r = subprocess.run(["curl", "-s", "-L", "-m", "30", url], capture_output=True, text=True)
    return r.stdout


def main():
    results = []
    for local, url in PAIRS:
        lp = os.path.join(ADAPTER, local)
        if not os.path.exists(lp):
            results.append({"file": local, "status": "LOCAL_MISSING"})
            continue
        local_src = open(lp).read()
        up = fetch(url)
        if not up or "404" in up[:80]:
            results.append({"file": local, "status": "UPSTREAM_UNAVAILABLE", "url": url})
            continue
        if norm(local_src) == norm(up):
            results.append({"file": local, "status": "IDENTICAL"})
        else:
            # produce a small diff
            import difflib
            d = list(difflib.unified_diff(norm(up).splitlines(), norm(local_src).splitlines(),
                                          "upstream", "embedded", lineterm="", n=1))
            results.append({"file": local, "status": "DIFFERS", "diff_lines": len(d),
                            "diff_sample": "\n".join(d[:40])})
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
