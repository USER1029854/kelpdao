# 03 — Live Authority & Configuration State

Everything here is read from current chain state (`evidence/STATE_SNAPSHOT.json`,
`evidence/identify_ethereum.json`, `evidence/roles_*.json`) at Ethereum block
~25,768,490 (2026-08-16). Re-run `tools/snapshot.py` / `tools/roles.py` for a
current view.

---

## A. Who controls the bridge (the powers that matter for the $80M)

### A1. The OFT owner + LayerZero delegate — one 3-of-6 Safe, mesh-wide
`0xCbcdd778AA25476F203814214dD3E9b9c46829A1` — **Gnosis Safe, threshold 3 of 6.**

Owners (6):
```
0xfcc1c98f887c93c38deb5e38a6fb820ad3fb9dfd
0x51c59785639cca31c09d0833749e76a5d945c9f3
0x601767c4ba4134cc2e906ea7cf25eab845152a7c
0xb859dd2cb50f19a53ad25b279750ba5dec76d306
0x7aad74b7f0d60d5867b59dbd377a71783425af47
0xa85b57bd7433dcc4679d638b87d80f155a689fc1
```

**Powers over the target** (all confirmed to revert for a non-owner — see
[below](#c-unprivileged-caller-simulations) and `evidence/simulations.jsonl`):
- `setPeer(eid, peer)` — add/replace the burn sources that can trigger unlock.
- `setDelegate(addr)` — hand LayerZero config authority to any address.
- `setEnforcedOptions`, `setMsgInspector`.
- As **delegate**: `endpoint.setConfig(...)` — **rewrite the DVN set / confirmations / libraries**, including back to 1-of-1.

There is **no timelock** on any of these. This Safe is the single most important
trust assumption for the locked rsETH.

**Mesh-wide reuse — the same signer group governs every OFT deployment:**

| Chain | OFT owner/delegate | Safe | Same 6-signer group? |
|-------|--------------------|------|----------------------|
| Ethereum (adapter) | `0xCbcdd778…29A1` | 3-of-6 | — (reference) |
| Arbitrum | `0x96D97D66…922c` | 3-of-6 | **yes** (identical 6) |
| Ink | `0x7a111249…a461` | 3-of-6 | **yes** (identical 6) |
| Mantle | `0xfa3bA682…d3e9` | 3-of-6 | yes (5 shared + `0x746d6a9f…`) |
| Base | `0x7Da95539…B56d` | 3-of-6 | yes (5 shared + `0x746d6a9f…`) |

Consequence for the auditor: **3 signatures from this ~7-key group reconfigure
either or both ends of any lane.** Compromise or collusion of 3 keys reintroduces
the exact pre-conditions of the hack across the whole mesh, not just one chain.

### A2. The same Safe is also a manager inside Kelp's role registry
In **LRTConfig** (`0x947Cb4…`) the OFT Safe `0xCbcdd778…` additionally holds
`MANAGER`, `OPERATOR_ROLE`, and `PAUSER_ROLE` (`evidence/roles_lrtconfig.json`).
So the bridge-governance Safe is not isolated from the token's own governance —
worth noting when reasoning about correlated authority.

---

## B. Who controls rsETH (the locked asset)

### B1. Minting — `MINTER_ROLE` (rate-limited)
Held by two Kelp contracts (roles resolved from LRTConfig events):
- `0x036676389e…` — **LRTDepositPool** (deposit → mint)
- `0x349a73444b…` — **LRTOracle**

rsETH `mint()` carries a `checkDailyMintLimit` modifier (a per-window cap), and
mint reverts for any non-`MINTER_ROLE` caller (simulated). Minting cannot unlock
the lockbox; it is documented as authority over the asset.

### B2. Registry admin — Kelp 6-of-11 Safe
LRTConfig `DEFAULT_ADMIN_ROLE` = `0xb3696a817d01c8623e66d156b6798291fa10a46d`, a
**Gnosis Safe 6-of-11**. It can grant/revoke `MINTER_ROLE`, `BURNER_ROLE`, etc.

### B3. Upgrades — 10-day TimelockController
rsETH and LRTConfig proxies are administered by ProxyAdmin `0xb61e0e39…`, owned by
**TimelockController** `0x49bD9989E31aD35B0A62c20BE86335196A3135B1`
(`evidence/roles_timelock.json`):
- `getMinDelay()` = **864000 s = 10 days**
- `PROPOSER_ROLE` / `CANCELLER_ROLE` = the Kelp 6-of-11 Safe `0xb3696a817d…`
- `EXECUTOR_ROLE` = `0x0` (open — anyone may execute after the delay elapses)

So replacing the rsETH implementation requires a 6-of-11 proposal + 10-day delay.
This is materially stronger governance than the bridge's un-timelocked 3-of-6.

**Asymmetry worth flagging:** the *token* is protected by a 10-day timelock and a
6-of-11 Safe; the *bridge that can release the token* is protected by an
un-timelocked 3-of-6 Safe. The weaker control sits on the path that was actually
drained.

---

## C. Unprivileged-caller simulations

`tools/simulate.py` (`evidence/simulations.jsonl`) — every state-changing /
authority path called from an arbitrary unprivileged address
(`0x…deadbeef`) against **current chain state**:

| Call (from unprivileged addr) | Result | Revert |
|-------------------------------|--------|--------|
| `adapter.setPeer(30110, attacker)` | REVERT | `OwnableUnauthorizedAccount` (`0x118cdaa7`) |
| `adapter.setDelegate(attacker)` | REVERT | `OwnableUnauthorizedAccount` |
| `endpoint.setConfig(adapter, recvLib, …)` | REVERT | `LZ_Unauthorized` (`0xc4c52593`) |
| `adapter.lzReceive(forged unlock)` | REVERT | endpoint-only guard |
| `rsETH.mint(attacker, 1e24)` | REVERT | not `MINTER_ROLE` |
| `arbOFT.setPeer(30101, attacker)` | REVERT | `OwnableUnauthorizedAccount` |
| `arbOFT.lzReceive(forged mint)` | REVERT | endpoint-only guard |

Empirically, **no unprivileged address can reach any unlock, peer, delegate,
config, or mint path.** Every such path funnels back to the authorities in §A/§B.

---

## D. Configuration parameters (live)

| Parameter | Value | Source |
|-----------|-------|--------|
| `decimalConversionRate` | `1e12` (local 18 → shared 6 decimals) | adapter |
| `sharedDecimals` | 6 | adapter |
| `approvalRequired` (adapter) | true (lockbox) | adapter |
| `msgInspector` | `0x0` (disabled) | adapter |
| `enforcedOptions[eid][SEND]` | `0x0003010011010000…030d40` → lzReceive gas 200,000, uniform across all 4 channels | adapter |
| receive DVN config | 4 required / 0 optional / 64 conf, all channels | ReceiveUln302 |
| live `endpoint.delegates(adapter)` | `0xCbcdd778…` (= owner) | endpoint |

No parameter read is internally inconsistent with the code's assumptions (shared
< local decimals holds; enforced gas is uniform; delegate = owner).

---

## E. Solvency reconciliation (live)

The lockbox must hold at least as much rsETH as the sum of all remote OFT
supplies, or remote rsETH is unbacked.

| Location | rsETH |
|----------|-------|
| **Ethereum lockbox (locked)** | **42,595.796** |
| Arbitrum OFT totalSupply | 17,090.313 |
| Mantle OFT totalSupply | 1,495.039 |
| Base OFT totalSupply | 16,660.609 |
| Ink OFT totalSupply | 6,494.655 |
| **Sum of remote supply** | **41,740.616** |
| **Surplus (locked − remote)** | **+855.180** |

**Currently solvent / over-collateralized** by ~855 rsETH. (A surplus is expected:
the post-hack lockbox retains more than the outstanding remote representation.)
This is the single most important live consistency check for a lockbox bridge;
`tools/snapshot.py` recomputes it on demand.
