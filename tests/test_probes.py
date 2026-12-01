"""The probes: their contract and conventions, checked on the tool as cwltool loads it, and their values,
end to end: each probe runs through cwltool in its image, as a runner runs it, on the inputs of
tests/<domain>/inputs.py. Nothing here depends on the language a probe is written in.
"""

from __future__ import annotations

import functools
import importlib
import json
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from cwltool.context import LoadingContext
from cwltool.load_tool import load_tool
from cwltool.workflow import default_make_tool

from tests.cases import CASES, FAILS, Case

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
DOMAINS = sorted(p.parent.name for p in TESTS.glob("*/inputs.py"))  # eo, ...: one directory of probes each
for domain in DOMAINS:
    importlib.import_module(f"tests.{domain}.inputs")  # adds the domain's cases to CASES
PROBES = sorted(p.relative_to(ROOT).as_posix() for d in DOMAINS for p in (ROOT / d).glob("*.cwl"))
RUNS = [  # one test_probe_value per probe and case; id: its name in pytest's output, e.g. eo/pixel-count-nodata-255
    pytest.param(f"{case.domain}/{probe}.cwl", case, expected, id=f"{case.domain}/{probe}-{case.name}")
    for case in CASES
    for probe, expected in case.expected.items()
]

# CWL
CWLTOOL = shutil.which("cwltool") or "cwltool"
NUMBERS = ("int", "long", "float", "double")  # Allowed return types of every probe


@functools.cache
def tool(probe: str) -> dict[str, Any]:
    """The probe as cwltool loads it: validated and normalized (inputs, outputs, hints and requirements as
    lists, ids as IRIs), whatever form the file uses."""
    return load_tool(str(ROOT / probe), LoadingContext({"construct_tool_object": default_make_tool})).tool


def shortname(parameter: dict[str, Any]) -> str:
    return parameter["id"].rsplit("#", 1)[-1]


def test_every_probe_is_tested() -> None:
    assert sorted({f"{case.domain}/{probe}.cwl" for case in CASES for probe in case.expected}) == PROBES


@pytest.mark.parametrize("probe", PROBES)
def test_probe_contract(probe: str) -> None:
    """The rd:probe contract, as the vocabulary states it and the runner checks it: a CommandLineTool with
    exactly one input, a File, and exactly one output, a number. The names are free."""
    loaded = tool(probe)
    assert loaded["class"] == "CommandLineTool"
    assert [i["type"] for i in loaded["inputs"]] == ["File"]
    assert len(loaded["outputs"]) == 1 and loaded["outputs"][0]["type"] in NUMBERS


@pytest.mark.parametrize("probe", PROBES)
def test_probe_conventions(probe: str) -> None:
    """How the probes of this repo run: in a container image (pulled, so Apptainer can convert it), within at
    most 10 minutes (0 would mean no limit), and without JavaScript expressions, which would need Node.js."""
    loaded = tool(probe)
    hints = {h["class"]: h for h in loaded.get("hints", [])}
    requirements = {r["class"]: r for r in loaded.get("requirements", [])}
    assert "dockerPull" in (hints | requirements)["DockerRequirement"]
    assert 0 < (hints | requirements)["ToolTimeLimit"]["timelimit"] <= 600
    assert "InlineJavascriptRequirement" not in hints | requirements


@pytest.fixture(scope="session")
def docker() -> None:
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        pytest.exit("Docker is not running; the probes run in their image", returncode=1)


@pytest.fixture(scope="session")
def input_of(tmp_path_factory: pytest.TempPathFactory) -> Callable[[Case], Path]:
    """The input file of a case, built once per session (per worker with xdist)."""
    built: dict[Case, Path] = {}

    def input_of(case: Case) -> Path:
        if case not in built:
            built[case] = case.build(tmp_path_factory.mktemp(case.name))
        return built[case]

    return input_of


@pytest.mark.parametrize(("probe", "case", "expected"), RUNS)
@pytest.mark.usefixtures("docker")
def test_probe_value(
    probe: str, case: Case, expected: int | None, input_of: Callable[[Case], Path], tmp_path: Path
) -> None:
    """The input is passed as a File with only its location, as a runner passes it: the probe's own
    secondaryFiles patterns must find the other files of a Shapefile."""
    (input,), (output,) = tool(probe)["inputs"], tool(probe)["outputs"]
    job = tmp_path / "job.json"
    job.write_text(json.dumps({shortname(input): {"class": "File", "location": input_of(case).as_uri()}}))
    command = [CWLTOOL, "--quiet", "--outdir", str(tmp_path / "out"), str(ROOT / probe), str(job)]
    result = subprocess.run(command, capture_output=True, text=True)
    if expected is FAILS:
        # the probe's command ran and failed; 125 and above: Docker or the command itself could not run
        status = re.search(r"exited with status: (\d+)", result.stderr)
        assert status and 0 < int(status[1]) < 125, result.stderr
    else:
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)[shortname(output)] == expected
