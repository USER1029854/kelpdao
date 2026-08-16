# 10 — Deep Dive: On-chain Bridge Verification Internals (Audit Pass 2)

Pass 1 ([`07`](07_SECURITY_AUDIT.md)–[`09`](09_STATE_DEPENDENCY_MAP.md)) treated the
canonical LayerZero framework as audited upstream and focused on the Kelp-specific
surface + configuration. This pass discharges that scoping on the exact questions
the audit brief demands for a bridge — **signature/proof verification, quorum
arithmetic, replay protection, and whether every trusted field is bound to
something authenticated** — by reading the endpoint/library internals directly and
proving each property at the code level. It reaffirms the pass-1 verdict with
concrete evidence rather than an appeal to "it's canonical."

**Result: the on-chain half is complete and correct. Every field the adapter acts
on is inside a hash the DVNs attested; nothing security-relevant is merely
supplied alongside an authenticated blob; replay is impossible; the quorum
arithmetic is exact and fail-closed; and the live configuration is enforced as
measured.** The one thing on-chain code cannot establish — that a DVN attestation
corresponds to a real source-chain burn — remains the off-chain boundary of
[`07 §3`](07_SECURITY_AUDIT.md).

---

## 1. Field binding — is the message authenticated, or just supplied?

The delivery call an attacker can make is `EndpointV2.lzReceive(origin, receiver,
guid, message, extraData)` (permissionless caller — normally the executor). It does:

```solidity
_clearPayload(_receiver, _origin.srcEid, _origin.sender, _origin.nonce,
              abi.encodePacked(_guid, _message));
ILayerZeroReceiver(_receiver).lzReceive{value}(_origin, _guid, _message, msg.sender, _extraData);
```

and `_clearPayload` (MessagingChannel) enforces:

```solidity
actualHash   = keccak256(_payload);                                   // keccak(guid ‖ message)
expectedHash = inboundPayloadHash[receiver][srcEid][sender][nonce];   // set only by verify()
if (expectedHash != actualHash) revert LZ_PayloadHashNotFound(...);
delete inboundPayloadHash[receiver][srcEid][sender][nonce];           // (replay — see §2)
```

**Binding proof.** The OFT message carries the recipient (`sendTo`) and amount
(`amountSD`) via `OFTMsgCodec`. Those bytes are inside `_message`, which is inside
`keccak256(guid ‖ message)`, which must equal `inboundPayloadHash[...][nonce]`.
That slot is written only by `EndpointV2.verify`, which is callable only by the
configured receive library (`isValidReceiveLibrary`) and only after
`commitVerification` proved every required DVN attested that exact
`(headerHash, payloadHash)`. Therefore:

- An attacker who calls `lzReceive` with a **larger amount** or a **different
  recipient** changes `_message` → changes `keccak(guid‖message)` → mismatch →
  revert. **The amount and recipient cannot be forged at delivery.**
- The **header** fields (`srcEid`, `sender`, `nonce`, `receiver`, `dstEid`) are
  bound too: `commitVerification` recomputes `keccak256(_packetHeader)` and checks
  the DVNs attested that headerHash; `verify` then indexes the payload slot by
  `_origin` decoded from that same authenticated header. The adapter's peer check
  (`peers[srcEid] == sender`) reads `srcEid`/`sender` from this bound origin.

Nothing the adapter trusts — amount, recipient, source EID, source sender — is
"merely supplied alongside." All of it is inside the two hashes the DVNs signed.

## 2. Replay protection

Three independent mechanisms, all read directly:

1. **Payload slot cleared on delivery.** `_clearPayload` does
   `delete inboundPayloadHash[...][nonce]`. A second `lzReceive` for the same
   `(srcEid, sender, nonce)` finds `EMPTY_PAYLOAD_HASH (0)`; `0 != keccak(...)` →
   revert. No double-delivery / double-unlock.
2. **Monotonic nonces.** `lazyInboundNonce` only advances; `_clearPayload` requires
   every intermediate nonce to have a stored payload before lazily advancing, so
   nonces can't be reused or skipped to replay.
3. **Compose path.** `MessagingComposer.sendCompose` refuses to overwrite an
   existing entry (`!= NO_MESSAGE_HASH → revert LZ_ComposeExists`); `lzCompose`
   checks `keccak(message)==expectedHash` then sets the slot to
   `RECEIVED_MESSAGE_HASH` (not delete) — so a compose can be executed **exactly
   once** and never re-sent. The adapter only ever composes the already-credited
   amount to the recipient; no double-credit.

## 3. Quorum arithmetic (exact and fail-closed)

`ReceiveUlnBase._checkVerifiable` (read in pass 1, re-confirmed): iterates **every**
`requiredDVN`; if any is missing a `verify` record with `confirmations >= config.confirmations`, returns `false`. Only after all required pass (and any optional
threshold) does it return `true`. Key properties:

- `verify(header, payload, confirmations)` records under **`msg.sender`**; a
  non-DVN caller's record is never read by `_checkVerifiable` (it only looks up
  the configured DVN addresses). An attacker recording their own attestation is
  inert.
- Empty/degenerate config → `false` (catch-all), and `_assertAtLeastOneDVN`
  forbids a resolved config with zero DVNs. **Doubly fail-closed.**
- `commitVerification` deletes the DVN records after committing
  (`_verifyAndReclaimStorage`), so a set of attestations can't be reused for a
  second commit.

## 4. Configuration is enforced as measured (no silent weakening)

`UlnBase.getUlnConfig` merge semantics: when `customConfig.requiredDVNCount !=
DEFAULT(0)` and `!= NIL`, the resolved config uses the **custom** DVN list
**entirely** — `rtnConfig.requiredDVNs = customConfig.requiredDVNs` — with **no**
union of custom+default required DVNs. The adapter's live custom config
(`requiredDVNCount = 4`, `confirmations = 64`, `receive_library_is_default =
false`) is therefore the exact rule enforced; it is not diluted by any default.
`confirmations = 64` (not `DEFAULT`, not `NIL`) is used verbatim.

**Receive-library pinning.** `getReceiveLibraryTimeout(adapter, eid)` reverts
(unset) on all four channels — there is **no grace-window second receive library**
that could verify with a different config. Only the pinned `ReceiveUln302` can
call `endpoint.verify`. The adapter is immune to changes in LayerZero's *default*
receive library.

## 5. Configuration coherence (as-deployed)

| Check | Result |
|-------|--------|
| Ink's non-standard endpoint `0xca29f3A6…` | **Genuine** LZ EndpointV2: `eid()=30339` (matches), standard interface, owned by LayerZero's Ink multisig; OFT delegate = Ink 3/6 Safe. Not a spoofed endpoint. |
| Local/shared decimals across all chains | 18 / 6 / rate 1e12 everywhere — symmetric, no cross-chain dust asymmetry |
| `uint64` `amountSD` truncation in `_toSD` | Reachable only above ~1.8e13 rsETH; rsETH total supply ≈ 4.27e5 — **unreachable by ~8 orders of magnitude**. Config (supply scale) closes a path the code alone leaves open. |
| All 5 deployments' receive config | 4-of-4 / 64-conf, hub-and-spoke, custom-pinned libs — no weak channel |

## 6. What this pass changes and doesn't

**Changes:** it removes the pass-1 caveat "canonical LZ treated as audited
upstream" for the *trust-critical delivery path* — that path is now verified at the
code level here, not assumed. The verdict (no unprivileged on-chain vuln) is
strengthened, not altered.

**Doesn't change:** the boundary. On-chain, "the message the adapter executes is
exactly the one the DVNs attested" is now proven. Whether "the DVNs attested a
real source-chain burn" is still unverifiable from this chain and is the system's
core trust assumption — the one that failed in April 2026, and the one that today
rests on all four DVN operators (two of them internally single-signer, one sharing
a key across chains) and their off-chain RPC feeds. See
[`04_OFFCHAIN_TRUST.md`](04_OFFCHAIN_TRUST.md) and [`07 §3`](07_SECURITY_AUDIT.md).

*Not independently re-audited here (unchanged from pass 1's boundary): the deeper
Kelp LRT contracts absent from the repo (NodeDelegator, WithdrawalManager,
EigenLayer strategies, per-asset price fetchers), on which `getTotalAssetDeposits`
and `getAssetPrice` depend. Their correctness is assumed; a full rsETH-token audit
would need them.*
