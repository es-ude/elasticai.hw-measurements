"""Adding a skeleton as further DUT to the test environment of a design (test_dut.v)"""

import re
from pathlib import Path

from elasticai.fpga_testing.verilog_hash import VERILOG_SUFFIXES, read_skeleton_id

# Files of a folder with a DUT
_SUFFIXES = (*VERILOG_SUFFIXES, ".vh", ".svh", ".mem", ".hex")

# Highest number of DUTs, the header of the design has 6 bits for it
MAX_NUM_DUT = 63

# Signals of TEST_ENVIRONMENT which are connected to the ports of a skeleton, {slot} is the number of the DUT
_PORTS = {
    "CLK_SYS": "CLK",
    "RSTN": "RSTN",
    "EN": "SEL == 'd{slot}",
    "TRGG_START_CALC": "start_dut",
    "RnW": "RnW",
    "ADR": "ADR",
    "DATA_IN": "DATA_IN",
    "DATA_OUT": "dout[{slot}]",
    "DATA_HEAD": "head_array[{slot}]",
    "DATA_ID": "id_array[{slot}]",
    "BUSY": "busy[{slot}]",
    "MOD_RDY": "mod_rdy[{slot}]",
    "DOWNSTREAM_READY": "rdy_filt[{slot}]",
}
_OUTPUTS = ("DATA_OUT", "DATA_HEAD", "DATA_ID", "BUSY", "MOD_RDY", "DOWNSTREAM_READY")
# Parameters of a skeleton which follow the test environment
_PARAMETERS = {"BITWIDTH_SYS": "BITWIDTH_DATA", "BITWIDTH_ADR": "BITWIDTH_ADR"}

_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
_MODULE = re.compile(r"\bmodule\s+(\w+)\s*(?:#\s*\((.*?)\)\s*)?\((.*?)\)\s*;", re.DOTALL)
_NUM_DUT = re.compile(r"((?:localparam|parameter)\s+(?:integer\s+)?NUM_DUT\s*=\s*)(\d+)")
_TEST_ENVIRONMENT = re.compile(r"\bmodule\s+TEST_ENVIRONMENT\b.*?(?P<end>\bendmodule\b)", re.DOTALL)
_UNUSED_SLOTS = re.compile(r"(for\s*\(\s*idx_dut\s*=\s*'d)\d+")


def add_skeleton_to_design(
    design_dir: Path, skeleton: Path, parameters: dict[str, int] | None = None
) -> int:
    """Adding an instance of a skeleton to the test environment of a design

    The instance is added to test_dut.v in the next slot and NUM_DUT is incremented there. The skeleton file itself
    is not copied, it has to be part of the design folder.
    :param design_dir:  Folder of the design with test_dut.v
    :param skeleton:    Verilog file of the skeleton
    :param parameters:  Parameters of this instance, further ones keep their default. BITWIDTH_SYS and
                        BITWIDTH_ADR are taken from the test environment
    :return:            Slot of the new DUT, used for select_device_for_testing()
    :raises ValueError: If the skeleton or the design does not fit
    """
    module, names, ports = _read_header(skeleton)
    if unknown := [port for port in ports if port not in _PORTS]:
        raise ValueError(f"{module} has ports which TEST_ENVIRONMENT does not provide: {unknown}")
    if missing := [port for port in _OUTPUTS if port not in ports]:
        raise ValueError(f"{module} is not a skeleton, it has no ports {missing}")
    parameters = dict(parameters or {})
    if unknown := [name for name in parameters if name not in names]:
        raise ValueError(f"{module} has no parameters {unknown}")

    dut_file = design_dir / "test_dut.v"
    test_dut = dut_file.read_text()
    if not (found := _NUM_DUT.search(test_dut)):
        raise ValueError(f"NUM_DUT not found in {dut_file}")
    if missing := [
        name for name in ("start_dut", "busy", "mod_rdy") if not re.search(rf"\b{name}\b", test_dut)
    ]:
        raise ValueError(f"{dut_file} is older than the skeleton interface, it has no signals {missing}")
    slot = int(found[2])
    if slot >= MAX_NUM_DUT:
        raise ValueError(f"A design has at most {MAX_NUM_DUT} DUTs")
    if f"dout[{slot}]" in test_dut:
        raise ValueError(f"Slot {slot} is already used in {dut_file}, check its NUM_DUT")

    values = {name: signal for name, signal in _PARAMETERS.items() if name in names} | parameters
    head = f"{module}#(\n{_connections(values)}\n    )" if values else module
    wires = {port: _PORTS[port].format(slot=slot) for port in ports}
    instance = f"    {head} DUT_{slot:02d} (\n{_connections(wires)}\n    );\n\n"

    if not (environment := _TEST_ENVIRONMENT.search(test_dut)):
        raise ValueError(f"Module TEST_ENVIRONMENT not found in {dut_file}")
    end = environment.start("end")
    test_dut = test_dut[:end] + instance + test_dut[end:]
    # A loop which ties the unused slots to constants (own test_dut.v) has to start behind the new DUT
    test_dut = _UNUSED_SLOTS.sub(rf"\g<1>{slot + 1}", test_dut)
    dut_file.write_text(_NUM_DUT.sub(rf"\g<1>{slot + 1}", test_dut))
    return slot


def find_skeleton(folder: Path) -> tuple[Path, list[Path]]:
    """Finding the skeleton in a folder with a complete DUT, e.g. a generated design
    :param folder:      Folder with the Verilog and memory files, also in subfolders
    :return:            File of the skeleton (with `localparam [63:0] SKELETON_ID`) and all other files
    :raises ValueError: If the folder has not exactly one skeleton
    """
    files = sorted(file for file in folder.rglob("*") if file.suffix in _SUFFIXES)
    skeletons = [file for file in files if read_skeleton_id(file) is not None]
    if len(skeletons) != 1:
        raise ValueError(
            f"{folder} needs exactly one skeleton, found: {[file.name for file in skeletons]}"
        )
    return skeletons[0], [file for file in files if file != skeletons[0]]


def _connections(values: dict[str, object]) -> str:
    return ",\n".join(f"        .{name}({value})" for name, value in values.items())


def _read_header(file: Path) -> tuple[str, list[str], list[str]]:
    """Name, parameters and ports of the first module of a file"""
    if not (found := _MODULE.search(_COMMENT.sub(" ", file.read_text()))):
        raise ValueError(f"No module found in {file}")
    module, parameters, ports = found.groups()
    names = re.findall(r"(\w+)\s*=", parameters or "")
    return module, names, [words[-1] for port in ports.split(",") if (words := re.findall(r"\w+", port))]
