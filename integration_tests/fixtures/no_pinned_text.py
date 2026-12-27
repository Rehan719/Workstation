"""The tree with the Owner's Qur'an text file not pinned (G184), for a guard of what the pages do on the publisher's kept copies:
their door, their cache and their terms. The pages' own reading of the pin is emptied; the register is not touched."""


def taken_away(monkeypatch):
    from agentic_core.religious_domain import passages, pinned_text
    row = {**((passages.register_rows() or {}).get(pinned_text.ROW) or {}), "dataset_pins": {}}
    monkeypatch.setattr(pinned_text, "_row", lambda: row)
    assert not pinned_text.pinned()
