# 07 — Security Audit

Scope: the assembled repository — the Kelp rsETH **LayerZero V2 OFT bridge**
(`RSETH_OFTAdapter` on Ethereum + `RSETH_OFT` on Arbitrum/Mantle/Base/Ink), the
LayerZero stack it is wired to (Endpoint, Send/ReceiveUln302, Executor, DVNs, all
canonical), and the rsETH token + its minting path (RSETH, LRTConfig,
LRTDepositPool, LRTOracle). Audited **as deployed** — live parameters, not the
abstract code.

Method: every externally-reachable entry point enumerated mechanically
([`08_ENTRYPOINT_ENUMERATION.md`](08_ENTRYPOINT_ENUMERATION.md)); then the
state-dependency graph and every attacker-influenceable composition worked
([`09_STATE_DEPENDENCY_MAP.md`](09_STATE_DEPENDENCY_MAP.md)). This document is the
system model, the boundary statement, and the verdict.

---

## 1. How the system moves value and grants power

**What backs each unit of value.** Every remote `rsETH` (on Arbitrum, Mantle,
Base, Ink) is backed 1:1 by real rsETH locked in the Ethereum adapter. rsETH
itself is a Kelp liquid-restaking token: 1 rsETH is backed by the protocol's
restaked ETH holdings, valued at NAV (`rsETHPrice = totalETHInProtocol /
rsETHSupply`).

**Where value enters and leaves.**
- *Into the bridge lockbox:* `OFT.send` on Ethereum pulls (`safeTransferFrom`)
  rsETH from the caller and locks it, emitting a LayerZero message to mint the
  equivalent on the destination.
- *Out of the lockbox:* an inbound LayerZero message from a configured peer,
  delivered by the endpoint after DVN verification, calls `_credit` →
  `safeTransfer` rsETH out.
- *Remote mint/burn:* `OFT.send` on a remote burns; inbound message mints.
- *Into rsETH itself:* `LRTDepositPool.depositETH/depositAsset` takes ETH/LSTs and
  mints rsETH at NAV; `LRTOracle` mints a protocol fee to the treasury on TVL
  growth. Only `MINTER_ROLE` (the deposit pool + the oracle) can mint rsETH.

**Who is allowed to do what, and how it is proven.**
- *Anyone* may `send` (bridge) — but only after locking/burning their own tokens.
- *Only the LayerZero endpoint* may call `OFT.lzReceive` (the mint/unlock), and
  only for a message whose `(srcEid, sender)` equals a configured **peer**.
- *The endpoint* delivers a message only after the **ReceiveUln302** library
  confirms every **required DVN** attested the exact packet at ≥ the configured
  confirmations.
- *Only the owner/delegate* (a 3-of-6 Gnosis Safe) may set peers, DVN config,
  libraries, or the delegate.
- *Only `MINTER_ROLE`* may mint rsETH; *only role-holders* may pause, block
  transfers, move funds to node delegators, or swap pool assets.

**Invariants that must hold for honest users not to be robbed.**
1. **I1 — no unlock without a real remote burn.** rsETH leaves the adapter only
   in response to a genuinely-verified message representing an equal burn.
2. **I2 — no remote mint without a real lock/burn upstream.** Remote rsETH is
   minted only via a genuinely-verified message.
3. **I3 — lossless bridging.** Amount locked = amount credited (in shared
   decimals), with no rounding path that returns more than was put in.
4. **I4 — no unprivileged privilege escalation.** Peer/DVN/delegate/minter
   authority cannot be self-granted.
5. **I5 — fair mint.** rsETH mints only for equal NAV value in.
6. **I6 — solvency.** Locked rsETH ≥ Σ remote rsETH supply.

The adversary assumed: unprivileged, well-capitalised, flash loans, many
addresses, atomic multi-step and cross-transaction sequences, hostile-but-
standards-compliant behaviour, extreme inputs, unlimited patience.

---

## 2. Verdict

**No on-chain vulnerability was found that lets an unprivileged attacker take
value or seize control.** Every externally-reachable state-changing entry point
either (a) moves only the caller's own tokens losslessly, (b) is gated by a guard
that was confirmed to revert for an arbitrary caller (empirically, against live
state — [`evidence/simulations.jsonl`](../evidence/simulations.jsonl)), or (c) is
gated by DVN verification whose on-chain arithmetic is sound and fail-closed. The
value-conversion math is lossless with **downward** rounding, so no
split/repetition or boundary sequence returns more than it costs. All five OFT
deployments are configured identically (**4-of-4 required DVNs, 64 confirmations,
hub-and-spoke peers**), so there is no weak channel to compose through.

**This is a clean result for the on-chain half only, and it must not be read as
"the system is safe."** The system's safety depends decisively on an off-chain
component this audit cannot verify from the chain — see §3. That component is
what was actually broken in the April 2026 loss of $292M; the on-chain code
behaved exactly as written then, and behaves exactly as written now.

Two observations that are **not** findings under the stated rules, recorded so
the verdict isn't mistaken for a stronger claim than it is:
- The 3-of-6 owner/delegate Safe can, with no timelock, revert the DVN config to
  1-of-1 or add a malicious peer — reintroducing the hack's preconditions. This
  is a privileged party's legitimate power (excluded), but it is the dominant
  residual on-chain risk and is un-timelocked, unlike rsETH's 10-day upgrade
  path.
- A depositor can mint rsETH against the *stored* NAV price between oracle
  updates, capturing at most the un-priced reward accrued since the last update.
  The edge scales with the attacker's own capital and is bounded by reward drip —
  it fails the "disproportionate, stake-independent" economic bar and is not a
  finding.

---

## 3. The on-chain / off-chain boundary (the part that actually matters)

This is a bridge; a large part of its real logic is off-chain, and the audit must
be explicit about where the chain stops telling the truth.

**What the on-chain code guarantees (verified here):** the adapter will release
rsETH *only* when the endpoint delivers a message that `ReceiveUln302` has
certified as attested by **all four required DVNs** (`0x589dedbd` LayerZero Labs,
`0x380275` Horizen, `0xa4fe5a` Canary, `0xa59ba4` Nethermind) at ≥ 64
confirmations, from the configured peer. The threshold arithmetic
(`_checkVerifiable`) is correct and fail-closed: any missing required DVN, or an
empty config, yields "not verifiable." Replay is prevented by the endpoint's
per-nonce payload-hash clearing. Signature checking in each DVN
(`verifySignatures`) requires a strictly-increasing set of registered signer
addresses (no duplicates, no unregistered signers) over a `vid`+expiration-bound
hash with `usedHashes` replay protection. **Every field the adapter trusts
(`srcEid`, `sender`, `amountSD`, `to`) is bound into the packet header/payload
that the DVNs attest — nothing security-relevant is merely supplied alongside an
authenticated blob.**

**What the chain cannot tell you (the boundary):** whether a DVN's attestation
corresponds to a burn that *actually happened on the source chain*. Each DVN
decides that off-chain by observing the source chain through an **RPC endpoint**
with no on-chain representation. If that RPC is made unavailable or is poisoned, a
DVN can be induced to attest to a non-event — and with the pre-hack 1-of-1
configuration, one such attestation was sufficient. **This is exactly the April
2026 vector** (reconstructed in
[`02_LAYERZERO_CONFIG_AND_EXPLOIT.md`](02_LAYERZERO_CONFIG_AND_EXPLOIT.md): a
forged Bitlayer/EID-30320 message unlocked 116,500 rsETH).

**What would go wrong if the off-chain half behaved differently than the contract
assumes:**
- If **≥ the required number of DVN operators** (today all 4) sign a burn that did
  not occur — via key compromise, collusion, or RPC poisoning of each — the
  adapter unlocks rsETH with no on-chain defence. On-chain code cannot detect a
  fraudulent-but-well-formed attestation.
- The evidence gathered bounds this: two of the four required DVNs are internally
  1-signer (`quorum=1`: Canary, Nethermind), and Nethermind's single signer key
  `0xbbd4502c` is the **same on Ethereum and Arbitrum** — so the "4 independent
  verifiers" assumption is weaker than it looks (see
  [`04_OFFCHAIN_TRUST.md`](04_OFFCHAIN_TRUST.md)). The chain establishes the
  *quorums and keys*; it cannot establish the *RPC/infra independence* that the
  4-of-4 posture ultimately rests on.

A clean on-chain result therefore establishes that the *destination* contract
faithfully enforces "enough DVNs said so." It does **not** establish that "enough
DVNs said so" means "a burn happened." That reduction to off-chain honesty is the
system's core trust assumption and its historical point of failure.

---

## 4. Findings

**Economic findings (disproportionate, stake-independent value extraction):**
none.

**Unauthorized-access findings (an open door, any size):** none. Every
fund-moving or authority-granting entry point was confirmed guarded, and the
guards were confirmed to revert for an arbitrary unprivileged caller against live
state. No privilege is self-grantable; no signer key or secret sits in deployed
code (DVN signer *addresses* are on-chain, keys are off-chain; authority is a
multisig).

**What this verdict rests on, and what would change it:**
- If any assumption about the **canonical LayerZero contracts** (Endpoint, ULN
  libs, Executor, DVN) being the audited upstream deployments were wrong, the
  verification guarantee could differ. Mitigated: their addresses are confirmed
  against LayerZero's own metadata and the DVN verification logic was read
  directly ([`05_INTEGRITY.md`](05_INTEGRITY.md)).
- If the **live DVN config** were weaker than measured for any channel, a forged
  message could pass. Checked: all five deployments read 4-of-4 at 64 conf, and
  removed peers additionally fail the peer check. This is live state and can be
  changed by the multisig at any time — re-check before relying on it.
- The **full Kelp LRT deposit/withdrawal system** (NodeDelegator, EigenLayer
  strategies, WithdrawalManager, price fetchers) is **not fully in this repo**;
  the deposit-path and oracle logic present were audited and found fair/
  non-manipulable, but a complete rsETH-token audit would need those contracts.
  This is stated as a boundary, not a clean bill, for the parts not present.

---

## 5. Coverage statement

The two artifacts that make this verdict checkable rather than assertable:
- [`08_ENTRYPOINT_ENUMERATION.md`](08_ENTRYPOINT_ENUMERATION.md) — every
  externally-reachable entry point across all in-scope contracts, its guard, and
  a one-line reason it is not exploitable.
- [`09_STATE_DEPENDENCY_MAP.md`](09_STATE_DEPENDENCY_MAP.md) — what each function
  writes, who reads it, and the specific pairs, sequences, repetition, and
  boundary cases examined, with why each yields no exploit.

Neither the surface nor the compositions were sampled; both were exhausted for
the in-scope contracts, with the canonical LayerZero framework treated as audited
upstream (its trust-critical entry points still examined) and the non-present
Kelp LRT contracts flagged as a boundary.
