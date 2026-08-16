# 01 — Trust Graph (both directions)

This resolves the target's trust graph the way the brief asks: **outward** (every
address the target leans on) and **upward** (everything that holds power over it
without being it). Every contract named here is saved as real source under
`src/` — see [`ADDRESS_INDEX.md`](../ADDRESS_INDEX.md) for the exact path of each.

---

## 0. The target itself

**`RSETH_OFTAdapter`** — `0x85d456B2DfF1fd8245387C0BfB64Dfb700e98Ef3` (Ethereum,
verified, solc 0.8.22, optimizer 200 runs, EVM `paris`).
Source: `src/ethereum/RSETH_OFTAdapter/`.

The bespoke contract is **eight lines** — it inherits LayerZero's standard
`OFTAdapter` and only wires the constructor:

```solidity
contract RSETH_OFTAdapter is OFTAdapter {
    constructor(address _token, address _lzEndpoint, address _delegate)
        OFTAdapter(_token, _lzEndpoint, _delegate) Ownable(_delegate) {}
}
```

Constructor args (decoded from creation):
- `_token   = 0xA1290d69c65A6Fe4DF752f95823fae25cB99e5A7` (rsETH)
- `_lzEndpoint = 0x1a44076050125825900e736c501f859c50fE728c` (LayerZero EndpointV2)
- `_delegate = 0x1f7a03b70c5448dfd0a2c5a7865169253c2c769b` (an **EOA** at deploy — since migrated; see §Upward)

It is **not a proxy** — the adapter code is immutable and cannot be upgraded.
All behavioural change happens through LayerZero configuration, which is what the
graph below is about.

### The two value paths (from the actual code)

**Send / lock** (`OFTAdapter._debit`): `innerToken.safeTransferFrom(msg.sender, this, amount)` — pulls rsETH in.

**Receive / unlock** (`OFTAdapter._credit`): `innerToken.safeTransfer(_to, amount)` — releases rsETH out.

The unlock is reached only via this chain (verified in
`src/ethereum/RSETH_OFTAdapter/@layerzerolabs/.../oapp/OAppReceiver.sol` and
`.../oft/OFTCore.sol`):

```
LayerZero endpoint  --lzReceive-->  adapter.lzReceive()
    guard 1: require msg.sender == endpoint          (OnlyEndpoint)   [line 93]
    guard 2: require peers[srcEid] == origin.sender  (OnlyPeer)       [line 96]
    --> OFTCore._lzReceive --> _credit(toAddress, amount) --> safeTransfer   [UNLOCK]
```

So an unlock happens iff **the LayerZero endpoint delivers a message from a
configured peer**. The endpoint only delivers after the message clears the
**receive message library + DVN verification**. Everything downstream exists to
make (or break) that guarantee.

---

## Downward — everything the target leans on

Followed behaviourally: every address the contract stores, reads, calls,
delegates to, or sends value to, resolved through proxies to real logic.

### D1. rsETH token — `0xA1290d69c65A6Fe4DF752f95823fae25cB99e5A7`
The locked asset. **TransparentUpgradeableProxy** → impl `RSETH`
(`0x7159107483e623707c18c6e06cbc095bd0717783`).
Source: `src/ethereum/rsETH_token/rsETH_proxy{,_impl}/`.
`safeTransfer`/`safeTransferFrom` targets — the adapter moves this token on every
bridge. Its own mint/upgrade authority is analysed in **Upward**.

### D2. LayerZero EndpointV2 — `0x1a44076050125825900e736c501f859c50fE728c`
The message router. Verified, **canonical LayerZero address** (confirmed against
LayerZero's deployment metadata — see [05](05_INTEGRITY.md)).
Source: `src/ethereum/LayerZero/EndpointV2/`.
The adapter calls it to send, and it is the **only** address allowed to call the
adapter's `lzReceive`. It in turn dispatches to the message libraries below.

### D3. Receive message library — `ReceiveUln302` `0xc02Ab410f0734EFa3F14628780e6e695156024C2`
Canonical LZ. Source: `src/ethereum/LayerZero/ReceiveUln302/`.
**This is the contract that enforces the DVN threshold on inbound messages** —
i.e. it decides whether "enough DVNs verified this packet" before the endpoint
will deliver it. The single most security-relevant dependency. Its live config
for the adapter is in [02](02_LAYERZERO_CONFIG_AND_EXPLOIT.md).

### D4. Send message library — `SendUln302` `0xbB2Ea70C9E858123480642Cf96acbcce1372dCe1`
Canonical LZ. Source: `src/ethereum/LayerZero/SendUln302/`. Governs the outbound
(lock→remote) path's DVN/executor selection and fees.

### D5. Executor — `0x173272739Bd7Aa6e4e214714048a9fE699453059`
`OptimizedTransparentUpgradeableProxy` → impl `Executor`
(`0xfe9ab78ed4f9f3dbb168d9f5e5213d78605c9805`). Canonical LZ.
Source: `src/ethereum/LayerZero/Executor{,_impl}/`.
Off-chain-driven contract that executes delivery once verification is committed.
It cannot itself bypass verification, but it is part of the delivery path.

### D6. The four required receive-DVNs (Ethereum)
The verifier set that protects every inbound channel. All verified `DVN`
contracts; source under `src/ethereum/LayerZero/DVNs/`.

| Address | Operator | Internal quorum | Notes |
|---------|----------|-----------------|-------|
| `0x589dedbd617e0cbcb916a9223f4d1300c294236b` | LayerZero Labs | 2-of-3 | signers rotated post-deploy |
| `0x380275805876ff19055ea900cdb2b46a94ecf20d` | Horizen | 2-of-2 | |
| `0xa4fe5a5b9a846458a70cd0748228aed3bf65c2cd` | Canary | 1-of-1 | LayerZero **Read**-capable DVN variant |
| `0xa59ba433ac34d2927232918ef5b2eaafcf130ba5` | Nethermind | 1-of-1 | single signer `0xbbd4502c…` |

Operator names are from LayerZero's DVN metadata; quorums/signers/admins are read
from chain (see [04](04_OFFCHAIN_TRUST.md) and `evidence/dvn_*.json`).

### D7. The four remote peers (the burn sources that trigger unlock)
Each is an `RSETH_OFT` mint/burn contract on its chain; a burn there is what a
valid inbound message claims. All are saved.

| EID | Chain | Peer / OFT | Source |
|-----|-------|-----------|--------|
| 30110 | Arbitrum | `0x4186bfc76e2e237523cbc30fd220fe055156b41f` | `src/arbitrum/RSETH_OFT/` |
| 30181 | Mantle | `0x4186bfc76e2e237523cbc30fd220fe055156b41f` | `src/mantle/RSETH_OFT/` |
| 30184 | Base | `0x1bc71130a0e39942a7658878169764bbd8a45993` | `src/base/RSETH_OFT/` |
| 30339 | Ink | `0xc3eacf0612346366db554c991d7858716db09f58` | `src/ink/RSETH_OFT/` |

The Arbitrum side is fully resolved (its own LayerZero libs + 4 DVNs are saved
under `src/arbitrum/LayerZero/`) because its **send** path is what attests burns
back to Ethereum. The remote OFTs are **vanilla** LayerZero `OFT`s — no custom
mint/burn, no extra roles (confirmed by reading each). Their only authority is
the owner/delegate (see Upward).

---

## Upward — everything that holds power over the target

The worse cases: what can move the target's asset or change the rules it runs by,
without being the target.

### U1. Adapter owner **and** LayerZero delegate — `0xCbcdd778AA25476F203814214dD3E9b9c46829A1`
A **Gnosis Safe 3-of-6** (proxy → GnosisSafe v1.3.0 singleton).
Source: `src/ethereum/authority/OwnerDelegate_Safe3of6{,_impl}/`.
This one address holds **both** OApp-owner powers (`setPeer`, `setEnforcedOptions`,
`setDelegate`, `setMsgInspector`) **and** the LayerZero delegate role
(`endpoint.setConfig` → rewrite the DVN set, change libraries). **It can
reconfigure the receive DVN threshold back to 1-of-1 and add arbitrary peers —
the precise capability whose (mis)use produced the April 2026 drain.** Full
membership and cross-chain reuse in [03](03_AUTHORITY_AND_STATE.md).

Note: the constructor delegate was the **EOA** `0x1f7a03b7…`; delegate/owner has
since been migrated to this Safe (confirmed: live `owner()` and
`endpoint.delegates(adapter)` both return the Safe).

### U2. rsETH mint authority (can create the locked asset)
rsETH `mint()` is gated by `MINTER_ROLE`, held by two Kelp contracts, subject to a
daily mint-limit modifier:
- `0x036676389e48133b63a802f8635ad39e752d375d` → **LRTDepositPool** (`src/ethereum/rsETH_minting/Minter1_LRTDepositPool_impl/`)
- `0x349a73444b1a310bae67ef67973022020d70020d` → **LRTOracle** (`src/ethereum/rsETH_minting/Minter2_impl/`)

Roles live in **LRTConfig** `0x947Cb49334e6571ccBFEF1f1f1178d8469D65ec7`
(proxy+impl saved). Minting rsETH does **not** by itself drain the lockbox (it
dilutes holders), but it is authority over the locked asset and is documented for
completeness. The deeper Kelp staking machinery (NodeDelegators, EigenLayer
strategies, withdrawal manager) is rsETH's ETH-backing and is **out of the
lockbox's direct unlock path** — named, not expanded (see [06](docs/06_UNRESOLVED.md)).

### U3. rsETH / LRTConfig upgrade authority (can replace the token)
Both proxies are administered by ProxyAdmin `0xb61e0e39…`, owned by
**TimelockController** `0x49bD9989E31aD35B0A62c20BE86335196A3135B1`
(**minDelay = 10 days**; proposer/canceller = Kelp **6-of-11 Safe**
`0xb3696a817d…`; open executor). Replacing the rsETH implementation would be total
control over the locked asset, but it is time-locked and multisig-gated.

### U4. LayerZero infrastructure owners (upstream of the libraries)
`EndpointV2`, `SendUln302`, `ReceiveUln302` are owned by LayerZero's own multisig
`0xbe010a7e3686fdf65e93344ab664d065a0b02478`. LayerZero can set **default**
libraries and default configs, and can change the DVN contracts' code only via
each DVN's admin set. This is LayerZero-protocol trust, shared by every LZ OApp;
it is named here as an upstream authority but is not Kelp-specific.

---

## Graph closure

Following the code outward, the graph stops growing at: the rsETH token (and its
role registry / timelock), the canonical LayerZero stack (endpoint, two libs,
executor, DVNs), and the four remote OFTs (each closing back to the adapter as
their only peer). Following upward, it stops at the multisigs and timelock above.
No stored address, privileged role, standing approval, or configuration switch in
the value path is left unnamed; the residual off-chain and out-of-scope items are
in [06](06_UNRESOLVED.md).
