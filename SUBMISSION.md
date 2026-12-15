# Submission package — PredictionPot (Intelligent Contracts, 0–500 PTS)

Title: PredictionPot — LLM-settled peer prediction pot

Notes (final):
PredictionPot is a symmetric two-sided prediction escrow for GenLayer: a proposer locks GEN on a yes/no question with explicit resolution criteria, one counterparty matches the exact stake on the opposite side, and after the resolution time anyone can settle it with an evidence URL judged by LLM validator consensus (enumerable yes/no/unresolved outcome under strict equality). Winner takes the pot; unresolved refunds both. Includes cancel-before-match, reclaim-unmatched and pull-payment fallback. 14 direct tests pass, genvm-lint clean. Distinct from my MilestoneEscrow and BountyEscrow primitives.

Evidence:
1. GitHub Repository — https://github.com/District-X/genlayer-prediction-pot
2. GenLayer Explorer Contract — https://explorer-studio.genlayer.com/address/0x051a6cEb6A133cd81C61Ab9DF36b18be4010F207
Status: PUBLISHED + DEPLOYED 15 Dec 2026 from author's Rabby 0xE652dB539508F19AE0D2A62aFE66476bA1394cD0 via CLI --wallet browser. Tx 0xe41b296c5c04407b0da18575dd4976638653193baead0271fb7b2088163c866a, ACCEPTED (4 AGREE / 1 IDLE). Deployed code verified byte-identical to repo file (11,202 bytes). Portal submission pending.
