# 08 — Entry-Point Enumeration (Artifact 1)

Every externally-reachable function across the in-scope contracts, its guard, and
a one-line reason it is not exploitable by an unprivileged attacker. Built
mechanically from the source, before triage. Views with no state effect are
listed compactly. "Safe" = cannot be used by an unprivileged caller to violate an
invariant in §1 of [`07`](07_SECURITY_AUDIT.md).

Legend for guards: **open** = callable by anyone · **onlyOwner/role** = access
control · **onlyEndpoint** = LZ endpoint only · **self/quorum** = DVN internal.

---

## A. OFT bridge — `RSETH_OFTAdapter` (Ethereum) & `RSETH_OFT` (Arbitrum/Mantle/Base/Ink)

Same inherited OApp/OFT surface. The adapter's `_debit/_credit` lock/unlock; the
remote OFTs' `_debit/_credit` burn/mint. Bespoke contracts add **only** a
constructor.

| Function | Guard | State written | Why not exploitable |
|----------|-------|---------------|---------------------|
| `send(SendParam,MessagingFee,refund)` | open (payable) | pulls/burns caller's tokens; emits LZ msg | Debits caller's **own** balance first (`safeTransferFrom`/`_burn`); amount is dust-removed (rounds **down**). Can't send tokens you don't have; lossless (I3). |
| `lzReceive(Origin,guid,msg,exec,extra)` | **onlyEndpoint** + peer check | credits/mints to recipient | Reverts unless `msg.sender==endpoint` **and** `peers[srcEid]==sender` (confirmed revert for arbitrary caller). Endpoint only calls after DVN verification (I1/I2). |
| `lzReceiveAndRevert(InboundPacket[])` | open (PreCrime sim) | none (always reverts) | Simulation harness; always reverts with the result — no state persists. |
| `setPeer(uint32,bytes32)` | onlyOwner | `peers[eid]` | Owner = 3/6 Safe; confirmed revert for non-owner (`OwnableUnauthorizedAccount`). (I4) |
| `setDelegate(address)` | onlyOwner | endpoint delegate | Same. Cannot self-grant LZ config authority. (I4) |
| `setEnforcedOptions(EnforcedOptionParam[])` | onlyOwner | `enforcedOptions` | Same; only affects gas/options, not accounting. |
| `setMsgInspector(address)` | onlyOwner | `msgInspector` | Same; inspector can only *reject* messages, not create value. |
| `setPreCrime(address)` | onlyOwner | `preCrime` | Same; simulation-only wiring. |
| `quoteSend`,`quoteOFT`,`token`,`approvalRequired`,`oftVersion`,`sharedDecimals`,`decimalConversionRate`,`isPeer`,`oApp`,`oAppVersion`,`composeMsgSender`,`allowInitializePath`,`nextNonce`,`peers`,`endpoint`,`enforcedOptions`,`combineOptions`,`msgInspector`,`owner` | open (view/pure) | none | Read-only; `allowInitializePath`/`nextNonce`/`isPeer` only reflect peer state. |

Composition note: `send` targets exactly one `dstEid`; one send → one remote
mint. One burn → one message → one delivery (replay-protected) → one unlock. No
double-spend across chains (see [`09`](09_STATE_DEPENDENCY_MAP.md)).

---

## B. LayerZero Endpoint V2 (canonical, `0x1a44…`)

Canonical LayerZero code (confirmed upstream). Trust-critical / permissionless
entry points:

| Function | Guard | Why not exploitable |
|----------|-------|---------------------|
| `lzReceive(Origin,receiver,guid,msg,extra)` | open, but requires committed verification | Only delivers a packet whose payloadHash was set by `verify` after DVN threshold met; clears it after (no replay). An attacker calling it early finds nothing verified → reverts. |
| `verify(Origin,receiver,payloadHash)` | onlyReceiveLibrary | Only the configured receive library (ReceiveUln302) can mark verified, and only after `_checkVerifiable`. |
| `send(MessagingParams,refund)` | onlyOApp (sender) | Charges/sends on behalf of the calling OApp only. |
| `setConfig`,`setSendLibrary`,`setReceiveLibrary`,`setReceiveLibraryTimeout`,`setDelegate`,`skip`,`nilify`,`burn`,`clear` | onlyDelegate/OApp | Per-OApp authority = the OApp's delegate (3/6 Safe). Confirmed `setConfig` reverts `LZ_Unauthorized` for arbitrary caller. |
| `sendCompose`,`lzCompose`,`clearCompose` | compose sender / open | Compose executes in the *recipient's* context with authenticated `(guid,index)`; cannot forge the OApp's authority. |
| `registerLibrary`,`setDefaultSendLibrary`,`setDefaultReceiveLibrary`,`setLzToken`,`recoverToken`,`owner` | endpoint owner (LayerZero) | LayerZero-protocol governance; upstream trust, not Kelp-controlled. |
| `quote`, getters (`getConfig`,`getSendLibrary`,`getReceiveLibrary`,`delegates`,`inboundNonce`,`initializable`,`verifiable`,…) | open (view) | Read-only. |

## C. ReceiveUln302 / SendUln302 (canonical, `0xc02Ab4…` / `0xbB2Ea7…`)

| Function | Guard | Why not exploitable |
|----------|-------|---------------------|
| `commitVerification(packetHeader,payloadHash)` | open | Requires `_checkVerifiable` (all required DVNs signed exact packet at ≥ confirmations) then calls `endpoint.verify`. Fail-closed: missing DVN or empty config → revert. Reclaims (deletes) DVN storage so it cannot be re-committed. |
| `verify(packetHeader,payloadHash,confirmations)` | open, records under `msg.sender` | Records an attestation keyed by the **caller** address; only counts toward the threshold if that address is a configured required/optional DVN. A non-DVN attestation is ignored by `_checkVerifiable`. |
| `send(packet,options,payInLzToken)` (SendUln) | onlyEndpoint | Fee/verification job assignment on the send path; endpoint-gated. |
| `setDefaultUlnConfigs`,`setDefaultExecutorConfigs`,`setTreasury`,`withdrawFee`,`owner` | library owner (LayerZero) | Upstream protocol governance. |

## D. DVN (canonical, the 4 required verifiers)

| Function | Guard | Why not exploitable |
|----------|-------|---------------------|
| `verify(...)` / `assignJob` / `getFee` | MESSAGE_LIB_ROLE / ACL | Only the message libraries can drive a DVN; an attacker cannot make a DVN record an attestation. |
| `execute(ExecuteParam[])` | ADMIN_ROLE **and** signer-quorum sig | Requires both an admin caller **and** `verifySignatures` (strictly-increasing set of registered signers over a `vid`+expiration hash, `usedHashes` replay-guarded). An attacker has neither. |
| `setSigner`,`setQuorum` | self (`onlySelf`) | Reachable only via `execute` → satisfies the quorum-signature requirement. |
| `setDstConfig`,`setPriceFeed`,`setWorkerFeeLib`,`withdrawFee`,`withdrawToken`,`setPaused`,`setSupportedOptionTypes` | ADMIN_ROLE / role | Operational; not an unprivileged path. |
| `quorum`,`signerSize`,`signers`,`hasRole`,`vid`,… | open (view) | Read-only. |

**Boundary:** the DVN's *on-chain* guards are sound; its *off-chain* honesty (does
an attestation match a real source-chain event?) is the trust assumption in §3 of
[`07`](07_SECURITY_AUDIT.md).

## E. Executor (canonical, `0x173272…`)

`execute`/`nativeDrop`/compose relays are executor-role gated; it delivers
already-verified packets and **cannot bypass** the DVN threshold (the receive
library enforces it). Config setters are role-gated. Compromise degrades liveness,
not safety.

---

## F. rsETH token — `RSETH` (`0xA1290d…`)

| Function | Guard | State | Why not exploitable |
|----------|-------|-------|---------------------|
| `mint(to,amount)` | MINTER_ROLE + `whenNotPaused` + daily limit + not-blocked | supply, `currentPeriodMintedAmount` | Confirmed revert for non-minter. Only the deposit pool / oracle mint; rate-limited. (I5) |
| `burnFrom(account,amount)` | BURNER_ROLE + `whenNotPaused` | supply | Role-gated. |
| `transfer`,`transferFrom`,`approve` | standard ERC20, blocklist-checked | balances/allowances | `_transfer` is `super._transfer` (lossless, no fee/rebase — adapter's I3 assumption holds). Blocklist only *reverts* transfers; cannot move others' funds. |
| `recoverFrozenFunds(from)` | onlyLRTAdmin | moves a *blocked* account's balance to custody | Privileged; only affects an account already admin-blocked. Not attacker-reachable. |
| `blockUserTransfers`,`addPermanentExemptions` | onlyLRTManager | `transfersBlockedUntil`,`isPermanentlyExempt` | Privileged; attacker can't block/exempt anyone. |
| `pause`,`unpause`,`setCustodyAddress`,`setMaxMintAmountPerDay` | role-gated | flags/params | Privileged. |
| `getCurrentPeriodStartTime`,`remainingDailyMintLimit`,`getNextDailyLimitResetTimestamp`,`transfersBlockedUntil`,`isPermanentlyExempt`,balances,… | view | none | Read-only. |

## G. LRTConfig (`0x947Cb4…`)

All state-changing functions are role-gated: `addNewSupportedAsset`
(TIME_LOCK_ROLE), `updateAssetDepositLimit`/`updateAssetStrategy` (MANAGER),
`setRSETH`/`setToken`/`setContract`/`setMaxNegligibleAmount` (DEFAULT_ADMIN_ROLE),
`setProtocolFeeBps`/`setEigenLayerRewardReceiver` (MANAGER),
`removeSupportedAsset` (MANAGER), `pauseAll` (PAUSER_ROLE). Getters
(`getContract`,`getLSTToken`,`getSupportedAssetList`,`depositLimitByAsset`,…) are
views. No unprivileged state-changing entry point.

## H. LRTDepositPool (`0x036676…`)

| Function | Guard | State | Why not exploitable |
|----------|-------|-------|---------------------|
| `depositETH(minRSETH,ref)` | open, `nonReentrant`,`whenNotPaused` | mints rsETH to caller | Mints `msg.value/rsETHPrice` at NAV; caller supplies equal ETH value. Fair (I5); slippage-guarded; price is NAV, not spot-manipulable. |
| `depositAsset(asset,amt,minRSETH,ref)` | open, `nonReentrant`,`whenNotPaused`, supported-asset | mints rsETH to caller | Same; `amt*assetPrice/rsETHPrice`, asset pulled from caller. Fair. |
| `swapETHForAssetWithinDepositPool` | **onlyLRTOperator** | moves pool assets | Privileged; not attacker-reachable. |
| `swapAssetForETHWithinDepositPool` | **onlyLRTOperator** | moves pool ETH | Privileged. |
| `receive()`,`receiveFromRewardReceiver/LRTConverter/NodeDelegator` | open (payable) | just receives ETH | Empty bodies; donated ETH raises TVL for *existing* holders — donor gains nothing back (only role-holders move pool funds). No profit. |
| `transferAssetToNodeDelegator`,`transferETHToNodeDelegator`,`transferAssetToLRTUnstakingVault`,`transferETHToLRTUnstakingVault` | ASSET_TRANSFER_ROLE / manager | moves funds to NDCs/vault | Privileged. |
| `stakeEthForStETH` | onlyLRTManager | stakes with Lido | Privileged. |
| `addNodeDelegator…`,`removeNodeDelegator…`,`updateMaxNodeDelegatorLimit`,`setMaxNegligibleAmount`,`setMinAmountToDeposit`,`pause`,`unpause`,`maxApprove/revokeApproveToLRTConverter` | onlyLRTAdmin/Manager/Pauser | params/approvals | Privileged. |
| `getRsETHAmountToMint`,`getSwap…ReturnAmount`,`getTotalAssetDeposits`,`getAssetCurrentLimit`,`getNodeDelegatorQueue`,`getAssetDistributionData`,`getETHDistributionData` | view | none | Read-only pricing/accounting. |

## I. LRTOracle (`0x349a73…`)

| Function | Guard | State | Why not exploitable |
|----------|-------|-------|---------------------|
| `updateRSETHPrice()` | open, `whenNotPaused` | `rsETHPrice`,`highestRsethPrice`, mints fee to treasury | Computes NAV from real holdings (`getTotalAssetDeposits` × Chainlink price / supply); an attacker cannot move NAV in-tx. Upside guarded by `pricePercentageLimit`; downside auto-pauses; fee-mint daily-capped and paid to **treasury**, not caller. No attacker value. |
| `updateRSETHPriceAsManager` | onlyLRTManager | same | Privileged bypass of the price-limit guard only. |
| `updatePriceOracleFor(Validated)`,`setPricePercentageLimit`,`setMaxFeeMintAmountPerDay`,`pause`,`unpause`,`reinitialize` | LRTAdmin/Manager/Pauser | oracle wiring/params | Privileged. |
| `getAssetPrice`,`rsETHPrice`,`assetPriceOracle`,`remainingDailyFeeMintLimit`,… | view | none | Read-only. |

---

## Summary of unprivileged state-changing entry points (the whole attack surface)

Exactly six functions change state for an arbitrary caller; all are safe:
1. `OFT.send` — debits caller's own tokens, lossless.
2. `OFT.lzReceive` — endpoint + peer + DVN gated.
3. `Endpoint.lzReceive` / `ReceiveUln302.commitVerification` — DVN-threshold gated, fail-closed.
4. `LRTDepositPool.depositETH` / `depositAsset` — fair NAV mint of equal value.
5. `LRTDepositPool.receive*` — accepts ETH, no attacker-gameable effect.
6. `LRTOracle.updateRSETHPrice` — recomputes real NAV, no caller benefit.

Everything else is either a view or role-gated (owner/delegate/minter/manager/
admin/pauser/operator), and the gates were confirmed to revert for an arbitrary
caller against live state.
