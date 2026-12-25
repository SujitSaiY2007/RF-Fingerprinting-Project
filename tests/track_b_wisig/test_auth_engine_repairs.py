"""Regression tests for the faults found in the 25 Dec 2026 audit."""

import numpy as np

from src.authentication.auth_engine import (
    IntegratedAuthEngine, PersistentDeviceProfile, hash_log_entry, verify_audit_chain,
)
from src.authentication.community_graph import WitnessReport

MODE = "community_gated_integrated"
RNG = np.random.default_rng(0)


def profile():
    return PersistentDeviceProfile("D", "T", np.zeros(16), np.ones(16))


def reports(n, conf=0.9, gateway=None):
    return [WitnessReport(gateway or f"G{i}", "D", 1.0, "T", conf, -50.0, 20.0) for i in range(n)]


def step(engine, prof, seq, reps):
    return engine.evaluate_transaction(prof, RNG.normal(size=16), reps, seq, 1.0, MODE)["decision"]


def test_rejected_packet_does_not_lock_out_the_device():
    engine, prof = IntegratedAuthEngine(), profile()
    assert step(engine, prof, 10**9, reports(3, conf=0.1)) == "REJECT_DISCARD"
    assert [step(engine, prof, s, reports(3)) for s in (1, 2, 3)] == ["AUTHORIZED_COMMIT"] * 3


def test_old_sequence_number_and_exact_copy_are_rejected_after_acceptance():
    engine, prof = IntegratedAuthEngine(), profile()
    x = RNG.normal(size=16)
    assert engine.evaluate_transaction(prof, x, reports(3), 5, 1.0, MODE)["decision"] == "AUTHORIZED_COMMIT"
    assert engine.evaluate_transaction(prof, x, reports(3), 6, 1.0, MODE)["reason_code"] == "REPLAY_DETECTED"
    assert engine.evaluate_transaction(prof, x + 1, reports(3), 5, 1.0, MODE)["reason_code"] == "REPLAY_DETECTED"


def test_one_gateway_cannot_vote_twice():
    engine, prof = IntegratedAuthEngine(), profile()
    assert step(engine, prof, 1, reports(2, gateway="G0")) == "QUARANTINE_HOLD"
    assert step(engine, prof, 2, reports(2) + reports(1, gateway="G0")) == "QUARANTINE_HOLD"
    assert step(engine, prof, 3, reports(2)) == "AUTHORIZED_COMMIT"


def test_audit_check_finds_deleted_edited_reordered_and_truncated_entries():
    engine, prof = IntegratedAuthEngine(), profile()
    for s in range(1, 31):
        step(engine, prof, s, reports(3))
    log = [dict(e) for e in engine.audit_log]
    assert verify_audit_chain(log, engine.prev_log_hash)
    assert not verify_audit_chain(log[:5] + log[12:])
    edited = [dict(e) for e in log]
    edited[4]["decision"] = "REJECT_DISCARD"
    edited[4]["entry_hash"] = hash_log_entry(edited[4])
    assert not verify_audit_chain(edited)
    assert not verify_audit_chain([log[1], log[0]] + log[2:])
    assert verify_audit_chain(log[:20])  # a cut tail needs the stored head
    assert not verify_audit_chain(log[:20], engine.prev_log_hash)
