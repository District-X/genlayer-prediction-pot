# Submission package — PredictionPot (Intelligent Contracts, 0–500 PTS)

Title: PredictionPot — LLM-settled peer prediction pot

Notes draft (fill deploy address after author-signed deploy):
PredictionPot is a symmetric two-sided prediction escrow for GenLayer: a proposer locks GEN on a yes/no question with explicit resolution criteria, one counterparty matches the exact stake on the opposite side, and after the resolution time anyone can settle it with an evidence URL judged by LLM validator consensus (enumerable yes/no/unresolved outcome under strict equality). Winner takes the pot; unresolved refunds both. Includes cancel-before-match, reclaim-unmatched and pull-payment fallback. 14 direct tests pass, genvm-lint clean. Distinct from my MilestoneEscrow and BountyEscrow primitives.

Evidence (after deploy): GitHub repo URL + Explorer contract URL.
Status: LOCAL BUILD ONLY 14 Dec 2026 — not published, not deployed, not submitted. Awaiting user approval; deploy must be signed by user's Rabby 0xE652dB539508F19AE0D2A62aFE66476bA1394cD0 via CLI --wallet browser.
