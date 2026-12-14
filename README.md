# PredictionPot — LLM-settled peer prediction pot for GenLayer

Two people who disagree about a plain-language yes/no question lock equal
GEN stakes; after the resolution time, anyone submits an evidence URL and
GenLayer validators settle the question by LLM consensus against explicit
resolution criteria. Winner takes the whole pot (2x stake); an
"unresolved" verdict refunds both sides. No liquidity, no odds, no order
book — a symmetric escrow for private disagreements, distinct from
MilestoneEscrow (payer/worker schedule) and BountyEscrow (open race).

Lifecycle: `create_pot` (proposer locks stake, picks a side) →
`accept_pot` (counterparty locks exactly the same stake) → `settle`
(evidence URL, LLM verdict: yes/no/unresolved). Safety valves:
`cancel_pot` before matching, `reclaim_unmatched` after the accept
deadline, pull-payment `claim()` fallback.

The consensus payload is a single enumerable outcome so strict-equality
equivalence can hold across validators.

Tests: `PYTHONPATH=. pytest tests/direct/ -v` — 14 direct-mode tests.
Lint: `genvm-lint check contracts/prediction_pot.py` — passed, 10 methods.

Author: Malaka (District-X), Dec 2026. Network: GenLayer Studio (61999).
