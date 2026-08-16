# 05 — Integrity Checks (shared building blocks vs real upstream)

The question: are the shared building blocks (OpenZeppelin, LayerZero) that this
system is built from **byte-identical to their known-good originals**, or has a
doctored baseline been slipped in that would make a diff-based review blind by
construction? Checked against **real upstream** (GitHub / LayerZero metadata), not
against a copy that shipped with the project.

Evidence: `evidence/integrity_upstream_diff.json` (`tools/integrity.py`).

---

## I1. On-chain LayerZero infrastructure is at canonical addresses
The contracts that actually perform verification and delivery are LayerZero's own
deployments, confirmed against LayerZero's deployment metadata API:

| Contract | Address | Canonical? |
|----------|---------|-----------|
| EndpointV2 | `0x1a44076050125825900e736c501f859c50fE728c` | ✅ in LZ metadata |
| SendUln302 | `0xbB2Ea70C9E858123480642Cf96acbcce1372dCe1` | ✅ |
| ReceiveUln302 | `0xc02Ab410f0734EFa3F14628780e6e695156024C2` | ✅ |
| Executor | `0x173272739Bd7Aa6e4e214714048a9fE699453059` | ✅ |

Because these are LayerZero-deployed canonical addresses (identical for every LZ
V2 OApp), their bytecode is upstream by construction — **Kelp cannot have
doctored them.** The trust-critical verification logic runs here, not in the
target's embedded copies.

## I2. OpenZeppelin files — byte-identical to v5.0.1
The target's embedded OZ files match OpenZeppelin `v5.0.1` upstream after
comment/whitespace normalisation:

- `access/Ownable.sol` — **IDENTICAL**
- `token/ERC20/utils/SafeERC20.sol` — **IDENTICAL**
- `utils/Address.sol` — **IDENTICAL**

The OZ baseline the access-control and token-movement logic depends on is
pristine.

## I3. LayerZero OApp/OFT library code — identical or version-drift only
Compared against LayerZero-v2 upstream:

- `oapp/OApp.sol` — **IDENTICAL**
- `oapp/OAppSender.sol` — **IDENTICAL**
- `oft/libs/OFTMsgCodec.sol` — **IDENTICAL**
- `oapp/OAppReceiver.sol` — differs from `main` only by `RECEIVER_VERSION` 1→2
- `oapp/OAppCore.sol` — differs only by the later `setPeer`/`_setPeer` refactor
- `oft/OFTCore.sol`, `oft/OFTAdapter.sol` — differ only by `oftVersion`
  relocation and `sharedDecimals`/`token` `view`↔`pure`/`external` changes

These are **LayerZero's own changes across releases** (the deployed adapter pins
an earlier `lz-evm-oapp-v2` version; `main` has since evolved), present in every
OApp of that vintage — **not Kelp modifications.** Crucially, the
**security-critical guards are verifiably intact** in the embedded code:

```
OAppReceiver.sol:93   if (address(endpoint) != msg.sender) revert OnlyEndpoint(msg.sender);
OAppReceiver.sol:96   if (_getPeerOrRevert(_origin.srcEid) != _origin.sender) revert OnlyPeer(...);
```

and `OFTCore._credit` / `OFTAdapter._credit` perform a plain 1:1
`safeTransfer` with no injected side effects. No guard was weakened, no hidden
authority added.

## I4. DVN source — no tampering in the trust-critical path
The four Ethereum DVN contracts (`tools`: diffed pairwise):
- `DVN_589ded`, `DVN_a59ba4` — **byte-identical** to `DVN_380275`.
- `DVN_a4fe5a` (Canary) — differs, but the difference is **purely additive
  LayerZero-Read support** (`assignJob`/`getFee` overloads, a `localEidV2`
  immutable, and one *extra* replay-protection selector for
  `ReadLib1002.verify` — a strengthening). `execute()`, `verifySignatures()`, and
  the `MultiSig` quorum logic are **unchanged**.

So the signature-verification and quorum logic — the part that decides whether a
forged attestation is accepted — is identical across all four DVNs and matches the
standard LayerZero DVN.

---

## Conclusion
**No doctored baseline found.** The pieces a diff-based review would rely on are
genuine: OZ pristine, LZ core identical-or-version-drift with guards intact, DVN
verification logic uniform, and the on-chain verification infrastructure is
canonical LayerZero. The system's risk lives in **configuration and authority**
(docs 02–04), not in tampered code.

*Method note:* the version-matched LayerZero tag could not be pinned exactly from
raw GitHub, so a handful of LZ files show textual diffs against `main`. Each was
inspected and attributed to a documented LZ version change with the guard logic
confirmed present; none is a semantic weakening. This residual is listed in
[`06_UNRESOLVED.md`](06_UNRESOLVED.md) for completeness.
