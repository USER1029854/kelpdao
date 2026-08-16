# Kelp DAO rsETH LayerZero OFT Bridge — Audit Source Repository

**Target:** `RSETH_OFTAdapter` (LayerZero V2 OFT lockbox) at
[`0x85d456B2DfF1fd8245387C0BfB64Dfb700e98Ef3`](https://etherscan.io/address/0x85d456B2DfF1fd8245387C0BfB64Dfb700e98Ef3) on **Ethereum**.

This repository is a self-contained, audit-ready snapshot of the target and its
entire on-chain trust graph in both directions — everything it depends on, and
everything that holds power over it — resolved to real, readable source and
backed by live-state evidence read directly from chain. It is a source tree plus
a map, not a report about one. **Nothing that matters here is unread, unrecovered,
or unnamed;** the small number of items that genuinely resist on-chain resolution
are listed explicitly in [`docs/06_UNRESOLVED.md`](docs/06_UNRESOLVED.md).

> The original assembly made **no exploitability judgement** — it gathered what an
> auditor needs. A subsequent **security audit** of the assembled system now lives
> in [`docs/07_SECURITY_AUDIT.md`](docs/07_SECURITY_AUDIT.md), with the exhaustive
> entry-point enumeration ([`08`](docs/08_ENTRYPOINT_ENUMERATION.md)) and the
> state-dependency/composition map ([`09`](docs/09_STATE_DEPENDENCY_MAP.md)).
> **Verdict: no unprivileged on-chain economic or access vulnerability found; the
> system's safety reduces to the off-chain DVN honesty the bridge assumes** —
> the same trust that failed in April 2026.

---

## What this system is (one paragraph)

Kelp DAO's `rsETH` is a liquid restaking token native to **Ethereum**. To make it
usable on other chains, Kelp runs a **LayerZero V2 OFT mesh**: on Ethereum the
`RSETH_OFTAdapter` is a **lockbox** — you lock real rsETH in it to bridge out, and
it releases rsETH when a cross-chain message says an equivalent amount was burned
on a remote chain. On every remote chain (Arbitrum, Mantle, Base, Ink) an
`RSETH_OFT` is a **mint/burn** representation: it burns on send and mints on
receive. The adapter's own code is a thin, unmodified wrapper over LayerZero's
standard `OFTAdapter`; **its security rests almost entirely on contracts it is
wired to** — the LayerZero endpoint, the message libraries, and above all the
**DVN (verifier) configuration** that decides whether an inbound "a burn
happened" message is believed. That configuration, and the multisig that controls
it, is the whole ballgame.

## The event that makes this concrete

On **2026-04-18** the lockbox was drained of **116,500 rsETH (~$291M)** in a
single transaction
([`0x1ae232da…db4222`](https://etherscan.io/tx/0x1ae232da212c45f35c1525f851e4c41d529bf18af862d9ce9fd40bf709db4222),
block 24,908,285). The forged message was attributed to a **Bitlayer** peer
(LayerZero EID 30320) whose inbound channel was protected by a **weak (effectively
1-of-1) DVN configuration**; the attacker DDoS'd the RPC feeding that single
verifier and got it to attest a burn that never happened. The adapter's own code
behaved exactly as written — it trusted the endpoint, the endpoint trusted the
DVN set, and the DVN set was one signer. The full on-chain reconstruction is in
[`docs/02_LAYERZERO_CONFIG_AND_EXPLOIT.md`](docs/02_LAYERZERO_CONFIG_AND_EXPLOIT.md).

**Today the lockbox still holds 42,595.80 rsETH (~$80M)** and the configuration
has been hardened (4 required DVNs, all peers but four chains removed). But the
**same multisig that could set 1-of-1 before can set it again** — see the
authority analysis.

---

## Headline findings (all read from live chain state)

| # | Finding | Where |
|---|---------|-------|
| 1 | Target is **canonical, unmodified** LayerZero `OFTAdapter`; the bespoke contract adds only constructor wiring. Its unlock path is `endpoint → lzReceive → peer check → _credit → safeTransfer`. | [01](docs/01_TRUST_GRAPH.md) |
| 2 | The real security control is the **receive-side DVN config**. It is **currently hardened**: 4 required DVNs (LayerZero Labs, Horizen, Canary, Nethermind), 0 optional, 64 confirmations, on all 4 live inbound channels. | [02](docs/02_LAYERZERO_CONFIG_AND_EXPLOIT.md) |
| 3 | **Residual authority risk:** owner **and** LayerZero delegate is a **Gnosis Safe 3-of-6** (`0xCbcd…29A1`). It can rewrite the DVN set back to 1-of-1, add peers, or change the delegate — the exact powers whose misuse enabled the hack. The **same 6-signer 3-of-6 group governs all five OFT deployments** across chains. | [03](docs/03_AUTHORITY_AND_STATE.md) |
| 4 | The **off-chain DVN operators and their RPC feeds** are the trust root that was actually broken. Two of the four required DVNs internally require only **1 signer** (`quorum=1`); the Nethermind 1-of-1 uses the **same signer key on Ethereum and Arbitrum**. | [04](docs/04_OFFCHAIN_TRUST.md) |
| 5 | **Solvency (live):** locked **42,595.80** rsETH ≥ sum of remote OFT supply **41,740.62** rsETH → **~855 rsETH surplus buffer**, system currently over-collateralized. | [03](docs/03_AUTHORITY_AND_STATE.md) |
| 6 | **Integrity: no doctored baseline.** OpenZeppelin files byte-identical to v5.0.1; LZ core files identical or differing only by documented version drift with guards intact; on-chain LZ infra at **canonical LayerZero addresses**. | [05](docs/05_INTEGRITY.md) |
| 7 | **rsETH itself** is mintable only by two Kelp contracts (subject to a daily limit) and upgradeable only through a **10-day TimelockController** (proposer = Kelp 6-of-11 Safe). | [03](docs/03_AUTHORITY_AND_STATE.md) |

---

## How to navigate

```
src/                     REAL SOURCE of every contract in the graph (718 .sol files, 30 deployments)
  ethereum/
    RSETH_OFTAdapter/     <- THE TARGET (verified, multi-file, compiler settings preserved)
    rsETH_token/          rsETH proxy+impl, LRTConfig proxy+impl (role registry)
    rsETH_minting/        LRTDepositPool, LRTOracle (the two MINTER_ROLE holders)
    LayerZero/            EndpointV2, Send/ReceiveUln302, Executor(+impl), DVNs/ (4)
    authority/            the 3-of-6 owner/delegate Gnosis Safe (proxy+impl)
  arbitrum/               RSETH_OFT + its LayerZero libs + DVNs (burn-source peer)
  mantle/ base/ ink/      the other three remote RSETH_OFT peers
docs/                    THE MAP + THE AUDIT
  01–06                    trust graph, exploit, authority/state, off-chain trust, integrity, unresolved
  07 SECURITY_AUDIT        system model, on/off-chain boundary, verdict
  08 ENTRYPOINT_ENUMERATION   artifact 1: every entry point, guard, non-exploitability reason
  09 STATE_DEPENDENCY_MAP     artifact 2: what writes/reads each state, compositions worked
  10 AUDIT_DEEP_DIVE          pass 2: endpoint-level proof of field-binding, replay, quorum, config coherence
evidence/                machine-readable live-state artifacts (JSON) behind every claim in docs/
tools/                   the scripts used to gather everything; re-runnable by the auditor (see below)
ADDRESS_INDEX.md         every address -> what it is -> file location
```

Start with [`docs/01_TRUST_GRAPH.md`](docs/01_TRUST_GRAPH.md), then the exploit
reconstruction in [`02`](docs/02_LAYERZERO_CONFIG_AND_EXPLOIT.md). The
**unresolved list** [`06`](docs/06_UNRESOLVED.md) is the honest boundary of what
could and could not be pinned down.

## Reproducing the evidence

Everything in `evidence/` was produced by the scripts in `tools/` against public
RPCs and the Etherscan V2 / Blockscout APIs. They need only Python 3 with
`eth-abi`, `eth-utils`, `pycryptodome`, and (for a few checks) Foundry's `cast`.

```bash
export ETHERSCAN_KEY=...            # Etherscan V2 multichain key
python3 tools/lz_config.py   0x85d456B2DfF1fd8245387C0BfB64Dfb700e98Ef3 1 0x1a44076050125825900e736c501f859c50fe728c
python3 tools/dvn_resolve.py 1 0xa59ba433ac34d2927232918ef5b2eaafcf130ba5
python3 tools/simulate.py           # unprivileged-caller reverts
python3 tools/snapshot.py           # live solvency + authority snapshot
python3 tools/integrity.py          # diff embedded libs vs upstream
```

Every script is small and self-documenting; `tools/chain.py` is the shared
JSON-RPC/Etherscan helper.

---

*Snapshot taken at Ethereum block ~25,768,490 (2026-08-16). All balances,
roles, proxy targets, and DVN configs are live reads at that height; re-run
`tools/snapshot.py` for a current view.*
