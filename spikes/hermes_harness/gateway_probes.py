"""Read-only observation of the real inbound authorization verdict, in the disposable runner only."""

from __future__ import annotations

from typing import Any


def observe_authorization(runner: Any) -> list[dict[str, Any]]:
    """Wrap the actual gate without substituting its decision or doing a separate auth lookup.

    A record exists only when inbound dispatch reaches this gate. In particular a hook skip
    cannot manufacture a denial record. No installed Hermes source is modified.
    """
    original = runner._is_user_authorized_for_source
    calls: list[dict[str, Any]] = []

    def observed(source: Any) -> bool:
        allowed = original(source)
        calls.append(
            {
                "point": "GatewayRunner._is_user_authorized_for_source",
                "identity": {
                    "platform": source.platform.value,
                    "user_id": source.user_id,
                    "chat_type": source.chat_type,
                },
                "allowed": allowed,
            }
        )
        return allowed

    runner._is_user_authorized_for_source = observed
    return calls
