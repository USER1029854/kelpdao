"""Minimal JSON-RPC + Etherscan-V2 helper used by every script in this repo.

Everything an auditor would need to re-run the evidence gathering lives here:
raw eth_call / eth_getStorageAt / eth_getCode against public RPCs (with
fallback), plus verified-source and log fetching through the Etherscan V2
multichain API.
"""
import json
import os
import time
import urllib.request
import urllib.parse

ES_KEY = os.environ.get("ETHERSCAN_KEY", "R6PYYNEX4CNFAXX4YX3K8W4NXSBGGG4QGJ")
BS_KEY = os.environ.get(
    "BLOCKSCOUT_KEY",
    "proapi_CXlzRYJyLN9T7Uxugw1KTDV51rjzCrMXVSKTfyf5Tn5CUzrqEWYCSWcXQUiKfmNB_fNH9s",
)

RPCS = {
    1: [
        "https://ethereum-rpc.publicnode.com",
        "https://eth.drpc.org",
    ],
    42161: [
        "https://arb1.arbitrum.io/rpc",
        "https://arbitrum-one-rpc.publicnode.com",
        "https://arbitrum.drpc.org",
    ],
    10: ["https://optimism-rpc.publicnode.com", "https://mainnet.optimism.io"],
    8453: ["https://base-rpc.publicnode.com", "https://mainnet.base.org"],
    56: ["https://bsc-rpc.publicnode.com", "https://binance.llamarpc.com"],
    59144: ["https://linea-rpc.publicnode.com", "https://rpc.linea.build"],
    81457: ["https://rpc.blast.io"],
    5000: ["https://rpc.mantle.xyz"],
    534352: ["https://scroll-rpc.publicnode.com", "https://rpc.scroll.io"],
    252: ["https://rpc.frax.com"],
    57073: ["https://rpc-gel.inkonchain.com", "https://rpc-qnd.inkonchain.com"],
}

CHAIN_NAMES = {
    1: "ethereum", 42161: "arbitrum", 10: "optimism", 8453: "base",
    56: "bsc", 59144: "linea", 81457: "blast", 5000: "mantle",
    534352: "scroll", 252: "fraxtal",
}


def _post(url, payload, timeout=45):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"content-type": "application/json", "user-agent": "audit/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def rpc(method, params, chain=1, retries=3):
    """JSON-RPC with endpoint fallback. Returns the `result` field.

    Raises RuntimeError carrying the node's error object so callers can
    distinguish a revert from a transport failure.
    """
    last = None
    urls = RPCS[chain]
    for attempt in range(retries):
        for u in urls:
            try:
                res = _post(u, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
                if "error" in res:
                    last = RuntimeError(f"{u}: {json.dumps(res['error'])}")
                    # A revert is a real answer, not a transport problem -- surface it.
                    msg = json.dumps(res["error"])
                    if "revert" in msg.lower() or res["error"].get("code") == 3:
                        raise last
                    continue
                return res["result"]
            except RuntimeError:
                raise
            except Exception as e:  # transport / timeout / 5xx
                last = e
                continue
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"rpc {method} failed: {last}")


def call(to, data, chain=1, frm=None, block="latest", value=None):
    """eth_call. `frm` lets us probe what an arbitrary unprivileged caller reaches."""
    tx = {"to": to, "data": data}
    if frm:
        tx["from"] = frm
    if value:
        tx["value"] = value
    return rpc("eth_call", [tx, block], chain=chain)


def try_call(to, data, chain=1, frm=None, block="latest", value=None):
    """eth_call that never raises. -> (ok: bool, result_or_error: str)"""
    try:
        return True, call(to, data, chain=chain, frm=frm, block=block, value=value)
    except Exception as e:
        return False, str(e)


def get_code(addr, chain=1, block="latest"):
    return rpc("eth_getCode", [addr, block], chain=chain)


def storage_at(addr, slot, chain=1, block="latest"):
    if isinstance(slot, int):
        slot = hex(slot)
    return rpc("eth_getStorageAt", [addr, slot, block], chain=chain)


def balance(addr, chain=1):
    return int(rpc("eth_getBalance", [addr, "latest"], chain=chain), 16)


def block_number(chain=1):
    return int(rpc("eth_blockNumber", [], chain=chain), 16)


# ---------------------------------------------------------------- etherscan

def es(params, chain=1, retries=4):
    """Etherscan V2 multichain API."""
    p = dict(params)
    p["chainid"] = str(chain)
    p["apikey"] = ES_KEY
    url = "https://api.etherscan.io/v2/api?" + urllib.parse.urlencode(p)
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"user-agent": "audit/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read().decode())
            if d.get("message") == "NOTOK" and "rate limit" in str(d.get("result", "")).lower():
                time.sleep(1.2 * (i + 1))
                last = d
                continue
            return d
        except Exception as e:
            last = e
            time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"etherscan failed: {last}")


def get_source(addr, chain=1):
    d = es({"module": "contract", "action": "getsourcecode", "address": addr}, chain)
    r = d.get("result")
    return r[0] if isinstance(r, list) and r else {}


def get_abi(addr, chain=1):
    d = es({"module": "contract", "action": "getabi", "address": addr}, chain)
    if d.get("status") == "1":
        return json.loads(d["result"])
    return None


def get_creation(addr, chain=1):
    d = es({"module": "contract", "action": "getcontractcreation", "contractaddresses": addr}, chain)
    r = d.get("result")
    return r[0] if isinstance(r, list) and r else {}


def get_logs(address=None, topic0=None, from_block=0, to_block="latest", chain=1, extra=None):
    p = {"module": "logs", "action": "getLogs", "fromBlock": str(from_block), "toBlock": str(to_block)}
    if address:
        p["address"] = address
    if topic0:
        p["topic0"] = topic0
    if extra:
        p.update(extra)
    d = es(p, chain)
    r = d.get("result")
    return r if isinstance(r, list) else []


# ------------------------------------------------------------------ helpers

def sel(sig):
    """4-byte selector for a canonical signature."""
    from eth_utils import keccak
    return "0x" + keccak(text=sig)[:4].hex()


def addr_from_word(word):
    """Last 20 bytes of a 32-byte word -> checksummed-lowercase address."""
    if word is None:
        return None
    w = word[2:] if word.startswith("0x") else word
    w = w.rjust(64, "0")
    return "0x" + w[-40:]


def is_zero(a):
    return a is None or int(a, 16) == 0 if a else True


def read_addr(to, signature, chain=1):
    """Call a no-arg getter returning an address. -> lowercase addr or None."""
    ok, r = try_call(to, sel(signature), chain=chain)
    if not ok or not r or r == "0x":
        return None
    return addr_from_word(r)


def read_uint(to, signature, chain=1):
    ok, r = try_call(to, sel(signature), chain=chain)
    if not ok or not r or r == "0x":
        return None
    return int(r, 16)
