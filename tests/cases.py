"""Test inputs of probes. A case writes one input file and states the value each probe must return on it.

The values follow from how the input is built (each case says how), never from running a probe. The cases
of a domain are in tests/<domain>/inputs.py; importing it adds them to CASES:

    @case(pixel_count=35, band_count=1)         # probe file name, with _ for -
    def nodata_255(directory: Path) -> Path:    # writes the input, returns the file to pass to the probe
        ...
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

FAILS = None
"""Expected value: the probe must fail on this input."""

Build = Callable[[Path], Path]


@dataclass(frozen=True, eq=False)
class Case:
    domain: str
    """The directory of the probes, e.g. eo."""
    name: str
    build: Build
    expected: dict[str, int | None]
    """Probe (file name without .cwl) -> value, or FAILS."""


CASES: list[Case] = []


def case(**expected: int | None) -> Callable[[Build], Build]:
    def register(build: Build) -> Build:
        domain = Path(inspect.getfile(build)).parent.name  # tests/<domain>/inputs.py
        name = build.__name__.replace("_", "-")
        CASES.append(Case(domain, name, build, {probe.replace("_", "-"): value for probe, value in expected.items()}))
        return build

    return register
