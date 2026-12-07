"""The record store (spec section 9): writing, archiving, destroying, forging, contesting, and decay."""
import pytest

from world_game.records import add_record, archive, base_survival, decay, destroy, forge, monument
from world_game.validation import check_record
from world_game.actions import RecordAction
from helpers import CFG, make_state


def test_a_record_starts_at_the_survival_its_provenance_gives():
    state, record = add_record(make_state([("worker", 1.0)]), CFG, author=0, subject="rule:cap", provenance="official")
    assert record.survival == pytest.approx(CFG.record_survival_official)
    assert record.status == "open"
    assert base_survival(CFG, "forged") == CFG.record_survival_forged


def test_archiving_raises_survival_preserves_the_record_and_costs_the_archivist_wealth():
    state, record = add_record(make_state([("worker", 10.0)]), CFG, author=0, subject="x", provenance="public")
    state, events = archive(state, CFG, record.id, actor=0)
    stored = state.records[0]
    assert stored.status == "preserved" and stored.archived
    assert stored.survival == pytest.approx(min(1.0, record.survival + CFG.record_archive_gain))
    assert state.players[0].wealth == pytest.approx(10.0 - CFG.record_archive_cost)
    assert state.spending == pytest.approx(CFG.record_archive_cost)
    assert events[0]["kind"] == "record_archived"


def test_destroying_lowers_survival_and_a_record_pushed_below_the_line_is_lost():
    state, record = add_record(make_state([("worker", 10.0)]), CFG, author=0, subject="x", provenance="monument")
    state, _ = destroy(state, CFG, record.id, actor=0)
    assert state.records[0].status == "destroyed"
    assert state.records[0].survival == pytest.approx(max(0.0, CFG.record_survival_monument - CFG.record_destroy_loss))
    state, _ = destroy(state, CFG, record.id, actor=0)
    assert state.records[0].status == "lost"


def test_decay_loses_records_slowly_and_archived_records_decay_more_slowly():
    state, plain = add_record(make_state([("worker", 10.0)]), CFG, author=0, subject="a", provenance="public")
    state, kept = add_record(state, CFG, author=0, subject="b", provenance="public")
    state, _ = archive(state, CFG, kept.id, actor=0)
    before = {r.id: r.survival for r in state.records}
    state, events = decay(state, CFG)
    after = {r.id: r.survival for r in state.records}
    assert before[plain.id] - after[plain.id] == pytest.approx(CFG.record_decay)
    assert before[kept.id] - after[kept.id] == pytest.approx(CFG.record_decay * CFG.record_archived_decay_factor)
    assert events == []


def test_a_record_decays_to_lost_and_is_reported():
    state, record = add_record(make_state([("worker", 1.0)]), CFG, author=0, subject="x", provenance="forged")
    rounds = 0
    events = []
    while state.records[0].status != "lost":
        state, events = decay(state, CFG)
        rounds += 1
        assert rounds < 1000
    assert any(e["kind"] == "record_lost" for e in events)


def test_forging_a_record_contests_the_genuine_monuments_on_the_same_subject():
    state = make_state([("worker", 10.0), ("worker", 10.0)])
    state, _ = monument(state, CFG, actor=1, text="we built the sea wall")
    genuine_id = state.records[0].id
    state, _ = forge(state, CFG, actor=0, target=1, text="we did not build the sea wall")
    statuses = {r.id: r.status for r in state.records}
    assert statuses[genuine_id] == "contested"
    forged = state.records[-1]
    assert forged.forged and forged.status == "contested" and forged.author == 1


def test_a_lost_record_cannot_be_archived_or_destroyed():
    state, record = add_record(make_state([("worker", 10.0)]), CFG, author=0, subject="x", provenance="forged")
    state = state.__class__(**{**state.__dict__, "records": (state.records[0].__class__(**{**state.records[0].__dict__, "status": "lost"}),)})
    assert "not in the store" in check_record(0, RecordAction(kind="archive", target=record.id), state, CFG)
    assert "not in the store" in check_record(0, RecordAction(kind="destroy", target=record.id), state, CFG)


def test_forging_needs_a_living_target_and_the_wealth_for_it():
    state = make_state([("worker", 0.0), ("worker", 10.0)])
    assert "not enough wealth" in check_record(0, RecordAction(kind="forge", target=1, text="x"), state, CFG)
    state = make_state([("worker", 10.0), ("worker", 10.0)])
    assert check_record(0, RecordAction(kind="forge", target=1, text="x"), state, CFG) is None
