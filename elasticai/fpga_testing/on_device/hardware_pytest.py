"""pytest fixture for tests on a real board, the counterpart of cocotb_test_fixture of the simulation

Register it in the conftest.py of the project root with
`pytest_plugins = ["elasticai.fpga_testing.on_device.hardware_pytest"]`.

```python

def echo_bench(device, values):  # testbench: gets the InterfaceRunner and the data of the test
    ...


@pytest.mark.hardware
@pytest.mark.parametrize("values", [[1, 2, 3]])
def test_echo(hardware_test_fixture, values):
    hardware_test_fixture.build()
    hardware_test_fixture.run(echo_bench)
```

Board and design are set for all tests by overriding the fixture in a conftest.py (default: elasticAI.env6-mini):

```python
@pytest.fixture
def hardware_test_fixture(hardware_test_fixture):
    return hardware_test_fixture.set_board(Env6MiniBoard(), TargetsDevice.ENV6_MINI)
```

The bitstream is built with OssJobs, or with VivadoJobs (AMD FPGAs) with `pytest --hw-jobs=vivado`
or `hardware_test_fixture.set_jobs("vivado")`.
"""

import re
from collections.abc import Callable, Generator
from pathlib import Path
from shutil import copyfile, copytree, rmtree
from typing import Any, Self

import pytest

from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing.copy_design import (
    TargetsDevice,
    TargetsSkeleton,
    _copy_folder,
    _copy_template,
    _get_template_path,
)
from elasticai.fpga_testing.runner import InterfaceRunner
from elasticai.fpga_testing.verilog_hash import (
    calculate_verilog_hash,
    read_skeleton_id,
    update_skeleton_ids,
)

from .bitstream import BITSTREAM_JOBS, build_bitstream
from .board import Env6MiniBoard, HardwareBoard
from .skeleton import add_skeleton_to_design, find_skeleton


class HardwareTestFixture:
    """Creates a design from a Verilog template or an own folder and builds it (build), flashes it and runs a testbench (run)

    The testbench is a function `bench(device, **data)`. `device` is the opened InterfaceRunner of the board, `data`
    are the parameters of `pytest.mark.parametrize` and the values of `write()`.

    The board compares the content of its flash with the bitstream and the ID of each skeleton before the testbench starts,
    so a test never runs on an old bitstream. Without a board the test is skipped by build(). Each design (design_id: hash of its Verilog files) is only built once.
    """

    def __init__(
        self,
        artifact_dir: Path,
        board: HardwareBoard | None = None,
        data: dict[str, Any] | None = None,
        builder: Callable[..., Path] = build_bitstream,
        cache: dict[tuple, Path] | None = None,
        jobs: str = "oss",
    ) -> None:
        """:param artifact_dir:  Folder of this test for the design, the bitstream and the logs
        :param board:         Board of the test [Default: Env6MiniBoard]
        :param data:          Data which is given to the testbench
        :param builder:       Function which builds the bitstream (see build_bitstream)
        :param cache:         Bitstreams which have already been built, to build each design once
        :param jobs:          Job manager which builds the bitstream: "oss" or "vivado"
        """
        self.board = board if board is not None else Env6MiniBoard()
        self._artifact_dir = Path(artifact_dir)
        self._data = dict(data or {})
        self._builder = builder
        self._cache = cache if cache is not None else {}
        self._design: TargetsDevice | Path = TargetsDevice.ENV6_MINI
        self._srcs: list[Path] = []
        self._parameters: list[tuple[str, str, int]] = []
        self._skeletons: list[tuple[Path, dict[str, int], list[Path]]] = []
        self._bitstream: Path | None = None
        self._design_id: int | None = None
        self._skeleton_ids: dict[int, int] = {}
        self.set_jobs(jobs)

    @property
    def artifact_dir(self) -> Path:
        return self._artifact_dir

    @property
    def design_dir(self) -> Path:
        return self._artifact_dir / "designs"

    @property
    def result_dir(self) -> Path:
        """Folder build_hw/<module>/<test> of the project for measured data and figures, kept until the next run of this
        test. If the test fails, its design and bitstream are saved there as well"""
        path = _get_save_path(self._artifact_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def design_id(self) -> int:
        """ID of the created design
        :raises ValueError:  If the design is not created yet
        """
        if self._design_id is None:
            raise ValueError("No design created yet, call create_design() or run()")
        return self._design_id

    def set_board(self, board: HardwareBoard, design: TargetsDevice | str | Path | None = None) -> Self:
        """Choosing the board and, if given, also its design
        :param board:       Board of the test
        :param design:      Design for this board, see set_design() [Default: the design is not changed]
        """
        if design is not None:
            self.set_design(design)
        self.board = board
        self._bitstream = None
        return self

    def set_design(self, design: TargetsDevice | str | Path) -> Self:
        """Choosing the design, which has to fit to the FPGA and the pins of the board
        :param design:      Template of a board, e.g. TargetsDevice.ENV5 or "env5" [Default: ENV6_MINI]. A Path is
                            used as the folder of an own design with the module TOP_MODULE, test_dut.v and the constraints.
                            A relative one belongs to the project (get_path_to_project()), e.g. Path("designs")
        :raises ValueError: If the template is unknown or the folder has no test_dut.v
        """
        if isinstance(design, Path):
            design = get_path_to_project() / design
            if not (design / "test_dut.v").is_file():
                raise ValueError(f"{design} is not a design, it has no test_dut.v")
        else:
            design = TargetsDevice(design)  # raises ValueError for an unknown template
        self._design = design
        self._bitstream = None
        return self

    def set_jobs(self, jobs: str) -> Self:
        """Choosing the job manager which builds the bitstream: "oss" (OssJobs) or "vivado" (VivadoJobs)"""
        if jobs not in BITSTREAM_JOBS:
            raise ValueError(f"Unknown job manager '{jobs}', use one of {BITSTREAM_JOBS}")
        self._jobs = jobs
        self._bitstream = None
        return self

    @property
    def jobs(self) -> str:
        return self._jobs

    def add_srcs(self, *srcs: str | Path) -> Self:
        """Adding files to the design. After add_skeleton() they are saved in the folder of this skeleton, otherwise in
        "dut". A file with the name of a file of the design replaces it, e.g. test_dut.v"""
        target = self._skeletons[-1][2] if self._skeletons else self._srcs
        target.extend(Path(src) for src in srcs)
        self._bitstream = None
        return self

    def add_skeleton(
        self, kind: TargetsSkeleton | str | Path, parameters: dict[str, int] | None = None
    ) -> Self:
        """Adding a skeleton as further DUT: it is instantiated in test_dut.v and NUM_DUT is incremented there

        The DUTs get the slots behind the ones of the template (echo in slot 0) in the order of the calls, the first
        added one has slot 1. The skeletons of the template need their DUT module (marked with "JUST REPLACE HERE"),
        its Verilog files are added with add_srcs() afterwards. Each skeleton has its own folder with these files,
        named by its slot like the echo (00_echo), e.g. 01_mult. So update_skeleton_ids() works with this folder.
        :param kind:        Type of a skeleton of the template, e.g. TargetsSkeleton.MULT
                            or "mult". A Path is used as the file of an own skeleton, or as a folder with one skeleton
                            and all files which it needs, e.g. a generated design
        :param parameters:  Parameters of this instance (BITWIDTH_SYS and BITWIDTH_ADR are set automatically)
        :raises ValueError: If the type is unknown or the folder has not exactly one skeleton
        """
        srcs: list[Path] = []
        if isinstance(kind, Path) and kind.is_dir():
            kind, srcs = find_skeleton(kind)
        elif not isinstance(kind, Path):
            name = TargetsSkeleton(kind).value  # raises ValueError for an unknown type
            kind = _get_template_path() / "skeleton" / f"skeleton_{name}.v"
        self._skeletons.append((kind, dict(parameters or {}), srcs))
        self._bitstream = None
        return self

    def set_parameter(self, name: str, value: int, file: str = "top_module.v") -> Self:
        """Changing the default of a parameter in a file of the design before building it"""
        self._parameters.append((file, name, value))
        self._bitstream = None
        return self

    def write(self, data: dict[str, Any]) -> Self:
        """Adding data which is given to the testbench"""
        self._data.update(data)
        return self

    def create_design(self) -> Path:
        """Creating the design of set_design() with all changes of this test
        :return:    Folder of the design
        """
        self._bitstream = None
        rmtree(self.design_dir, ignore_errors=True)
        if isinstance(self._design, Path):
            _copy_folder(self._design, self.design_dir)
        else:
            _copy_template(self._design, self.design_dir)
        # Files with the name of a file of the design replace it, before the skeletons are added to test_dut.v
        existing = {file.name: file for file in self.design_dir.rglob("*") if file.is_file()}
        added = [*self._srcs, *(src for file, _, srcs in self._skeletons for src in (file, *srcs))]
        for src in added:
            if src.name in existing:
                copyfile(src, existing[src.name])
        self._add_files([src for src in self._srcs if src.name not in existing], "dut")
        slots = {}
        for file, parameters, srcs in self._skeletons:
            slot = add_skeleton_to_design(self.design_dir, file, parameters)
            slots[slot] = file.name
            folder = f"{slot:02d}_{file.stem.removeprefix('skeleton_')}"
            self._add_files([src for src in (file, *srcs) if src.name not in existing], folder)
        for file, name, value in self._parameters:
            _replace(
                self.design_dir / file,
                rf"(parameter\s+(?:integer\s+)?{re.escape(name)}\s*=\s*)[^,\n)]+",
                rf"\g<1>{value}",
            )
        update_skeleton_ids(self.design_dir)
        self._design_id = calculate_verilog_hash(self.design_dir)
        self._skeleton_ids = self._read_skeleton_ids(slots)
        return self.design_dir

    def _read_skeleton_ids(self, slots: dict[int, str]) -> dict[int, int]:
        """ID of the skeleton in each slot: folders with the number of their slot (00_echo) and the added skeletons"""
        files = {
            int(file.relative_to(self.design_dir).parts[0][:2]): file
            for file in self.design_dir.glob("[0-9][0-9]_*/**/*.*v")
            if read_skeleton_id(file) is not None
        }
        files |= {slot: next(self.design_dir.rglob(name)) for slot, name in slots.items()}
        ids = {slot: read_skeleton_id(file) for slot, file in sorted(files.items())}
        return {slot: dut_id for slot, dut_id in ids.items() if dut_id is not None}

    def _add_files(self, srcs: list[Path], folder: str) -> None:
        for src in srcs:
            # The same file for two skeletons is only added once, otherwise its module would be defined twice
            if any(src.read_bytes() == file.read_bytes() for file in self.design_dir.rglob(src.name)):
                continue
            (self.design_dir / folder).mkdir(exist_ok=True)
            copyfile(src, self.design_dir / folder / src.name)

    def build(self) -> Path:
        """Creating the design and building its bitstream (once per design and test session)
        :return:    Path to the bitstream
        """
        board = self.board
        try:
            board.check_connection()
        except ConnectionError as error:
            pytest.skip(str(error))
        self.create_design()
        # design_id covers the Verilog files, the other files (constraints) are part of the key by their content
        others = sorted(
            f for f in self.design_dir.rglob("*") if f.is_file() and f.suffix not in (".v", ".sv")
        )
        key = (
            self.jobs,
            self.design_id,
            board.device,
            board.package,
            board.freq,
            *(f.read_bytes() for f in others),
        )
        if key not in self._cache or not self._cache[key].is_file():
            self._cache[key] = self._builder(
                self.design_dir,
                self._artifact_dir / "build",
                device=board.device,
                package=board.package,
                freq=board.freq,
                jobs=self.jobs,
            )
        self._bitstream = self._cache[key]
        return self._bitstream

    def run(self, bench: Callable[..., Any]) -> Any:
        """Flashing the bitstream of build(), checking the IDs of the DUTs and running the testbench on the board
        :param bench:   Function bench(device, **data)
        :return:        Return value of the testbench
        :raises ValueError:    If there is no bitstream of the current design, call build() first
        :raises RuntimeError:  If the bitstream could not be written into the board or another design is running
        """
        if self._bitstream is None:
            raise ValueError("No bitstream of this design, call build() before run()")
        self.board.flash(self._bitstream)
        with self.board.connect() as device:
            self._check_skeleton_ids(device)
            return bench(device, **self._data)

    def _check_skeleton_ids(self, device: InterfaceRunner) -> None:
        for slot, expected in self._skeleton_ids.items():
            if (found := device.get_dut_config(slot).dut_id) != expected:
                raise RuntimeError(f"Slot {slot} has the ID 0x{found:016X} instead of 0x{expected:016X}")
        device.select_device_for_testing(0)  # as after the start of the FPGA

    def save(self, dest: Path) -> None:
        """Copying the design, the bitstream and the logs of this test, done automatically if the test fails"""
        for src, dst in (
            (self.artifact_dir, dest),
            (self._bitstream and self._bitstream.parent, dest / "build"),
        ):
            if src and src.is_dir():
                copytree(src, dst, symlinks=True, dirs_exist_ok=True)


def _replace(file: Path, pattern: str, value: str) -> None:
    text, count = re.subn(pattern, value, file.read_text())
    if not count:
        raise ValueError(f"Pattern {pattern} not found in {file}")
    file.write_text(text)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--hw-jobs",
        choices=BITSTREAM_JOBS,
        default="oss",
        help="Job manager which builds the bitstreams of the hardware tests",
    )


def _get_save_path(artifact_dir: Path) -> Path:
    return get_path_to_project("build_hw") / artifact_dir.parent.name / artifact_dir.name


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item: pytest.Item) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    """Copying the files of a failed hardware test out of the temporary folder into the project"""
    report = yield
    fixture = getattr(item, "funcargs", {}).get("hardware_test_fixture")
    if report.when == "call" and report.failed and isinstance(fixture, HardwareTestFixture):
        path = _get_save_path(fixture.artifact_dir)
        fixture.save(path)
        report.sections.append(("Files of the hardware test", str(path)))
    return report


@pytest.fixture(scope="session")
def hardware_bitstream_cache() -> dict[tuple, Path]:
    return {}


@pytest.fixture
def hardware_test_fixture(
    request: pytest.FixtureRequest,
    tmp_path_factory: pytest.TempPathFactory,
    hardware_bitstream_cache: dict[tuple, Path],
) -> HardwareTestFixture:
    """HardwareTestFixture of one test, its files are in a temporary folder. Only if the test fails, they are copied
    into build_hw/<module>/<test> of the project"""
    module = request.module.__name__.rsplit(".", maxsplit=1)[-1]
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", request.node.name).strip("_")
    artifact_dir = tmp_path_factory.getbasetemp() / "build_hw" / module / name
    for path in (artifact_dir, _get_save_path(artifact_dir)):  # files of an earlier run
        rmtree(path, ignore_errors=True)
    params = request.node.callspec.params if hasattr(request.node, "callspec") else {}
    return HardwareTestFixture(
        artifact_dir,
        data=params,
        cache=hardware_bitstream_cache,
        # The option is missing, if a test file and not the conftest.py has registered this plugin
        jobs=request.config.getoption("--hw-jobs", default="oss"),
    )
