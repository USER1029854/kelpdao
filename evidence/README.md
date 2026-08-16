# Evidence artifacts

Machine-readable live-state reads behind every claim in `docs/`. Regenerate with
the corresponding `tools/` script. All are chain reads (public RPC / Etherscan V2
/ Blockscout) at the snapshot height noted in the top-level README.

| File | What it is | Produced by |
|------|-----------|-------------|
| `STATE_SNAPSHOT.json` | Consolidated live state: locked balance, owner/delegate, solvency reconciliation | `tools/snapshot.py` |
| `lz_config_ethereum_adapter.json` | Full live LayerZero config for the adapter: peers, receive/send ULN (DVNs, confirmations) | `tools/lz_config.py` |
| `lz_config_arbitrum_oft.json` | Same for the Arbitrum OFT (both send+receive) | `tools/lz_config.py` |
| `identify_ethereum.json` | EOA-vs-contract / name / proxy / Safe threshold for every key ETH address | `tools/identify.py` |
| `dvn_0x*.json` / `dvn_arb_*.json` | Per-DVN live quorum, signerSize, active signers, ADMIN/DEFAULT_ADMIN role holders | `tools/dvn_resolve.py` |
| `dvn_default_747c7414.json` | The DeadDVN that is the endpoint default for EID 30320 | `tools/dvn_resolve.py` |
| `roles_lrtconfig.json` | Live MINTER/BURNER/MANAGER/OPERATOR/PAUSER holders in LRTConfig | `tools/roles.py` |
| `roles_timelock.json` | TimelockController proposer/executor/canceller + 10-day delay | `tools/roles.py` |
| `hack_unlocks.json` | All adapter OFTReceived (unlock) events in the hack window; the 116,500 rsETH drain | `tools/history.py` |
| `history_drain.json` | rsETH transfers out of the adapter (early history sample) | `tools/history.py` |
| `peer_history.json` | Full PeerSet timeline: ~24 channels added, mass removal to 4 at block 25,324,299 | `tools/history.py` |
| `uln_config_changes.json` | UlnConfigSet events naming the adapter in the hack window (empty → configs predate window) | inline |
| `forged_packet_verifications.json` | Attempt to isolate the DVN that verified the forged packet (see docs/06 limitation) | inline |
| `simulations.jsonl` | Unprivileged-caller reverts on every value/authority path | `tools/simulate.py` |
| `integrity_upstream_diff.json` | Embedded OZ/LZ files vs real upstream | `tools/integrity.py` |
| `fetch_eth_summary.json` | Manifest of the Ethereum source fetch (names, verified, file counts) | `tools/fetch_many.py` |
