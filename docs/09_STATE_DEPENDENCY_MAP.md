# 09 — State-Dependency & Composition Map (Artifact 2)

Most real exploits are two correct-looking functions composed. This maps what
each state-changing function **writes** and which functions **read** that state
and trust it, then works the pairs, multi-step sequences, repetition, and
boundary crossings an unprivileged actor can stage. Prioritised by which reads an
attacker can actually influence.

---

## 1. State variables, their writers, and their trusting readers

| State | Written by | Read & trusted by | Attacker can move the writer? |
|-------|-----------|-------------------|-------------------------------|
| `peers[eid]` (OFT) | `setPeer` (onlyOwner) | `lzReceive` (accept msg), `send` (route), `allowInitializePath` | **No** — owner only |
| endpoint `delegates`, receive/send libs, ULN config | `setDelegate`/`setConfig` (onlyDelegate) | `commitVerification`,`lzReceive` verification | **No** — delegate (Safe) only |
| `hashLookup[hdr][payload][dvn]` (attestations) | DVN `verify` (DVN only) | `_checkVerifiable` → `commitVerification` | **No** — only configured DVNs write; non-DVN writes ignored |
| endpoint inbound `payloadHash`/nonce | `verify`(commit), cleared by `lzReceive` | `lzReceive` (deliver once) | **No** — set only after DVN threshold; cleared on delivery (no replay) |
| adapter rsETH balance (lockbox) | `_debit`(lock)/`_credit`(unlock) via send/lzReceive | solvency, `_credit` transfer | Only via own `send` (lock own) or a **verified** inbound (unlock) |
| remote OFT supply | `_credit`(mint)/`_debit`(burn) | solvency | Only via verified inbound / own burn |
| `rsETHPrice`,`highestRsethPrice` | `updateRSETHPrice` (open) | `getRsETHAmountToMint` (deposit) | Writer is open **but** computes real NAV — value not attacker-chosen |
| `getTotalAssetDeposits` (holdings) | deposits, transfers to NDCs, staking (mostly privileged) | `updateRSETHPrice` (NAV) | Only via own deposit (adds equal value) or donation (no return) |
| rsETH `currentPeriodMintedAmount` | `mint` (MINTER_ROLE) | daily-limit guard | **No** — minter only |
| `transfersBlockedUntil`,`isPermanentlyExempt` | `blockUserTransfers`/exempt (manager) | `_transfer`,`mint`,`burnFrom` | **No** — manager only |

The only writers an unprivileged actor can drive are: `send`/`lzReceive`
(their own tokens / verified messages), `depositETH/Asset` (adds equal value),
`receive*` (donation), and `updateRSETHPrice` (recomputes truth). Every
security-critical read (peer set, DVN config, attestations, nonce) is written
only by privileged or verification-gated paths. This is the structural reason no
composition below yields an exploit.

---

## 2. Compositions examined

### C1 — lock → mint → burn → unlock round trip (the core bridge loop)
`send`(ETH, lock X) → verified msg → `_credit` mint X on remote → `send`(remote,
burn X) → verified msg → `_credit` unlock X on ETH. **Net zero**; every hop is
1:1 and DVN-verified. Reader (`_credit`) trusts only the amount in a
DVN-attested payload. No step lets the attacker write the attestation. → no gain.

### C2 — forge unlock without burn (attack on I1)
To make ETH `_credit` fire, the endpoint must deliver, which needs
`commitVerification` to pass `_checkVerifiable`, which needs **every required
DVN** to have written `hashLookup` for the exact packet. An unprivileged actor
cannot write a DVN attestation (only configured DVNs can, via
MESSAGE_LIB_ROLE-gated `verify`). Writing an attestation from a non-DVN address is
ignored by `_checkVerifiable`. → on-chain impossible; reduces to off-chain DVN
compromise (§3 of [`07`](07_SECURITY_AUDIT.md)). This is the historical vector,
now requiring all 4 DVNs.

### C3 — forge remote mint on a weak channel, then cash out / bridge (attack on I2)
If any remote OFT's *receive* config were weak (e.g. 1-of-1), an attacker could
forge a mint of remote rsETH and sell it on that chain, or bridge it to ETH.
**Checked every deployment's inbound config:** ETH, Arbitrum, Mantle, Base, Ink
all read **4 required DVNs / 64 conf**, and remote OFTs peer **only to Ethereum**
(hub-and-spoke) — no lateral or weak channel to exploit. Bridging phantom rsETH to
ETH would still need the ETH adapter's 4-DVN check. → closed as configured.

### C4 — repetition / splitting (attack on I3)
`send` amount is `_removeDust(x) = (x / 1e12) * 1e12` — rounds **down**. Splitting
X into N sends loses up to `1e12−1` wei of dust **per send**, so N small sends
credit **≤** one large send. `_toSD`/`_toLD` are exact inverses for dust-free
amounts (no asymmetric rounding to farm). Numeric check: send 1.5·1e12+1 wei as
one call → credits 1e12·⌊1.5⌋… i.e. dust dropped once; as two calls → dust
dropped twice. Splitting is strictly worse. → no repetition profit.

### C5 — deposit at stale NAV, then update (attack on I5)
`getRsETHAmountToMint` reads the **stored** `rsETHPrice`. Between updates, true NAV
≥ stored price (rewards accrue upward). Minting at the stored (slightly lower)
price yields marginally more rsETH than instantaneous-NAV-fair. Bound: the excess
= the un-priced reward fraction since the last `updateRSETHPrice`, which is tiny,
socialised, and **scales with the attacker's deposit size**. Calling
`updateRSETHPrice` first only raises the price (fewer rsETH), so the attacker
won't. → fails the disproportionate/stake-independent bar; not a finding.
(Reverse, stale-high after slashing: mints *fewer* rsETH — hurts the depositor,
and downside moves auto-pause the oracle.)

### C6 — donation to inflate TVL / first-depositor share attack (attack on I5)
Donating assets via `receive*` or transfer raises `getTotalAssetDeposits` →
`updateRSETHPrice` raises `rsETHPrice` → subsequent minters get **fewer** rsETH,
and the donor receives nothing back. The classic first-depositor round-to-zero
attack needs a near-empty supply; rsETH supply is ~426,970 at price ≈1, so a new
deposit mints `amount/≈1` with no rounding to zero. → not reachable in the
deployed state.

### C7 — reentrancy across credit/mint
`_credit`→`safeTransfer` of rsETH (a plain ERC20, **no transfer hook**) — no
reentrancy handle. `depositETH/Asset` and swaps are `nonReentrant`.
`LRTOracle.updateRSETHPrice` may `mint` a fee mid-update, but mint targets the
treasury and the price is written after; no attacker-controlled callback. → no
reentrancy path.

### C8 — boundary crossings (epoch / daily limits)
Two daily windows exist: rsETH `checkDailyMintLimit` and LRTOracle
`maxFeeMintAmountPerDay`. Both are **protocol-internal** (mint gated by
MINTER_ROLE; fee minted to treasury). Crossing a boundary resets a counter the
attacker doesn't control and cannot divert to themselves. The LZ nonce "boundary"
(unordered delivery) still binds each packet to a unique replay-protected hash. →
no boundary sequence yields value.

### C9 — compose message abuse
`send` with a `composeMsg` causes `endpoint.sendCompose` → later `lzCompose`
executes in the **recipient's** contract with an authenticated `(guid,srcEid,
amount)` header. It cannot forge the OFT's peer/owner authority or mint/unlock
beyond the already-credited amount. → no escalation.

### C10 — peer/delegate hijack (attack on I4)
`setPeer`/`setDelegate`/`setConfig` are owner/delegate-gated (3/6 Safe);
confirmed to revert for an arbitrary caller (`OwnableUnauthorizedAccount` /
`LZ_Unauthorized`). No `mint`/authority role is self-grantable. → closed.

---

## 3. Repetition & boundary results in one line

Splitting **loses** value (downward dust rounding); daily/epoch boundaries reset
only protocol-internal counters the attacker cannot capture; the LZ nonce
boundary preserves replay protection. No "N small calls beat one big call" case
exists in this system.

## 4. What the map establishes and what it doesn't

**Establishes:** every attacker-influenceable *writer* feeds a *reader* that
either trusts only the attacker's own equal-value input (deposits, sends) or a
DVN-verified payload the attacker cannot author on-chain. No pair or sequence lets
a cheaply-written value reach a reader that pays out more than was put in.

**Does not establish:** that a DVN attestation reflects a real source-chain event
— that is the off-chain trust assumption in §3 of [`07`](07_SECURITY_AUDIT.md),
and no on-chain composition analysis can close it. Nor does it cover the Kelp LRT
contracts **not present in the repo** (NodeDelegator, WithdrawalManager, EigenLayer
strategies, individual price fetchers); the deposit/oracle logic that *is* present
was analysed and found fair and non-manipulable, but `getTotalAssetDeposits` and
`getAssetPrice` bottom out in those un-fetched contracts, so their correctness is
assumed, not verified here.
