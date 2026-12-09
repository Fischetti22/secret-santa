"""Constrained Secret Santa matching and durable state storage."""

from __future__ import annotations

import base64
import json
import os
import random
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen

PARTICIPANTS = (
    "Pedro",
    "Sydney",
    "Selena",
    "Amelia",
    "Thiago",
    "Alitza",
    "Maura",
    "Ken",
    "Yuta",
    "Matheus",
    "Rosie",
    "Alessandro",
    "Samantha",
    "Marina",
    "Anayah",
    "Maria",
)
RESTRICTED_GROUP = frozenset({"Pedro", "Sydney", "Selena", "Amelia"})
STATE_FILE = Path(__file__).with_name("assignments.json")
GITHUB_STATE_FILE = "state.json"


def is_valid_assignment(assignments: dict[str, str]) -> bool:
    """Return whether assignments obey every Secret Santa rule."""
    if set(assignments) != set(PARTICIPANTS):
        return False
    if set(assignments.values()) != set(PARTICIPANTS):
        return False
    return all(
        giver != recipient
        and not ({giver, recipient} <= RESTRICTED_GROUP)
        for giver, recipient in assignments.items()
    )


def is_valid_partial_assignment(assignments: dict[str, str]) -> bool:
    """Return whether incomplete assignments obey every pairing rule."""
    if not set(assignments) <= set(PARTICIPANTS):
        return False
    if not set(assignments.values()) <= set(PARTICIPANTS):
        return False
    if len(set(assignments.values())) != len(assignments):
        return False
    return all(
        giver != recipient
        and not ({giver, recipient} <= RESTRICTED_GROUP)
        for giver, recipient in assignments.items()
    )


def create_assignments(
    rng: random.Random | None = None, locked: dict[str, str] | None = None
) -> dict[str, str]:
    """Create a random valid assignment, preserving any locked pairs."""
    rng = rng or random.SystemRandom()
    locked = locked or {}
    if not is_valid_partial_assignment(locked):
        raise ValueError("Locked assignments do not obey Secret Santa rules.")

    givers = [name for name in PARTICIPANTS if name not in locked]
    recipients = [name for name in PARTICIPANTS if name not in locked.values()]

    for _ in range(10_000):
        rng.shuffle(recipients)
        assignments = {**locked, **dict(zip(givers, recipients, strict=True))}
        if is_valid_assignment(assignments):
            return assignments

    raise RuntimeError("Could not create a valid Secret Santa assignment.")


def new_state() -> dict[str, object]:
    """Create a new draw with no revealed names or wishlist items."""
    return {"assignments": create_assignments(), "revealed": [], "wishlists": {}}


def normalize_state(state: dict[str, object]) -> dict[str, object]:
    """Migrate valid saved state to the current shape or start a new draw."""
    assignments = state.get("assignments", {})
    if not isinstance(assignments, dict) or not is_valid_assignment(assignments):
        return new_state()

    revealed = state.get("revealed", [])
    if not isinstance(revealed, list) or not set(revealed) <= set(PARTICIPANTS):
        revealed = []

    wishlists = state.get("wishlists", {})
    if not isinstance(wishlists, dict):
        wishlists = {}

    return {
        "assignments": assignments,
        "revealed": list(dict.fromkeys(revealed)),
        "wishlists": wishlists,
    }


def recorded_assignments(state: dict[str, object]) -> dict[str, str]:
    """Return the locked pairs for people who have already drawn."""
    assignments = state["assignments"]
    revealed = state["revealed"]
    assert isinstance(assignments, dict)
    assert isinstance(revealed, list)
    return {name: assignments[name] for name in revealed}

def reveal_draw(state: dict[str, object], giver: str) -> str:
    """Lock and return a participant's generated recipient."""
    assignments = state["assignments"]
    revealed = state["revealed"]
    assert isinstance(assignments, dict)
    assert isinstance(revealed, list)
    if giver in revealed:
        raise ValueError(f"{giver} has already received a Secret Santa.")

    state["revealed"] = [*revealed, giver]
    return assignments[giver]


def record_existing_draw(
    state: dict[str, object], giver: str, recipient: str
) -> dict[str, object]:
    """Record an existing draw and regenerate only the remaining pairings."""
    locked = recorded_assignments(state)
    if giver in locked:
        raise ValueError(f"{giver} has already received a Secret Santa.")

    locked[giver] = recipient
    if not is_valid_partial_assignment(locked):
        raise ValueError(
            "That pairing violates the Secret Santa rules or is already taken."
        )

    try:
        state["assignments"] = create_assignments(locked=locked)
    except RuntimeError as error:
        raise ValueError(
            "That pairing leaves no valid assignments for the remaining family members."
        ) from error
    state["revealed"] = [*state["revealed"], giver]
    return state


class StateStorageError(RuntimeError):
    """Raised when durable Secret Santa state cannot be loaded or saved."""


class StateConflictError(StateStorageError):
    """Raised when somebody else saves the GitHub state first."""


class LocalStateStore:
    """Store state in a local JSON file for local development."""

    def __init__(self, path: Path):
        self.path = path

    def load(self) -> dict[str, object] | None:
        if not self.path.exists():
            return None
        with self.path.open(encoding="utf-8") as state_file:
            return json.load(state_file)

    def save(self, state: dict[str, object]) -> None:
        temporary_path = self.path.with_suffix(".tmp")
        with temporary_path.open("w", encoding="utf-8") as state_file:
            json.dump(state, state_file, indent=2)
        temporary_path.replace(self.path)


class GitHubStateStore:
    """Store state in a private repository through GitHub's Contents API."""

    def __init__(
        self, repository: str, token: str, path: str = GITHUB_STATE_FILE
    ) -> None:
        self.repository = repository
        self.token = token
        self.path = path
        self._sha: str | None = None

    @property
    def url(self) -> str:
        return f"https://api.github.com/repos/{self.repository}/contents/{self.path}"

    def _request(self, method: str, payload: dict[str, object] | None = None) -> dict:
        data = json.dumps(payload).encode() if payload is not None else None
        request = Request(
            self.url,
            data=data,
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urlopen(request, timeout=15) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 404 and method == "GET":
                return {}
            if error.code in {409, 422}:
                raise StateConflictError(
                    "Someone else updated the Secret Santa list. Please try again."
                ) from error
            raise StateStorageError(
                "Could not reach the private Secret Santa data repository."
            ) from error

    def load(self) -> dict[str, object] | None:
        response = self._request("GET")
        if not response:
            self._sha = None
            return None
        self._sha = response["sha"]
        return json.loads(base64.b64decode(response["content"]).decode())

    def save(self, state: dict[str, object]) -> None:
        payload: dict[str, object] = {
            "message": "Update Secret Santa state",
            "content": base64.b64encode(json.dumps(state, indent=2).encode()).decode(),
        }
        if self._sha:
            payload["sha"] = self._sha
        response = self._request("PUT", payload)
        self._sha = response["content"]["sha"]


def get_state_store(path: Path = STATE_FILE) -> LocalStateStore | GitHubStateStore:
    """Use GitHub when its secrets are configured, otherwise use local storage."""
    token = os.environ.get("GITHUB_TOKEN")
    repository = os.environ.get("GITHUB_REPOSITORY")
    if token and repository:
        return GitHubStateStore(repository, token)
    return LocalStateStore(path)


def load_state(path: Path = STATE_FILE) -> dict[str, object]:
    """Load persisted state, creating a valid draw when state is absent or invalid."""
    store = get_state_store(path)
    raw_state = store.load()
    if raw_state is None:
        state = new_state()
        store.save(state)
        return state

    state = normalize_state(raw_state)
    if state != raw_state:
        store.save(state)
    return state


def save_state(state: dict[str, object], path: Path = STATE_FILE) -> None:
    """Persist state using the configured durable store."""
    get_state_store(path).save(state)


def update_state(
    update: Callable[[dict[str, object]], None], path: Path = STATE_FILE
) -> dict[str, object]:
    """Apply an update to the latest state, retrying once after a write conflict."""
    for attempt in range(2):
        store = get_state_store(path)
        raw_state = store.load()
        state = new_state() if raw_state is None else normalize_state(raw_state)
        update(state)
        try:
            store.save(state)
            return state
        except StateConflictError:
            if attempt:
                raise
    raise AssertionError("State updates should either return or raise.")
