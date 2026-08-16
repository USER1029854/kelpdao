# Address Index

Every address the graph reaches → what it is → where its source lives.
`—` = no source (EOA / multisig signer / off-chain). Chains: Ethereum unless the path says `arbitrum/`,`base/`,`mantle/`,`ink/`.

| Address | What it is | Source path |
|---|---|---|
| `0x85d456b2dff1fd8245387c0bfb64dfb700e98ef3` | TARGET — RSETH_OFTAdapter (lockbox), Ethereum | src/ethereum/RSETH_OFTAdapter |
| `0xf2e380c90e6c09721297526dbc74f870e114dfcb` | Arbitrum required DVN — Canary (Read variant) | src/arbitrum/LayerZero/DVNs/DVN_f2e380 |
| `0x19670df5e16bea2ba9b9e68b48c054c5baea06b8` | Arbitrum required DVN — Horizen (2-of-2) | src/arbitrum/LayerZero/DVNs/DVN_19670d |
| `0x2f55c492897526677c5b68fb199ea31e2c126416` | Arbitrum required DVN — LayerZero Labs | src/arbitrum/LayerZero/DVNs/DVN_2f55c4 |
| `0xa7b5189bca84cd304d8553977c7c614329750d99` | Arbitrum required DVN — Nethermind (1-of-1, same key as ETH) | src/arbitrum/LayerZero/DVNs/DVN_a7b518 |
| `0xd9db270c1b5e3bd161e8c8503c55ceabee709552` | GnosisSafe | src/ethereum/authority/OwnerDelegate_Safe3of6_impl |
| `0x947cb49334e6571ccbfef1f1f1178d8469d65ec7` | LRTConfig (role registry, proxy) | src/ethereum/rsETH_token/LRTConfig |
| `0xd4f475a7df199b3106f622a3a825ff399d4dafce` | LRTConfig implementation | src/ethereum/rsETH_token/LRTConfig_impl |
| `0xea38dfa108318288f36f13d06e821a64acda8320` | LRTDepositPool implementation | src/ethereum/rsETH_minting/Minter1_LRTDepositPool_impl |
| `0xc59110239240761ccd3e670288443316e10dd271` | LRTOracle implementation | src/ethereum/rsETH_minting/Minter2_impl |
| `0x1a44076050125825900e736c501f859c50fe728c` | LayerZero EndpointV2 (canonical) | src/ethereum/LayerZero/EndpointV2 |
| `0x173272739bd7aa6e4e214714048a9fe699453059` | LayerZero Executor (proxy, canonical) | src/ethereum/LayerZero/Executor |
| `0xfe9ab78ed4f9f3dbb168d9f5e5213d78605c9805` | LayerZero Executor implementation | src/ethereum/LayerZero/Executor_impl |
| `0x036676389e48133b63a802f8635ad39e752d375d` | MINTER_ROLE — LRTDepositPool (proxy) | src/ethereum/rsETH_minting/Minter1_LRTDepositPool |
| `0x349a73444b1a310bae67ef67973022020d70020d` | MINTER_ROLE — LRTOracle (proxy) | src/ethereum/rsETH_minting/Minter2 |
| `0xcbcdd778aa25476f203814214dd3e9b9c46829a1` | OWNER + LZ DELEGATE — Gnosis Safe 3-of-6 (bridge governance) | src/ethereum/authority/OwnerDelegate_Safe3of6 |
| `0x7b9e184e07a6ee1ac23eae0fe8d6be2f663f05e6` | ReceiveUln302 | src/arbitrum/LayerZero/ReceiveUln302 |
| `0xc02ab410f0734efa3f14628780e6e695156024c2` | ReceiveUln302 (canonical) — enforces receive DVN threshold | src/ethereum/LayerZero/ReceiveUln302 |
| `0x4186bfc76e2e237523cbc30fd220fe055156b41f` | Remote peer — RSETH_OFT on Arbitrum (30110) & Mantle (30181) | src/arbitrum/RSETH_OFT |
| `0x1bc71130a0e39942a7658878169764bbd8a45993` | Remote peer — RSETH_OFT on Base (30184) | src/base/RSETH_OFT |
| `0xc3eacf0612346366db554c991d7858716db09f58` | Remote peer — RSETH_OFT on Ink (30339) | src/ink/RSETH_OFT |
| `0xa4fe5a5b9a846458a70cd0748228aed3bf65c2cd` | Required DVN — Canary (1-of-1, LZ Read variant) | src/ethereum/LayerZero/DVNs/DVN_a4fe5a |
| `0x380275805876ff19055ea900cdb2b46a94ecf20d` | Required DVN — Horizen (2-of-2) | src/ethereum/LayerZero/DVNs/DVN_380275 |
| `0x589dedbd617e0cbcb916a9223f4d1300c294236b` | Required DVN — LayerZero Labs (2-of-3) | src/ethereum/LayerZero/DVNs/DVN_589ded |
| `0xa59ba433ac34d2927232918ef5b2eaafcf130ba5` | Required DVN — Nethermind (1-of-1, signer 0xbbd4502c) | src/ethereum/LayerZero/DVNs/DVN_a59ba4 |
| `0x975bcd720be66659e3eb3c0e4f1866a3020e493a` | SendUln302 | src/arbitrum/LayerZero/SendUln302 |
| `0xbb2ea70c9e858123480642cf96acbcce1372dce1` | SendUln302 (canonical) | src/ethereum/LayerZero/SendUln302 |
| `0x7159107483e623707c18c6e06cbc095bd0717783` | rsETH implementation (RSETH) | src/ethereum/rsETH_token/rsETH_proxy_impl |
| `0xa1290d69c65a6fe4df752f95823fae25cb99e5a7` | rsETH token (proxy) | src/ethereum/rsETH_token/rsETH_proxy |
| `0x4966260619701a80637cdbdac6a6ce0131f8575e` | ATTACKER EOA (sent the drain lzReceive tx) | — |
| `0x8b1b6c9a6db1304000412dd21ae6a70a82d60d3b` | ATTACKER recipient (received 116,500 rsETH; balance now 0) | — |
| `0x96d97d66d4290c9182a09470a5775ff90daf922c` | Arbitrum OFT owner/delegate — Safe 3-of-6 (same signers as ETH) | — |
| `0x62de59c08eb5dae4b7e6f7a8cad3006d6965ec16` | BURNER_ROLE holder | (not fetched — see notes) |
| `0x7da95539762dd11005889f6b72a6674a4888b56d` | Base OFT owner/delegate — Safe 3-of-6 | (not fetched — see notes) |
| `0x747c741496a507e4b404b50463e691a8d692f6ac` | DeadDVN — endpoint DEFAULT DVN for EID 30320 (cannot verify) | — |
| `0x7a1112494843d0228bffba13ef3ce57f4c35a461` | Ink OFT owner/delegate — Safe 3-of-6 (same signers) | — |
| `0xb3696a817d01c8623e66d156b6798291fa10a46d` | Kelp registry admin — Gnosis Safe 6-of-11; Timelock proposer | (not fetched — see notes) |
| `0xbe010a7e3686fdf65e93344ab664d065a0b02478` | LayerZero owner multisig (owns Endpoint/Uln libs) | — |
| `0xfa3ba682f2210d05d087b331c71f5b34f16cd3e9` | Mantle OFT owner/delegate — Safe 3-of-6 | (not fetched — see notes) |
| `0x1f7a03b70c5448dfd0a2c5a7865169253c2c769b` | Original constructor delegate — EOA (since migrated to the Safe) | — |
| `0xb61e0e39b6d4030c36a176f576aabe44bf59dc78` | ProxyAdmin for rsETH + LRTConfig (owned by Timelock) | (not fetched — see notes) |
| `0x49bd9989e31ad35b0a62c20be86335196a3135b1` | TimelockController (10-day) — rsETH/LRTConfig upgrade authority | (not fetched — see notes) |
