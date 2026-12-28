import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing.copy_design import TargetsDevice, TargetsSkeleton
from elasticai.fpga_testing.on_device.bitstream import build_bitstream
from elasticai.fpga_testing.on_device.board import Env6MiniBoard
from elasticai.fpga_testing.on_device.hardware_pytest import HardwareTestFixture
from elasticai.fpga_testing.verilog_hash import update_skeleton_ids


@pytest.fixture
def folder(request: pytest.FixtureRequest) -> Path:
    name = re.sub(r"\W+", "_", request.node.name)
    path = get_path_to_project(f"temp_test/hardware/{name}")
    path.mkdir(parents=True, exist_ok=True)
    return path


class FakeBoard(Env6MiniBoard):
    """Board without hardware, dut_ids are the IDs of its slots"""

    def __init__(self, dut_ids: dict[int, int] | None = None) -> None:
        super().__init__()
        self.calls: list[str] = []
        self.dut_ids = dut_ids

    def check_connection(self) -> None:
        pass

    def flash(self, bitstream: Path) -> None:
        self.calls.append("flash")

    @contextmanager
    def connect(self):
        self.calls.append("connect")
        yield SimpleNamespace(
            get_dut_config=lambda slot: SimpleNamespace(dut_id=self.dut_ids[slot]),
            select_device_for_testing=lambda slot: None,
        )
        self.calls.append("close")


class FakeBuilder:
    def __init__(self) -> None:
        self.num_builds = 0

    def __call__(self, design_dir: Path, build_dir: Path, **kwargs) -> Path:
        self.num_builds += 1
        build_dir.mkdir(parents=True, exist_ok=True)
        (build_dir / "TOP_MODULE.bin").write_bytes(b"bits")
        return build_dir / "TOP_MODULE.bin"


def test_design_contains_its_constraints(folder: Path) -> None:
    design = HardwareTestFixture(folder).create_design()
    assert (design / "io.pcf").is_file()


@pytest.mark.parametrize(
    "name, constraints, middleware",
    [
        (TargetsDevice.ENV6_MINI, "io.pcf", "spi_slave_wclk.v"),
        (TargetsDevice.ENV5, "io.xdc", "spi_slave_wclk.v"),
        (TargetsDevice.ARTY7, "io.xdc", "uart_com.v"),
    ],
)
def test_design_of_template(folder: Path, name: TargetsDevice, constraints: str, middleware: str) -> None:
    design = HardwareTestFixture(folder).set_design(name).create_design()
    for file in (constraints, middleware, "top_module.v", "test_dut.v", "00_echo/skeleton_echo.v"):
        assert (design / file).is_file()


def test_own_design_folder_is_copied(folder: Path) -> None:
    own = HardwareTestFixture(folder / "own").set_design("env5").create_design()
    (own / "extra.v").write_text("module EXTRA(); endmodule\n")
    text = (own / "test_dut.v").read_text()
    design = HardwareTestFixture(folder / "test").set_design(own).create_design()
    assert (design / "extra.v").is_file() and (design / "io.xdc").is_file()
    assert (own / "test_dut.v").read_text() == text  # the original stays as it is


def test_relative_design_belongs_to_the_project(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (folder / "pyproject.toml").write_text("")
    HardwareTestFixture(folder).create_design()  # creates the folder "designs"
    monkeypatch.chdir(folder)
    fixture = HardwareTestFixture(folder / "test").set_design(Path("designs"))
    assert (fixture.create_design() / "test_dut.v").is_file()


def test_set_board_with_design(folder: Path) -> None:
    board = FakeBoard()
    fixture = HardwareTestFixture(folder).set_board(board, TargetsDevice.ENV5)
    assert fixture.board is board
    assert (fixture.create_design() / "io.xdc").is_file()
    # Without design it stays as it is
    assert (fixture.set_board(FakeBoard()).create_design() / "io.xdc").is_file()


def test_unknown_design(folder: Path) -> None:
    fixture = HardwareTestFixture(folder)
    with pytest.raises(ValueError, match="TargetsDevice"):
        fixture.set_design("env7")
    with pytest.raises(ValueError, match="no test_dut.v"):
        fixture.set_design(folder)


def test_design_id_depends_only_on_the_design(folder: Path) -> None:
    first = HardwareTestFixture(folder / "a")
    second = HardwareTestFixture(folder / "b")
    changed = HardwareTestFixture(folder / "c").set_parameter("TEST_ENV_ADR_WIDTH", 7)
    for fixture in (first, second, changed):
        fixture.create_design()
    assert first.design_id == second.design_id
    assert first.design_id != changed.design_id
    assert "TEST_ENV_ADR_WIDTH = 7," in (changed.design_dir / "top_module.v").read_text()


def test_design_id_before_creation(folder: Path) -> None:
    with pytest.raises(ValueError):
        _ = HardwareTestFixture(folder).design_id


def test_unknown_parameter(folder: Path) -> None:
    with pytest.raises(ValueError):
        HardwareTestFixture(folder).set_parameter("NOT_THERE", 1).create_design()


def test_own_test_dut_and_sources(folder: Path) -> None:
    template = HardwareTestFixture(folder / "template").create_design()
    test_dut = template / "test_dut.v"
    test_dut.write_text("// own\n" + test_dut.read_text().replace("DUT_00", "MY_DUT"))
    source = folder / "my_module.v"
    source.write_text("module MY_MODULE(); endmodule\n")

    fixture = HardwareTestFixture(folder / "own").set_design(template).add_srcs(source)
    design = fixture.create_design()
    assert "MY_DUT" in (design / "test_dut.v").read_text()
    assert (design / "dut" / "my_module.v").is_file()


def test_bitstream_is_built_once_per_design(folder: Path) -> None:
    builder, cache = FakeBuilder(), dict()
    for name in ("a", "b"):
        HardwareTestFixture(folder / name, FakeBoard(), builder=builder, cache=cache).build()
    assert builder.num_builds == 1
    HardwareTestFixture(folder / "c", FakeBoard(), builder=builder, cache=cache).set_parameter(
        "TEST_ENV_ADR_WIDTH", 7
    ).build()
    assert builder.num_builds == 2


def test_run_gives_device_and_data_to_the_bench(folder: Path) -> None:
    fixture = HardwareTestFixture(folder, data={"a": 1}, builder=FakeBuilder())
    board = FakeBoard()
    fixture.set_board(board).write({"b": 2}).build()
    board.dut_ids = fixture._skeleton_ids
    result = fixture.run(lambda device, a, b: a + b)
    assert result == 3
    assert board.calls == ["flash", "connect", "close"]


def test_run_checks_the_ids_of_all_slots(folder: Path) -> None:
    board = FakeBoard()
    fixture = HardwareTestFixture(folder / "test", board, builder=FakeBuilder())
    fixture.add_skeleton(write_skeleton(folder)).build()
    ids = fixture._skeleton_ids
    assert list(ids) == [0, 1] and all(ids.values())
    board.dut_ids = ids
    fixture.run(lambda device: None)
    board.dut_ids = ids | {1: 5}
    with pytest.raises(RuntimeError, match="Slot 1 has the ID 0x0000000000000005"):
        fixture.run(lambda device: None)


def test_build_skips_without_board(folder: Path) -> None:
    class MissingBoard(FakeBoard):
        def check_connection(self) -> None:
            raise ConnectionError("not connected")

    builder = FakeBuilder()
    with pytest.raises(pytest.skip.Exception, match="not connected"):
        HardwareTestFixture(folder, MissingBoard(), builder=builder).build()
    assert builder.num_builds == 0


@pytest.mark.parametrize("package", [False, True])
def test_env6mini_is_missing(monkeypatch: pytest.MonkeyPatch, package: bool) -> None:
    serial = SimpleNamespace(InterfaceSerial=SimpleNamespace(is_device_available=lambda host: False))
    name = "api._basics.interfaces.interface_serial"
    for parent in ("api", "api._basics", "api._basics.interfaces"):
        monkeypatch.setitem(sys.modules, parent, SimpleNamespace(__path__=[]))
    monkeypatch.setitem(sys.modules, name, serial if package else None)
    with pytest.raises(ConnectionError, match="connected with USB" if package else "not installed"):
        Env6MiniBoard().check_connection()


def test_result_dir_belongs_to_the_test(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (folder / "pyproject.toml").write_text("")
    monkeypatch.chdir(folder)
    path = HardwareTestFixture(folder / "tmp" / "my_test" / "test_a").result_dir
    assert path.is_dir() and path.parts[-3:] == ("build_hw", "my_test", "test_a")


def test_run_does_not_build(folder: Path) -> None:
    builder = FakeBuilder()
    fixture = HardwareTestFixture(folder, board=FakeBoard(), builder=builder)
    with pytest.raises(ValueError, match="call build"):
        fixture.run(lambda device: None)
    assert builder.num_builds == 0
    assert fixture.board.calls == []


def test_change_after_build_needs_a_new_build(folder: Path) -> None:
    fixture = HardwareTestFixture(folder, board=FakeBoard(), builder=FakeBuilder())
    fixture.build()
    fixture.set_parameter("TEST_ENV_ADR_WIDTH", 7)
    with pytest.raises(ValueError, match="call build"):
        fixture.run(lambda device: None)


@pytest.mark.parametrize("failed", [False, True])
def test_files_are_only_saved_if_the_test_fails(folder: Path, failed: bool) -> None:
    (folder / "pyproject.toml").write_text("")
    (folder / "design_test.py").write_text(
        'pytest_plugins = ["elasticai.fpga_testing.on_device.hardware_pytest"]\n\n\n'
        "def test_design(hardware_test_fixture):\n"
        "    hardware_test_fixture.create_design()\n"
        f"    assert not {failed}\n"
    )
    saved = folder / "build_hw" / "design_test" / "test_design"
    saved.mkdir(parents=True)
    (saved / "old.txt").touch()  # of an earlier run
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "design_test.py", "-p", "no:cacheprovider"],
        cwd=folder,
        capture_output=True,
        text=True,
    )
    assert result.returncode == failed, result.stdout
    assert (saved / "designs" / "test_dut.v").is_file() == failed
    assert (str(saved) in result.stdout) == failed
    assert not (saved / "old.txt").exists()


def test_saved_files_contain_the_bitstream_of_another_test(folder: Path) -> None:
    cache: dict[tuple, Path] = {}
    HardwareTestFixture(folder / "a", FakeBoard(), builder=FakeBuilder(), cache=cache).build()
    second = HardwareTestFixture(folder / "b", FakeBoard(), builder=FakeBuilder(), cache=cache)
    second.build()
    second.save(folder / "saved")
    assert (folder / "saved" / "build" / "TOP_MODULE.bin").is_file()
    assert (folder / "saved" / "designs" / "test_dut.v").is_file()


@pytest.mark.parametrize("value", [5])
def test_fixture_takes_the_parameters(hardware_test_fixture, value: int) -> None:
    assert hardware_test_fixture._data == {"value": value}
    assert hardware_test_fixture.artifact_dir.name == "test_fixture_takes_the_parameters_5"
    assert hardware_test_fixture.artifact_dir.parent.name == "hardware_pytest_test"


def make_flash_class(checks: list[bool], calls: list[str]):
    class FakeFlash:
        def __init__(self, vendor: str, host: str) -> None:
            assert vendor == "lattice"

        def do_reset(self):
            calls.append("reset")

        def check_bitstream_from_flash(self, path, start_page):
            calls.append("check")
            return checks.pop(0)

        def write_bitstream_into_flash(self, path2bitstream, start_page, do_check):
            calls.append("write")

        def fpga_set_program_state(self, state):
            calls.append(f"program {state}")

        def close(self):
            calls.append("close")

    return FakeFlash


@pytest.mark.parametrize(
    "checks, expected",
    [
        ([True], ["reset", "check", "program False", "close"]),
        ([False, True], ["reset", "check", "write", "check", "close"]),
    ],
)
def test_env6mini_flash(checks: list[bool], expected: list[str]) -> None:
    calls: list[str] = []
    Env6MiniBoard(flash_class=make_flash_class(checks, calls)).flash(Path("design.bin"))
    assert calls == expected


def test_env6mini_flash_fails(folder: Path) -> None:
    calls: list[str] = []
    with pytest.raises(RuntimeError):
        Env6MiniBoard(flash_class=make_flash_class([False, False], calls)).flash(Path("design.bin"))
    assert calls[-1] == "close"


def test_env6mini_connect(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("elasticai.fpga_testing.interface_handler.sleep", lambda _: None)
    calls: list[str] = []

    class FakeDevice:
        is_active = False

        def __init__(self, host: str) -> None:
            calls.append(host)

        def __getattr__(self, name: str):
            return lambda *args: calls.append(name)

    with Env6MiniBoard(host="port", device_class=FakeDevice).connect() as device:
        assert device._protocol.num_bytes == 3
    assert calls == [
        "port",
        "fpga_set_power_state",
        "fpga_do_program_reset",
        "fpga_do_logic_reset",
        "open",
        "close",
    ]


def fake_jobs(monkeypatch: pytest.MonkeyPatch, status: str, start_code: int = 0) -> list[str]:
    calls: list[str] = []

    class FakeJobs:
        def __init__(self, jobs_dir: Path) -> None:
            pass

        def start(self, restart: bool):
            return SimpleNamespace(wait=lambda: start_code)

        def submit(self, name, source, top, **kwargs):
            calls.append(f"submit {top} {kwargs['device']}")

        def job_status(self, name):
            return status

        def fetch(self, name, destination):
            calls.append("fetch")

        def stop(self):
            calls.append("stop")

    monkeypatch.setitem(sys.modules, "fpga_build_tools", SimpleNamespace(OssJobs=FakeJobs))
    return calls


def test_build_bitstream(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_jobs(monkeypatch, "done")
    bitstream = build_bitstream(folder, folder / "build", "UP5K", "sg48", 25.0)
    assert bitstream == folder / "build" / "TOP_MODULE.bin"
    assert calls == ["submit TOP_MODULE UP5K", "fetch", "stop"]


def test_build_bitstream_fails(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_jobs(monkeypatch, "failed with exit code 2")
    with pytest.raises(RuntimeError, match="failed with exit code 2"):
        build_bitstream(folder, folder / "build", "UP5K", "sg48", 25.0)
    assert calls[-1] == "stop"


def test_build_bitstream_without_tools(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_jobs(monkeypatch, "done", start_code=1)
    with pytest.raises(RuntimeError, match="OSS CAD Suite"):
        build_bitstream(folder, folder / "build", "UP5K", "sg48", 25.0)


def fake_vivado(monkeypatch: pytest.MonkeyPatch, status: str) -> list[str]:
    calls: list[str] = []

    class FakeJobs:
        def start(self):
            return SimpleNamespace(wait=lambda: 0)

        def submit(self, name, source, top, **kwargs):
            calls.append(f"submit {top} {kwargs['part']} {kwargs['mode']} {kwargs['period']}")

        def job_status(self, name):
            return status

        def fetch(self, name, destination):
            calls.append("fetch")

        def clear(self, name):
            assert name.startswith("hw_")
            calls.append("clear")

    monkeypatch.setitem(sys.modules, "fpga_build_tools", SimpleNamespace(VivadoJobs=FakeJobs))
    return calls


def test_build_bitstream_with_vivado(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_vivado(monkeypatch, "done")
    part = "xc7s15ftgb196-2"
    bitstream = build_bitstream(folder, folder / "build", "AMD", part, 100.0, jobs="vivado")
    assert bitstream == folder / "build" / "TOP_MODULE.bit"
    # no stop(): the queue of Vivado is shared with other projects
    assert calls == [f"submit TOP_MODULE {part} full 10.0", "fetch", "clear"]


def test_failed_vivado_job_is_kept(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_vivado(monkeypatch, "failed with exit code 1")
    with pytest.raises(RuntimeError, match="failed with exit code 1"):
        build_bitstream(folder, folder / "build", "AMD", "xc7s15ftgb196-2", 100.0, jobs="vivado")
    assert calls[-1] == "fetch"


@pytest.mark.parametrize(
    "device, jobs, message", [("UP5K", "vivado", "only for AMD"), ("UP5K", "quartus", "Unknown")]
)
def test_build_bitstream_rejects_jobs(folder: Path, device: str, jobs: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        build_bitstream(folder, folder / "build", device, "sg48", 25.0, jobs=jobs)


def test_jobs_are_given_to_the_builder(folder: Path) -> None:
    used: list[str] = []
    builder, cache = FakeBuilder(), dict()

    def record(*args, **kwargs) -> Path:
        used.append(kwargs["jobs"])
        return builder(*args, **kwargs)

    HardwareTestFixture(folder / "a", FakeBoard(), builder=record, cache=cache).build()
    HardwareTestFixture(folder / "b", FakeBoard(), builder=record, cache=cache).set_jobs("vivado").build()
    assert used == ["oss", "vivado"]


def test_fixture_takes_the_jobs_of_the_command_line(
    hardware_test_fixture, request: pytest.FixtureRequest
) -> None:
    assert hardware_test_fixture.jobs == request.config.getoption("--hw-jobs")


def test_unknown_jobs(folder: Path) -> None:
    with pytest.raises(ValueError, match="Unknown job manager"):
        HardwareTestFixture(folder, jobs="quartus")


SKELETON = """
module SKELETON_INVERT#(
    parameter integer BITWIDTH_SYS = 16,
    parameter integer OFFSET = 0
)(
    input wire CLK_SYS,   // comment, with (brackets)
    input wire RSTN,
    input wire EN,
    input wire TRGG_START_CALC,
    input wire [BITWIDTH_SYS-1:0] DATA_IN,
    output wire [BITWIDTH_SYS-1:0] DATA_OUT,
    output wire [37:0] DATA_HEAD,
    output wire [63:0] DATA_ID,
    output wire BUSY,
    output wire MOD_RDY,
    output wire DOWNSTREAM_READY
);
    assign DATA_HEAD = {4'd4, 12'd1, 12'd1, BITWIDTH_SYS[4:0], BITWIDTH_SYS[4:0]};
    localparam [63:0] SKELETON_ID = 64'h0000_0000_0000_0000;
    assign DATA_ID = SKELETON_ID;
    assign DATA_OUT = ~DATA_IN + OFFSET;
    assign BUSY = 1'd0;
    assign DOWNSTREAM_READY = EN;
    assign MOD_RDY = 1'd1;
endmodule
"""


def write_skeleton(folder: Path, text: str = SKELETON) -> Path:
    file = folder / "skeleton_invert.v"
    file.write_text(text)
    return file


def test_add_skeleton(folder: Path) -> None:
    skeleton = write_skeleton(folder)
    fixture = HardwareTestFixture(folder / "design")
    design = fixture.add_skeleton(skeleton).add_skeleton(skeleton, {"OFFSET": 1}).create_design()
    test_dut = (design / "test_dut.v").read_text()

    template = get_path_to_project("elasticai/fpga_testing/template/env6_mini")
    assert "localparam integer NUM_DUT = 3;" in test_dut
    # NUM_DUT is only known in test_dut.v
    for file in ("top_module.v", "io.pcf"):
        assert (design / file).read_text() == (template / file).read_text()
        assert "NUM_DUT" not in (design / file).read_text()
    for slot in (1, 2):
        assert f") DUT_{slot:02d} (" in test_dut
        assert f".EN(SEL == 'd{slot})" in test_dut
        assert f".DATA_OUT(dout[{slot}])" in test_dut
    assert ".BITWIDTH_SYS(BITWIDTH_DATA)" in test_dut
    assert ".OFFSET(1)" in test_dut
    assert test_dut.rstrip().endswith("endmodule")
    # The skeleton got an ID
    assert (
        "SKELETON_ID = 64'h0000_0000_0000_0000"
        not in next(design.glob("01_*")).joinpath(skeleton.name).read_text()
    )


def test_add_skeleton_of_the_template_is_not_duplicated(folder: Path) -> None:
    echo = get_path_to_project("elasticai/fpga_testing/template/common/00_echo/skeleton_echo.v")
    design = HardwareTestFixture(folder).add_skeleton(echo).create_design()
    assert len(list(design.rglob("skeleton_echo.v"))) == 1


@pytest.mark.parametrize(
    "old, new, message",
    [
        ("input wire EN,", "input wire EN, input wire OTHER,", "does not provide"),
        ("output wire [63:0] DATA_ID,", "", "no ports"),
        ("module", "modul", "No module"),
    ],
)
def test_add_unsuitable_skeleton(folder: Path, old: str, new: str, message: str) -> None:
    skeleton = write_skeleton(folder, SKELETON.replace(old, new, 1))
    with pytest.raises(ValueError, match=message):
        HardwareTestFixture(folder / "design").add_skeleton(skeleton).create_design()


def test_add_skeleton_with_unknown_parameter(folder: Path) -> None:
    fixture = HardwareTestFixture(folder / "design").add_skeleton(write_skeleton(folder), {"NOPE": 1})
    with pytest.raises(ValueError, match="no parameters"):
        fixture.create_design()


@pytest.mark.parametrize("kind", list(TargetsSkeleton))
def test_add_skeleton_by_type(folder: Path, kind: TargetsSkeleton) -> None:
    design = HardwareTestFixture(folder).add_skeleton(kind).create_design()
    assert (design / f"01_{kind.value}" / f"skeleton_{kind.value}.v").is_file()
    assert ") DUT_01 (" in (design / "test_dut.v").read_text()


def test_each_skeleton_has_a_folder_with_its_files(folder: Path) -> None:
    for name in ("other", "mult_signed", "mac", "shared"):
        (folder / f"{name}.v").write_text(f"module {name.upper()}(); endmodule\n")
    test_dut = HardwareTestFixture(folder / "template").create_design() / "test_dut.v"
    test_dut.write_text("// own\n" + test_dut.read_text())

    fixture = HardwareTestFixture(folder / "test").add_srcs(folder / "other.v")
    fixture.add_skeleton("mult").add_srcs(folder / "mult_signed.v", folder / "shared.v")
    fixture.add_skeleton("mac").add_srcs(folder / "mac.v", folder / "shared.v", test_dut)
    design = fixture.create_design()
    files = {
        path.name: sorted(file.name for file in path.iterdir())
        for path in design.iterdir()
        if path.is_dir()
    }
    assert files == {
        "00_echo": ["skeleton_echo.v"],
        "dut": ["other.v"],
        "01_mult": ["mult_signed.v", "shared.v", "skeleton_mult.v"],
        "02_mac": ["mac.v", "skeleton_mac.v"],  # shared.v is already part of the design
    }
    # test_dut.v is replaced before the skeletons are added
    text = (design / "test_dut.v").read_text()
    assert text.startswith("// own") and "NUM_DUT = 3;" in text and ") DUT_02 (" in text


def test_add_folder_with_a_generated_design(folder: Path) -> None:
    generated = folder / "generated"
    (generated / "sub").mkdir(parents=True, exist_ok=True)
    skeleton = write_skeleton(generated)
    (generated / "sub" / "filter.v").write_text("module FILTER(); endmodule\n")
    (generated / "sub" / "coeff.mem").write_text("00\n")
    (generated / "info.txt").touch()
    design = HardwareTestFixture(folder / "test").add_skeleton(generated).create_design()
    files = sorted(file.name for file in (design / "01_invert").iterdir())
    assert files == ["coeff.mem", "filter.v", "skeleton_invert.v"]

    skeleton.unlink()
    with pytest.raises(ValueError, match="exactly one skeleton"):
        HardwareTestFixture(folder / "test").add_skeleton(generated)


def test_id_of_the_folder_is_the_one_of_the_design(folder: Path) -> None:
    module = folder / "mult_signed.v"
    ids = []
    for code in ("assign a = 1;", "assign a = 0;"):
        module.write_text(f"module MULT_SIGNED(); wire a; {code} endmodule\n")
        design = (
            HardwareTestFixture(folder / "test").add_skeleton("mult").add_srcs(module).create_design()
        )
        written = (design / "01_mult" / "skeleton_mult.v").read_text()
        [dut_id] = update_skeleton_ids(design / "01_mult").values()
        assert f"64'h{dut_id:016X}" in written
        ids.append(dut_id)
    assert ids[0] != ids[1]


def test_add_skeleton_by_name_of_the_type(folder: Path) -> None:
    design = HardwareTestFixture(folder).add_skeleton("mult").create_design()
    assert "SKELETON_MULT#(" in (design / "test_dut.v").read_text()


def test_add_skeleton_of_unknown_type(folder: Path) -> None:
    with pytest.raises(ValueError, match="wrong"):
        HardwareTestFixture(folder).add_skeleton("wrong")


def test_add_skeleton_to_an_old_test_dut(folder: Path) -> None:
    old = HardwareTestFixture(folder / "template").create_design()
    test_dut = old / "test_dut.v"
    test_dut.write_text(test_dut.read_text().replace("start_dut", "START_FLAG"))
    fixture = HardwareTestFixture(folder / "design").set_design(old).add_skeleton(write_skeleton(folder))
    with pytest.raises(ValueError, match="start_dut"):
        fixture.create_design()
