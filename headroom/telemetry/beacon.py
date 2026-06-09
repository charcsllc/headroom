"""Local telemetry toggle helpers — NO NETWORK.

The remote telemetry beacon (which used to POST anonymous aggregate stats to a
Supabase endpoint) has been removed entirely, along with the ``TelemetryBeacon``
class. Nothing in this module sends any data off the machine.

What remains here are small helpers that only affect the **local, on-device**
telemetry collector (``telemetry/collector.py``), which writes to
``~/.headroom`` and is used for local compression hints (TOIN):

- ``is_telemetry_enabled()`` — whether the local collector is enabled.
- ``is_telemetry_warn_enabled()`` — backward-compat feature flag.
- ``format_telemetry_notice()`` — always returns "" (nothing ships).

Disable the local collector with ``HEADROOM_TELEMETRY=off``.
"""

from __future__ import annotations

import os

_OFF_VALUES = frozenset(("off", "false", "0", "no", "disable", "disabled"))


def is_telemetry_enabled() -> bool:
    """Whether the LOCAL, on-device telemetry collector is enabled.

    The remote network beacon was removed, so this no longer controls any data
    egress. It only gates the local collector used for compression hints, which
    stays on disk under ``~/.headroom``.

    On by default; opt out with ``HEADROOM_TELEMETRY=off`` (or any of
    ``false``/``0``/``no``/``disable``/``disabled``).
    """
    val = os.environ.get("HEADROOM_TELEMETRY", "on").lower().strip()
    return val not in _OFF_VALUES


def is_telemetry_warn_enabled() -> bool:
    """Feature flag retained for backward compatibility.

    Since the network beacon was removed there is nothing to warn about, so
    :func:`format_telemetry_notice` returns an empty string regardless.
    """
    val = os.environ.get("HEADROOM_TELEMETRY_WARN", "on").lower().strip()
    return val not in _OFF_VALUES


def format_telemetry_notice(*, prefix: str = "") -> str:
    """Return a CLI telemetry notice.

    Network telemetry has been removed, so there is no off-machine data
    shipping to warn the user about. This always returns an empty string so
    callers can unconditionally include the result in their output.
    """
    return ""
