# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

# PredictionPot — a two-sided, LLM-settled peer prediction pot for GenLayer.
#
# Problem: two people who disagree about a plain-language question ("will
# X ship before March?", "did the release meet its stated criteria?") have
# no trustless way to lock equal stakes and let the evidence decide.
# Prediction markets need liquidity, an order book and a price; a private
# disagreement between two parties needs none of that — it needs an escrow
# that both sides fund equally and a judge that reads the evidence.
#
# This contract is that primitive:
#   1. A proposer creates a pot: a yes/no question, explicit resolution
#      criteria, the side they take, an equal stake, an accept deadline
#      (by when a counterparty must match) and a resolution time (after
#      which evidence may be judged). The proposer's stake is locked.
#   2. One counterparty accepts by locking exactly the same stake on the
#      opposite side before the accept deadline. No partial matches, no
#      odds, no third party: the pot is exactly 2x the stake.
#   3. After the resolution time, anyone may submit an evidence URL and
#      trigger settlement: the contract fetches the page, an LLM judges
#      the question against the criteria, and validators reach consensus
#      through the equivalence principle. The consensus payload is a
#      single enumerable outcome ("yes" / "no" / "unresolved") so strict
#      equality can hold across validators. The side matching the outcome
#      receives the whole pot; "unresolved" (evidence missing, ambiguous
#      or not yet decisive) refunds both stakes and closes the pot, so
#      funds are never hostage to an unjudgeable question.
#   4. Safety valves: the proposer may cancel and be refunded any time
#      before a counterparty accepts; if nobody accepts by the accept
#      deadline the proposer may reclaim; a pull-payment fallback
#      (claimable balances) applies if a push transfer ever fails.
#
# How this differs from the sibling escrow primitives: MilestoneEscrow is
# a payer/worker schedule, BountyEscrow is an open single-winner race.
# PredictionPot is symmetric — both parties stake, neither is the judge,
# and the verdict settles a factual question rather than grading work.
#
# Value is GEN (wei, 1 GEN = 10^18 wei). Amounts use u256 throughout.
# Network target: GenLayer Studio (61999) / Studio Next (61997).
# Author: Malaka (District-X) — Builder contribution, Dec 2026.

import json
from datetime import datetime

from dataclasses import dataclass
from genlayer import *


@allow_storage
@dataclass
class Pot:
    id: str
    proposer: Address
    counterparty: str  # hex address, "" until accepted
    question: str
    criteria: str
    proposer_side: str  # "yes" | "no"
    stake: u256
    accept_deadline: u256
    resolution_time: u256
    status: str  # open | matched | settled | refunded | cancelled
    outcome: str  # "" | "yes" | "no" | "unresolved"
    winner: str  # hex address, "" unless settled with a winner


class PredictionPot(gl.Contract):
    pots: TreeMap[str, Pot]
    claimable: TreeMap[str, u256]
    pot_count: u256

    def __init__(self):
        self.pot_count = 0

    # -- internal helpers -------------------------------------------------

    def _now(self) -> int:
        raw = gl.message_raw["datetime"]
        if isinstance(raw, (int, float)):
            return int(raw)
        return int(datetime.fromisoformat(str(raw)).timestamp())

    def _get_pot(self, pot_id: str) -> Pot:
        if pot_id not in self.pots:
            raise gl.vm.UserError("Pot not found")
        return self.pots[pot_id]

    def _pay(self, recipient: Address, amount: u256) -> None:
        if amount <= 0:
            return
        try:
            gl.get_contract_at(recipient).emit_transfer(value=u256(int(amount)))
        except Exception:
            key = recipient.as_hex
            self.claimable[key] = self.claimable.get(key, 0) + amount

    def _judge(self, question: str, criteria: str, evidence_url: str) -> str:
        def judge() -> str:
            web_data = gl.nondet.web.render(evidence_url, mode="text")
            task = f"""
Settle a yes/no prediction question from the evidence page.

Question: {question}

Resolution criteria:
{criteria}

Evidence page content:
{web_data}

Respond in JSON:
{{
    "outcome": str // exactly one of: "yes" (the evidence clearly shows the answer is yes under the criteria), "no" (the evidence clearly shows the answer is no), "unresolved" (the evidence is missing, unreachable, ambiguous, or does not yet decide the question)
}}

It is mandatory that you respond only using the JSON format above,
nothing else. Don't include any other words or characters,
your output must be only JSON without any formatting prefix or suffix.
This result should be perfectly parsable by a JSON parser without errors.
        """
            result = gl.nondet.exec_prompt(task, response_format="json")
            return json.dumps(result, sort_keys=True)

        verdict = json.loads(gl.eq_principle.strict_eq(judge))
        outcome = str(verdict.get("outcome", ""))
        if outcome not in ("yes", "no", "unresolved"):
            outcome = "unresolved"
        return outcome

    # -- pot lifecycle ------------------------------------------------------

    @gl.public.write.payable
    def create_pot(
        self,
        question: str,
        criteria: str,
        proposer_side: str,
        stake: u256,
        accept_deadline: u256,
        resolution_time: u256,
    ) -> str:
        if gl.message.value != stake:
            raise gl.vm.UserError("Sent value must equal the stake")
        if stake <= 0:
            raise gl.vm.UserError("Stake must be positive")
        if proposer_side not in ("yes", "no"):
            raise gl.vm.UserError("Side must be yes or no")
        if question == "" or criteria == "":
            raise gl.vm.UserError("Question and criteria are required")
        now = self._now()
        if accept_deadline <= now:
            raise gl.vm.UserError("Accept deadline must be in the future")
        if resolution_time <= accept_deadline:
            raise gl.vm.UserError("Resolution time must be after the accept deadline")

        pot_id = f"pot_{self.pot_count}"
        self.pot_count += 1
        self.pots[pot_id] = Pot(
            id=pot_id,
            proposer=gl.message.sender_address,
            counterparty="",
            question=question,
            criteria=criteria,
            proposer_side=proposer_side,
            stake=stake,
            accept_deadline=accept_deadline,
            resolution_time=resolution_time,
            status="open",
            outcome="",
            winner="",
        )
        return pot_id

    @gl.public.write.payable
    def accept_pot(self, pot_id: str) -> None:
        # Counterparty locks exactly the same stake on the opposite side.
        pot = self._get_pot(pot_id)
        if pot.status != "open":
            raise gl.vm.UserError("Pot is no longer open")
        if gl.message.sender_address == pot.proposer:
            raise gl.vm.UserError("Proposer cannot accept their own pot")
        if self._now() > int(pot.accept_deadline):
            raise gl.vm.UserError("Accept deadline has passed")
        if gl.message.value != pot.stake:
            raise gl.vm.UserError("Sent value must equal the stake exactly")

        pot.counterparty = gl.message.sender_address.as_hex
        pot.status = "matched"

    @gl.public.write
    def cancel_pot(self, pot_id: str) -> None:
        # Proposer-only, only before a counterparty has matched.
        pot = self._get_pot(pot_id)
        if pot.status != "open":
            raise gl.vm.UserError("Only an unmatched pot can be cancelled")
        if gl.message.sender_address != pot.proposer:
            raise gl.vm.UserError("Only the proposer can cancel")
        pot.status = "cancelled"
        self._pay(pot.proposer, pot.stake)

    @gl.public.write
    def reclaim_unmatched(self, pot_id: str) -> None:
        # After the accept deadline with no counterparty, anyone may
        # trigger the proposer's refund (funds can only go to proposer).
        pot = self._get_pot(pot_id)
        if pot.status != "open":
            raise gl.vm.UserError("Pot is not awaiting a counterparty")
        if self._now() <= int(pot.accept_deadline):
            raise gl.vm.UserError("Accept deadline has not passed yet")
        pot.status = "cancelled"
        self._pay(pot.proposer, pot.stake)

    @gl.public.write
    def settle(self, pot_id: str, evidence_url: str) -> None:
        # Anyone may trigger settlement after the resolution time with an
        # evidence URL. Winner takes the whole pot; unresolved refunds.
        pot = self._get_pot(pot_id)
        if pot.status != "matched":
            raise gl.vm.UserError("Pot is not matched")
        if self._now() < int(pot.resolution_time):
            raise gl.vm.UserError("Resolution time has not arrived yet")
        if evidence_url == "":
            raise gl.vm.UserError("Evidence URL is required")

        outcome = self._judge(pot.question, pot.criteria, evidence_url)
        pot.outcome = outcome
        counterparty = Address(pot.counterparty)
        if outcome == "unresolved":
            pot.status = "refunded"
            self._pay(pot.proposer, pot.stake)
            self._pay(counterparty, pot.stake)
            return

        pot.status = "settled"
        if outcome == pot.proposer_side:
            pot.winner = pot.proposer.as_hex
            self._pay(pot.proposer, u256(int(pot.stake) * 2))
        else:
            pot.winner = pot.counterparty
            self._pay(counterparty, u256(int(pot.stake) * 2))

    @gl.public.write
    def claim(self) -> None:
        sender = gl.message.sender_address
        key = sender.as_hex
        amount = self.claimable.get(key, 0)
        if amount <= 0:
            raise gl.vm.UserError("Nothing to claim")
        self.claimable[key] = 0
        gl.get_contract_at(sender).emit_transfer(value=u256(int(amount)))

    # -- views --------------------------------------------------------------

    @gl.public.view
    def get_pot(self, pot_id: str) -> dict:
        pot = self._get_pot(pot_id)
        return {
            "id": pot.id,
            "proposer": pot.proposer.as_hex,
            "counterparty": pot.counterparty,
            "question": pot.question,
            "criteria": pot.criteria,
            "proposer_side": pot.proposer_side,
            "stake": int(pot.stake),
            "accept_deadline": int(pot.accept_deadline),
            "resolution_time": int(pot.resolution_time),
            "status": pot.status,
            "outcome": pot.outcome,
            "winner": pot.winner,
        }

    @gl.public.view
    def get_claimable(self, account: str) -> int:
        return int(self.claimable.get(Address(account).as_hex, 0))

    @gl.public.view
    def get_pot_count(self) -> int:
        return int(self.pot_count)

    @gl.public.view
    def get_contract_balance(self) -> int:
        return int(self.balance)
