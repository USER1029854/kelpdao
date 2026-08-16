# 06 — Unresolved / Open Items

The explicit boundary of this repository: every address that could not be fully
followed, every value that could not be pinned down, every off-chain component in
the trust path, and every deliberate scope cut — each with what it might hide and
whatever evidence bounds it. Items are ranked by how much they bear on the locked
$80M.

Legend: **[read]** = value read from chain · **[inferred]** = deduced from
indirect evidence · **[off-chain]** = no on-chain representation · **[scope]** =
deliberately not expanded, with reason.

---

## HIGH — bears directly on the ability to unlock the lockbox

### 1. Off-chain DVN operator infrastructure (the trust root that failed) — **[off-chain]**
The DVN operators (LayerZero Labs, Horizen, Canary, Nethermind) decide "a burn
happened" by observing source chains via **RPC endpoints that have no on-chain
representation.** What is unknowable from chain: which RPC endpoints each operator
uses, their DDoS resistance, redundancy, and whether cross-checking was added
after April 2026. **This is exactly what was compromised in the hack.** On-chain
bounds gathered: the drain packet (`evidence/hack_unlocks.json`) proves a
delivered message whose claimed burn did not occur; current on-chain quorums are
in `evidence/dvn_*.json`. The operators' own post-mortem is the only source for
the rest.

### 2. Exact hack-time DVN config of the Bitlayer (EID 30320) channel — **[inferred]**
The specific `UlnConfig` (which single required DVN, what confirmation count) that
the drained message passed through **could not be read.** It was **overwritten by
remediation** (the channel now reads a 4-DVN config), and historical `eth_call` at
block 24,908,285 **times out (HTTP 408) on every public/archive RPC** reachable
here (publicnode, drpc). What is established: `srcEid = 30320`, 116,500 rsETH
unlocked (`docs/02`); Bitlayer was a live peer at hack time
(`evidence/peer_history.json`); the endpoint **default** for 30320 is a DeadDVN,
so a custom config must have existed; the reported mechanism is 1-of-1. The
config *value itself* remains inferred. **To close:** an archive node
(`eth_call` at block 24,908,285, or the `SetConfig`/`UlnConfigSet` tx that first
configured EID 30320) would recover it exactly.

### 3. The 3-of-6 owner/delegate Safe signer keys — **[read] address, [off-chain] custody**
`0xCbcdd778…` (and its mesh-wide siblings) is fully resolved on-chain: 3-of-6,
six owner EOAs listed (`docs/03`). What is **not** knowable on-chain: who holds
those keys, their custody model (hardware/HSM/individuals), and whether any are
shared with the DVN operators or Kelp team. Because this Safe can re-introduce a
1-of-1 config or a malicious peer **with no timelock**, its off-chain key custody
is the dominant residual risk and cannot be audited from chain.

### 4. Two required DVNs' constructor signer sets — **[inferred]**
For **Horizen** (`0x380275…`, 2-of-2) and **Canary** (`0xa4fe5a…`, 1-of-1) the
signer addresses were set in the constructor **without events** and Etherscan
returned **empty `ConstructorArguments`** (factory-deployed via `0xb52fa54f…`), so
the exact signer keys are not recovered. Quorums **are** read live (2 and 1). The
Nethermind and LayerZero-Labs signer sets *were* recovered
(`evidence/dvn_*.json`). **To close:** decode the factory deployment calldata, or
read the `signers` mapping via an archive node with the storage slot.

---

## MEDIUM — authority over the asset, one step off the unlock path

### 5. Kelp deposit/staking machinery behind `MINTER_ROLE` — **[scope]**
The two minters (LRTDepositPool, LRTOracle) are saved, but their downstream —
NodeDelegators, EigenLayer strategy managers/pods, LRTWithdrawalManager,
LRTUnstakingVault, LRTConverter, the price oracle sources — was **not expanded.**
Reason: this is rsETH's ETH-backing machinery; it governs the token's *value/peg*,
not the lockbox's *unlock authority*. Minting rsETH dilutes holders but does not
release locked rsETH (`docs/01` U2). Named here as the boundary; a full rsETH-token
audit would follow it, referencing the role hashes in
`evidence/roles_lrtconfig.json` (several `LRT_*` role addresses are resolved there
but their target contracts not fetched).

### 6. rsETH implementation daily mint-limit value — **[inferred]**
rsETH's `mint()` has a `checkDailyMintLimit` modifier; the **mechanism** is
confirmed in source and mint reverts for non-minters (simulated), but the **live
numeric cap** is stored in a state variable not exposed by a simple getter
(`mintLimit()` reverts). **To close:** read the backing storage slot or the
`RSETH` config setter events.

### 7. Ink / Mantle send-side DVN config — **[read] partially**
The Ethereum **receive** config for all four channels is fully read (4-of-4) —
this is the config that protects the lockbox, so the critical side is covered.
The **send-side** DVN config *on Ink and Mantle* (which DVNs those chains pay to
attest burns) was not separately enumerated the way Arbitrum's was; LayerZero
security is enforced by the receiver, so this is completeness, not a gap in the
lockbox's protection. Arbitrum's both-side config **is** fully read
(`evidence/lz_config_arbitrum_oft.json`).

---

## LOW — completeness notes, no material bearing on the lockbox

### 8. LayerZero version-matched source diff — **[inferred]**
A few embedded LZ files show textual diffs against `main` that were attributed to
LZ version drift with guards confirmed intact (`docs/05`), but the exact pinned
LZ release tag was not located on raw GitHub, so those specific files are not a
byte-for-byte upstream match. OZ files and several LZ files **are** exact matches.
**To close:** identify the `lz-evm-oapp-v2` version from the deploy and diff
against that tag.

### 9. Chainlink CCIP migration (announced end-state) — **[off-chain]**
Kelp has announced migration to Chainlink CCIP. The live config is still
LayerZero (this snapshot); the CCIP contracts/DON are **not yet on the critical
path** and are not in this repo. Named so the audit tracks the intended future
trust model, which is different (CCIP DON + risk-management network) and would
need its own resolution when it goes live.

### 10. Full LayerZero EndpointV2 internal graph — **[scope]**
The endpoint's own auxiliary references (blocked library, treasury, LZ token,
registration of message libs) were not each fetched. Reason: the endpoint is
canonical LayerZero code at a canonical address (`docs/05`), shared by all OApps;
its internals are LayerZero-protocol scope, not Kelp-specific, and are not on the
adapter's value path beyond the libraries already resolved.

---

## What is NOT unresolved (explicitly closed)
For the auditor's confidence, these were fully pinned down and are **not** open:
the target's own source and value paths; the live receive-DVN config on all four
channels; the owner/delegate identity and its mesh-wide reuse; the rsETH mint
roles, registry admin, and 10-day upgrade timelock; the solvency reconciliation;
the unprivileged-caller revert behaviour; the canonical-ness of the LZ infra; the
absence of a doctored OZ/LZ/DVN baseline; and the drain transaction, its
recipient, srcEid, amount, the peer-history, and the remediation transaction.
