# 04 — Off-chain Trust Components

A bridge's real logic lives partly off-chain, and those parts have no bytecode to
read and no address to simulate. They cannot be resolved the way a contract is;
what can be done — and is done here — is to **name each one, state exactly what
decision it controls and what goes wrong if it decides wrongly or is
compromised, and gather whatever on-chain evidence bounds its real behaviour.**
For this system the off-chain layer is not a footnote — **it is what actually
failed in April 2026.**

---

## OC1. The DVN operators (the verification trust root)

A DVN's on-chain contract only *checks signatures*; the decision "did a burn
really happen on the source chain" is made **off-chain** by that operator's
workers observing the source chain and signing. The Ethereum receive path
currently requires all four:

| DVN contract | Operator | On-chain quorum | Signers (live, from chain) | Deployer/admin root |
|--------------|----------|-----------------|----------------------------|---------------------|
| `0x589dedbd…` | **LayerZero Labs** | 2-of-3 | `0x03429038…`, `0x238fc6e3…`, `0x9b16cf45…` | creator `0x9f403140…` |
| `0x380275…` | **Horizen** | 2-of-2 | set in constructor (not event-recoverable) | creator `0xb52fa54f…` |
| `0xa4fe5a…` | **Canary** (LZ Read DVN) | 1-of-1 | set in constructor | creator `0xb52fa54f…` |
| `0xa59ba4…` | **Nethermind** | 1-of-1 | `0xbbd4502c1509b15697772555d03b7eb37f2895c9` | creator `0xb52fa54f…` |

Evidence: `evidence/dvn_*.json` (quorum/signerSize/roles read live;
`tools/dvn_resolve.py`). Operator names from LayerZero's DVN metadata API.

### What each controls / failure mode
Each required DVN is a **veto point that is also an attestation point**: with a
4-of-4 required set, a forged unlock needs **all four** operators to sign the same
false burn. Conversely, in a 1-of-1 configuration (the hack), a **single**
operator signing a false burn is sufficient — and an operator will sign whatever
its data source tells it, so **compromising the operator's source of truth (its
source-chain RPC) is equivalent to compromising the operator.** That is precisely
the April 2026 vector: DDoS the RPC feeding the single DVN, feed it a fabricated
burn, collect its signature, deliver to Ethereum.

### Independence caveats (material to the "4-of-4" strength)
- **Two of four required DVNs are internally 1-of-1** (Canary, Nethermind) — a
  single signer key each. Their independence is only as good as one key apiece.
- **Nethermind's 1-of-1 signer key `0xbbd4502c…` is the same on Ethereum and
  Arbitrum** (`evidence/dvn_arb_0xa7b518.json`) — one key secures that operator's
  verification on both ends of the main lane.
- **Three of the four Ethereum DVNs share deployer/admin `0xb52fa54f…`**, and all
  four share nearly the same ~17-address `ADMIN_ROLE` set (LayerZero operational
  keys). Admins cannot rotate signers *alone* — `DVN.execute()` requires an
  ADMIN_ROLE caller **and** a valid signer-quorum signature (verified in
  `src/ethereum/LayerZero/DVNs/DVN_380275/contracts/uln/dvn/DVN.sol`) — but the
  shared admin surface means the "four independent verifiers" are, in
  provisioning terms, less independent than four distinct organisations would be.
- Of the four operators, **two (LayerZero Labs, Canary) are LayerZero-affiliated**;
  Horizen and Nethermind are third parties. Effective organisational diversity is
  ~3, not 4.

**Bottom line for the auditor:** the current 4-of-4 is a real improvement, but its
strength is bounded by (a) two single-key sub-DVNs, (b) a shared key across
chains, and (c) a shared admin surface. The security of the $80M rests on these
off-chain operators and, ultimately, on the RPC feeds they trust.

---

## OC2. The source-chain RPC / data feed (the thing that was DDoS'd)

Each DVN worker decides "a burn happened on chain X" by **querying an RPC endpoint
for chain X**. That endpoint is off-chain infrastructure with no on-chain
representation. If it is made unavailable or is poisoned, a DVN can be induced to
attest to a non-event. **This is the component that was directly attacked** (RPC
DDoS + forged observation). It cannot be resolved on-chain; the on-chain evidence
that bounds it is the drain itself (`docs/02`, `evidence/hack_unlocks.json`) — a
delivered packet whose claimed source-chain burn did not occur.

---

## OC3. The LayerZero Executor & off-chain relayer

Executor `0x17327273…` (canonical LZ, source saved) is driven off-chain: an
off-chain relayer calls `commitVerification` and the executor delivers once DVN
attestations are on-chain. The executor **cannot bypass** the DVN threshold (the
receive library enforces it), so its compromise degrades liveness (censor /
delay), not directly safety. Named for completeness; the safety-critical decision
remains the DVN attestation.

---

## OC4. LayerZero protocol governance (off-chain-coordinated)

LayerZero can change **default** message libraries and default configs, and the
DVN contracts' admin multisig can (with signer quorum) rotate signers or adjust a
DVN's own quorum. This is LayerZero-protocol trust shared by all OApps. It is
off the Kelp-specific critical path *today* (the adapter uses **custom**, not
default, configs on every live channel — `receive_library_is_default = false`),
but a change to LZ defaults would matter for any future channel that fell back to
them.

---

## OC5. Off-chain items to carry into the audit (see also `06_UNRESOLVED.md`)
- The **actual RPC endpoints** each DVN operator uses per source chain, and their
  DDoS resistance / redundancy — unknowable on-chain; the operators' post-mortem
  and infra are the only sources.
- Whether the DVN operators have added **cross-checking** (e.g. multiple
  independent RPCs, finality gadgets) since the hack — not observable on-chain.
- The **Chainlink CCIP migration** Kelp has announced: a *different* off-chain
  trust model (CCIP's DON + risk-management network) that will eventually replace
  this one. Not yet reflected in the live config (still LayerZero as of this
  snapshot); named so the audit tracks the intended end-state.
