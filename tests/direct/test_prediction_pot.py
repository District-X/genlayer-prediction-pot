"""Direct-mode tests for PredictionPot.

Run: PYTHONPATH=. pytest tests/direct/ -v (requires genlayer-test).
Covers creation/funding, equal-stake matching, cancel/reclaim guards,
LLM settlement (mocked) for yes/no/unresolved, and access guards.
Balance movement to EOAs and multi-validator consensus are Studio
integration scope, as with the sibling escrow primitives.
"""

import json
import sys

import pytest

from tests.direct.conftest import to_hex

ONE_GEN = 10**18
ACCEPT = 4102444800          # 2100-01-01
RESOLUTION = 4102531200      # 2100-01-02
AFTER_RESOLUTION_ISO = "2100-01-03T00:00:00Z"
AFTER_ACCEPT_ISO = "2100-01-01T12:00:00Z"


def _warp(direct_vm, iso):
    direct_vm.warp(iso)
    gl = sys.modules.get("genlayer.gl")
    if gl is not None and hasattr(gl, "message_raw"):
        gl.message_raw["datetime"] = iso


def _create(direct_vm, contract, proposer, side="yes", stake=ONE_GEN):
    direct_vm.sender = proposer
    direct_vm.value = stake
    return contract.create_pot(
        "Will the release ship before March?",
        "Yes if the official changelog shows a stable release dated before 1 March.",
        side, stake, ACCEPT, RESOLUTION,
    )


def _accept(direct_vm, contract, counterparty, stake=ONE_GEN):
    direct_vm.sender = counterparty
    direct_vm.value = stake
    contract.accept_pot("pot_0")


def _mock_outcome(direct_vm, outcome):
    direct_vm.mock_web(r".*example\.com/changelog.*",
                       {"status": 200, "body": "Stable release shipped 12 February."})
    direct_vm.mock_llm(r".*Settle a yes/no prediction.*",
                       json.dumps({"outcome": outcome}))


def test_create_locks_stake(direct_vm, direct_deploy, direct_alice):
    c = direct_deploy("contracts/prediction_pot.py")
    pid = _create(direct_vm, c, direct_alice)
    assert pid == "pot_0"
    pot = c.get_pot(pid)
    assert pot["proposer"] == to_hex(direct_alice)
    assert pot["status"] == "open" and pot["stake"] == ONE_GEN
    assert c.get_pot_count() == 1


def test_create_value_mismatch_rejected(direct_vm, direct_deploy, direct_alice):
    c = direct_deploy("contracts/prediction_pot.py")
    direct_vm.sender = direct_alice
    direct_vm.value = ONE_GEN - 1
    with pytest.raises(Exception):
        c.create_pot("Q?", "Criteria", "yes", ONE_GEN, ACCEPT, RESOLUTION)


def test_create_bad_side_and_times_rejected(direct_vm, direct_deploy, direct_alice):
    c = direct_deploy("contracts/prediction_pot.py")
    direct_vm.sender = direct_alice
    direct_vm.value = ONE_GEN
    with pytest.raises(Exception):
        c.create_pot("Q?", "Criteria", "maybe", ONE_GEN, ACCEPT, RESOLUTION)
    with pytest.raises(Exception):
        c.create_pot("Q?", "Criteria", "yes", ONE_GEN, RESOLUTION, ACCEPT)


def test_accept_matches_equal_stake(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice)
    _accept(direct_vm, c, direct_bob)
    pot = c.get_pot("pot_0")
    assert pot["status"] == "matched"
    assert pot["counterparty"] == to_hex(direct_bob)


def test_accept_wrong_stake_and_self_rejected(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice)
    with pytest.raises(Exception):
        _accept(direct_vm, c, direct_bob, stake=ONE_GEN // 2)
    with pytest.raises(Exception):
        _accept(direct_vm, c, direct_alice)


def test_cancel_before_match_only_proposer(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice)
    direct_vm.sender = direct_bob
    with pytest.raises(Exception):
        c.cancel_pot("pot_0")
    direct_vm.sender = direct_alice
    c.cancel_pot("pot_0")
    assert c.get_pot("pot_0")["status"] == "cancelled"


def test_cancel_after_match_rejected(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice)
    _accept(direct_vm, c, direct_bob)
    direct_vm.sender = direct_alice
    with pytest.raises(Exception):
        c.cancel_pot("pot_0")


def test_reclaim_unmatched_after_deadline(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice)
    with pytest.raises(Exception):
        c.reclaim_unmatched("pot_0")
    _warp(direct_vm, AFTER_ACCEPT_ISO)
    direct_vm.sender = direct_bob  # anyone may trigger; refund goes to proposer
    c.reclaim_unmatched("pot_0")
    assert c.get_pot("pot_0")["status"] == "cancelled"


def test_settle_yes_proposer_wins(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice, side="yes")
    _accept(direct_vm, c, direct_bob)
    _mock_outcome(direct_vm, "yes")
    _warp(direct_vm, AFTER_RESOLUTION_ISO)
    c.settle("pot_0", "https://example.com/changelog")
    pot = c.get_pot("pot_0")
    assert pot["status"] == "settled" and pot["outcome"] == "yes"
    assert pot["winner"] == to_hex(direct_alice)


def test_settle_no_counterparty_wins(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice, side="yes")
    _accept(direct_vm, c, direct_bob)
    _mock_outcome(direct_vm, "no")
    _warp(direct_vm, AFTER_RESOLUTION_ISO)
    c.settle("pot_0", "https://example.com/changelog")
    pot = c.get_pot("pot_0")
    assert pot["status"] == "settled" and pot["winner"] == to_hex(direct_bob)


def test_settle_unresolved_refunds_both(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice, side="no")
    _accept(direct_vm, c, direct_bob)
    _mock_outcome(direct_vm, "unresolved")
    _warp(direct_vm, AFTER_RESOLUTION_ISO)
    c.settle("pot_0", "https://example.com/changelog")
    pot = c.get_pot("pot_0")
    assert pot["status"] == "refunded" and pot["winner"] == ""


def test_settle_too_early_and_unmatched_rejected(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice)
    _mock_outcome(direct_vm, "yes")
    with pytest.raises(Exception):
        c.settle("pot_0", "https://example.com/changelog")
    _accept(direct_vm, c, direct_bob)
    with pytest.raises(Exception):  # matched but resolution time not reached
        c.settle("pot_0", "https://example.com/changelog")


def test_double_settle_rejected(direct_vm, direct_deploy, direct_alice, direct_bob):
    c = direct_deploy("contracts/prediction_pot.py")
    _create(direct_vm, c, direct_alice)
    _accept(direct_vm, c, direct_bob)
    _mock_outcome(direct_vm, "yes")
    _warp(direct_vm, AFTER_RESOLUTION_ISO)
    c.settle("pot_0", "https://example.com/changelog")
    with pytest.raises(Exception):
        c.settle("pot_0", "https://example.com/changelog")


def test_unknown_pot_rejected(direct_vm, direct_deploy):
    c = direct_deploy("contracts/prediction_pot.py")
    with pytest.raises(Exception):
        c.get_pot("pot_99")
