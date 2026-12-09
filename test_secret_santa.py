import base64
import json
import random

import pytest

from secret_santa import (
    PARTICIPANTS,
    RESTRICTED_GROUP,
    GitHubStateStore,
    create_assignments,
    is_valid_assignment,
    load_state,
    new_state,
    record_existing_draw,
    reveal_draw,
    save_state,
)


def test_generated_assignments_are_valid_and_unique():
    assignments = create_assignments(random.Random(42))

    assert set(assignments) == set(PARTICIPANTS)
    assert len(set(assignments.values())) == len(PARTICIPANTS)
    assert is_valid_assignment(assignments)


def test_restricted_group_members_are_not_paired_together():
    for seed in range(100):
        assignments = create_assignments(random.Random(seed))
        for giver in RESTRICTED_GROUP:
            assert assignments[giver] not in RESTRICTED_GROUP


def test_locked_assignments_are_preserved_and_valid():
    locked = {"Pedro": "Thiago", "Sydney": "Ken"}

    assignments = create_assignments(random.Random(7), locked=locked)

    assert is_valid_assignment(assignments)
    assert {name: assignments[name] for name in locked} == locked


def test_record_existing_draw_locks_pair_and_removes_giver_from_bank():
    state = new_state()

    record_existing_draw(state, "Pedro", "Thiago")

    assert state["assignments"]["Pedro"] == "Thiago"
    assert "Pedro" in state["revealed"]
    assert is_valid_assignment(state["assignments"])


def test_existing_draw_cannot_reuse_recipient_or_break_rules():
    state = new_state()
    record_existing_draw(state, "Pedro", "Thiago")

    with pytest.raises(ValueError):
        record_existing_draw(state, "Sydney", "Thiago")
    with pytest.raises(ValueError):
        record_existing_draw(state, "Selena", "Amelia")
    with pytest.raises(ValueError):
        record_existing_draw(state, "Ken", "Ken")


def test_revealed_draw_is_locked_before_later_existing_draws():
    state = new_state()
    recipient = reveal_draw(state, "Pedro")

    record_existing_draw(state, "Ken", "Maria")

    assert state["assignments"]["Pedro"] == recipient
    assert "Pedro" in state["revealed"]
    assert "Ken" in state["revealed"]
    assert is_valid_assignment(state["assignments"])


def test_load_state_adds_wishlists_to_existing_draw(tmp_path):
    state_path = tmp_path / "assignments.json"
    save_state(
        {"assignments": create_assignments(random.Random(1)), "revealed": []},
        state_path,
    )

    state = load_state(state_path)

    assert state["wishlists"] == {}


def test_empty_github_state_shape_is_replaced_with_a_valid_draw(tmp_path):
    state_path = tmp_path / "assignments.json"
    save_state({"assignments": {}, "revealed": [], "wishlists": {}}, state_path)

    state = load_state(state_path)

    assert is_valid_assignment(state["assignments"])
    assert state["revealed"] == []
    assert state["wishlists"] == {}


def test_github_store_decodes_and_encodes_state_without_network():
    expected = new_state()
    store = GitHubStateStore("Fischetti22/secret-santa-data", "not-a-real-token")
    requests: list[tuple[str, dict[str, object] | None]] = []

    def fake_request(method: str, payload: dict[str, object] | None = None) -> dict:
        requests.append((method, payload))
        if method == "GET":
            content = base64.b64encode(json.dumps(expected).encode()).decode()
            return {"sha": "old-sha", "content": content}
        return {"content": {"sha": "new-sha"}}

    store._request = fake_request  # type: ignore[method-assign]

    assert store.load() == expected
    store.save(expected)

    assert requests[0] == ("GET", None)
    assert requests[1][0] == "PUT"
    assert requests[1][1]["sha"] == "old-sha"
    assert store._sha == "new-sha"
