# SPDX-License-Identifier: GPL-3.0-only
"""Cross-check one contemporaneous sample, not a launch or stability claim."""
from features.auto_rejoin import _identity_matches  # Evanovar RAM v2.7.5


def check_pair(expected_ids, identities, processes, presences, place, job=None):
    """IDs must come from verified game identities, never launch intentions.
    identities: {user_id: (pid, creation_time)}. Caller supplies a fresh snapshot.
    processes and presences use Evanovar's process and RobloxAPI return shapes.
    """
    if len(expected_ids) != 2 or len(set(expected_ids)) != 2:
        return "ACCOUNTS"
    if any(type(uid) is not int or uid <= 0 for uid in expected_ids):
        return "ACCOUNTS"
    if type(place) is not int or place <= 0:
        return "PLACE"
    seen = set()
    for uid in expected_ids:
        identity = identities.get(uid)
        if not identity or not _identity_matches(identity, processes):
            return "PROCESS"
        if identity[0] in seen:
            return "SHARED_PID"
        seen.add(identity[0])
        record = presences.get(uid) or {}
        if record.get("user_id") != uid or record.get("in_game") is not True:
            return "PRESENCE"
        if place not in (record.get("place_id"), record.get("root_place_id")):
            return "PLACE"
        if job and record.get("game_id") != job:
            return "SERVER"
    return "CONSISTENT_SAMPLE"

