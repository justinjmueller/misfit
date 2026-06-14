"""Data model for per-run metadata used by the whitelist."""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["RunMetadata"]


@dataclass(frozen=True, slots=True)
class RunMetadata:
    """Run-level metadata needed to decide whether a run is whitelisted.

    Parameters
    ----------
    run : int
        DAQ run number.
    start : int or None
        Run start time as a Unix timestamp in seconds, or ``None`` if unknown.
    end : int or None
        Run end time as a Unix timestamp in seconds, or ``None`` if unknown.
    config_name : str or None
        DAQ configuration name (used to identify physics and test runs), or
        ``None`` if unknown.
    components : dict of str to int, optional
        Mapping from DAQ component name (for example ``"tpc"``, ``"pmt"``,
        ``"crt"``) to the number of components present. Defaults to empty.
    voltages : dict of str to float, optional
        Mapping from voltage channel name to its mean value over the run.
        Defaults to empty.
    """

    run: int
    start: int | None
    end: int | None
    config_name: str | None
    components: dict[str, int] = field(default_factory=dict)
    voltages: dict[str, float] = field(default_factory=dict)

    @property
    def duration_s(self) -> float | None:
        """Return the run duration in seconds, or ``None`` if it is unknown.

        Returns
        -------
        float or None
            ``end - start`` when both timestamps are present, otherwise ``None``.
        """
        if self.start is None or self.end is None:
            return None
        return float(self.end - self.start)
