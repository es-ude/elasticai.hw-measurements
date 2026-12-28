# Framework for Hardware Characterization
Python API and Verilog templates for testing FPGA designs: create a design for a board, simulate it, build the bitstream
and test it on the device. It is part of the elasticAI ecosystem for deploying deep learning on heterogeneous platforms
(MCU + FPGA/ASIC).

## Table of contents
- [Installation](#installation)
- [Supported boards](#supported-boards)
- [Quick start](#quick-start)
- [Creating a design](#creating-a-design)
- [Building the bitstream](#building-the-bitstream)
- [Simulating the design](#simulating-the-design)
- [Testing on the device](#testing-on-the-device)
  - [Host files of the boards](#host-files-of-the-boards)
  - [Running the test cases](#running-the-test-cases)
  - [Adding a test case](#adding-a-test-case)
  - [Hardware tests with pytest](#hardware-tests-with-pytest)
- [Skeletons](#skeletons)
  - [Available types](#available-types)
  - [Interface of a skeleton](#interface-of-a-skeleton)
  - [ID of a skeleton](#id-of-a-skeleton)
- [Operating a DUT](#operating-a-dut)
- [Protocol](#protocol)
- [Integrating your own device](#integrating-your-own-device)
- [Tests of this repository](#tests-of-this-repository)

## Installation
Install the package from GitHub, see the [main README](../../README.md#using-the-package-release-in-other-repos). The tools for building the bitstreams are provided by `devenv shell` (see `fpga.nix`), which checks if they are installed:
- Lattice and CologneChip: OSS CAD Suite, installed with the command `download_oss_cad`
- AMD: openXC7, installed by Nix

The simulation needs Icarus Verilog (`iverilog`), the host file of the Arty A7 the extra `instruments` (`pyserial`).

## Supported boards

| Board | Name (`TargetsDevice`) | `DEVICE` / `PACKAGE` | Interface | Host file |
|-------|------------------------|----------------------|-----------|-----------|
| [Digilent Arty A7](https://digilent.com/reference/programmable-logic/arty-a7/start) | `ARTY7` | `AMD` / `xc7a100tcsg324-1` | UART | `arty7_device.py` |
| [elasticAI.env5](https://github.com/es-ude/elastic-ai.hardware/tree/master/v5/revision_2) | `ENV5` | `AMD` / `xc7s50ftgb196-1` | SPI of the MCU | `env5_device.py` |
| [elasticAI.env6-mini](https://github.com/es-ude/elastic-ai.hardware/tree/master/v6) | `ENV6_MINI` | `UP5K` / `sg48` | SPI of the MCU | `env6_mini_device.py` |

The build scripts also support the CologneChip GateMate A1 (`CCGM1A1`), there is no design for it.

## Quick start
```python
from elasticai.fpga_testing import copy_oss_cad_scripts
from elasticai.fpga_testing.copy_design import TargetsDevice, copy_design_files

copy_oss_cad_scripts()  # Makefile, devenv files and scripts/*.mk
copy_design_files(TargetsDevice.ENV6_MINI)  # design, cocotb tests, hardware tests and host file
```
```bash
uv run pytest tests/env6_mini_test.py   # simulation
make bitstream                          # in the devenv shell
```
Then write the bitstream into the flash and start the [host file](#host-files-of-the-boards).

The build scripts, the parsers for the reports and `BitstreamReader` are in the package
[fpga-build-tools](https://github.com/AErbsloeh/fpga_build_tools) (e.g. `make bitstream DSP=0`, see its README).

## Creating a design
The files are copied into the project folder (the one with the `pyproject.toml`). Use one project folder for each board,
otherwise the files are mixed. A further call overwrites the files of the design:

| Function | Creates |
|----------|---------|
| `copy_oss_cad_scripts()` | `scripts/*.mk` (updated with every call) and `Makefile`, `fpga.nix`, `devenv.nix`, `devenv.yaml` (existing ones are kept) |
| `copy_design_files(board)` | `designs`, the cocotb tests and (env6-mini) the hardware tests in `tests` and the host file. It also selects the board in the `Makefile` |

**Bitwidths:** The frames have 6 bit for the address and 16 bit for the data. Other values are set with
`copy_design_files(board, bitwidth_adr=14, bitwidth_data=8)`: at least 5 bit for the address, 8 or 16 bit for the data.
With 8 bit data, `RAM` needs a smaller `BITWIDTH_IN` and `MULT` only returns the upper 8 bit of its result. The firmware of
the boards with MCU transfers 3 byte per frame, so they need bitwidths with this frame size.

**Pins:** There are no handshake pins, the state is read with the [status](#operating-a-dut). Free pins are commented out in
`io.xdc` and `io.pcf`. On the Arty A7, LED[1] shows the start and LED[3] a valid result.

**env5:** Due to an error of the board, the MCU cannot read the DONE pin of the FPGA. The top module passes the end of the
configuration to pin P13 (`FPGA_DONE`, GPIO14 of the MCU, which needs a pull-down). It uses the only `STARTUPE2` of the
design, so an own DUT must not use this primitive.

## Building the bitstream
Set `TOP` and `FREQ` in the `Makefile` and run `make bitstream` in the devenv shell. The result is
`build/TOP_MODULE.bit` (AMD) or `build/TOP_MODULE.bin` (Lattice). Further targets are `synthesize`, `flash` (openFPGALoader)
and `clean`.

The folder `designs` can also contain headers (`.vh`, `.svh`) and memory files (`.mem`, `.hex`), also in subfolders. Use only
their file names in `` `include `` and `$readmemh`.

The CI attaches the bitstreams of the templates to each release (`bitstream-<board>-<tag>.<bit|bin>`).

## Simulating the design
`copy_design_files()` copies the runner `tests/<board>_test.py` (marker `simulation`) and the cocotb testbenches for the echo
and the LED. For own testbenches use `run_cocotb_sim`:
```python
from elasticai.fpga_testing.simulation.cocotb_runner import run_cocotb_sim

run_cocotb_sim(
    src_files=sorted(path_designs.rglob("*.v")),
    top_module_name="TOP_MODULE",
    cocotb_test_module="uart_echo_bench",  # Python module with the cocotb testbench
    params={"UART_CNT_BAUDRATE": 27},  # parameters of the top module
    defines={"SIMULATION": 1},  # bypasses the primitives of the FPGA (SB_GB, STARTUPE2)
)
```

## Testing on the device

### Host files of the boards
The host file (see [Supported boards](#supported-boards)) contains the device class of the board and starts the tests.
For the env5 and env6-mini, it needs the package `api` of the runtime. Run it in the folder `2_api` of the runtime, whose
environment already contains this package: `uv run python ../1_fpga/env6_mini_device.py`. Requirements:
- The firmware is built with FPGA support and `DeviceAPI` declares the FPGA (`_has_fpga = True`)
- The bitstream is in the flash of the FPGA (written with `FlashFPGA` of the runtime)

### Running the test cases
`run_embedded_test` reads the header of all DUTs and runs the test case of their [type](#available-types). DUTs without a
test case are skipped with a message.
```python
from functools import partial

from elasticai.fpga_testing import run_embedded_test
from elasticai.fpga_testing.definitions import ConfigurationID
from elasticai.fpga_testing.runner.cases import EchoCase
from elasticai.fpga_testing.runner.cases.echo import SettingsEcho

run_embedded_test(device=MyDevice)  # all DUTs with a test case

settings = SettingsEcho(sampling_rate=1e3, freq_signal=5.0, num_periods=2, signed_data=True)
run_embedded_test(
    device=MyDevice,  # the class, not an object
    host="auto",  # or the name of the port
    selected_dut=[ConfigurationID.Echo, ConfigurationID.RAM],  # an error, if a type has no test case
    cases={ConfigurationID.Echo: partial(EchoCase, settings=settings)},  # other settings or own cases
)
```
The plots and the data (`results_<case>.h5`) are saved in `runs/<date>_<time>_<case>_<slot>`. If the case has a reference, the
result is printed and saved as `passed`. `read_measurement(path, load_settings=True)` of `elasticai.hw_measurements` reads the
data and the used settings.

### Adding a test case
A case for another type is derived from `ExperimentCase` and handed over with `cases`. It stays in your repo, is always run
and replaces the case of this package for the same type. A complete example is in
[on_device/README.md](on_device/README.md#own-test-cases-for-run_embedded_test).

| Method | Content |
|--------|---------|
| `default_settings()` | Settings (dataclass), used without the argument `settings`. The bitwidths are in `self.header` |
| `measure()` | Operates the DUT step by step and returns a dict with the results |
| `stimuli()`, `evaluate(answers, durations)` | Instead of `measure()`: frames which are sent without waiting, and the results of their answers |
| `check(result)` | Optional: True if the result is as expected |
| `plot(result, path, block_plot)` | Figures of the results |

### Hardware tests with pytest
`hardware_test_fixture` builds a design, flashes it on the env6-mini and runs a testbench on it, see
[on_device/README.md](on_device/README.md). `copy_design_files()` copies ready-made tests for the env6-mini
(`tests/env6_mini_hw_test.py`): ID, echo, status, clock cycles and reset. They create the design from the template and need
the package `api` of the runtime and the OSS CAD Suite in `~/oss-cad-suite`:
```bash
uv run pytest -m hardware
```

## Skeletons
`test_dut.v` (module `TEST_ENVIRONMENT`) contains the DUTs. The template has the echo in slot 0, at most 63 DUTs are
possible. A further one is added with:
```python
from pathlib import Path

from elasticai.fpga_testing.on_device.skeleton import add_skeleton_to_design

slot = add_skeleton_to_design(Path("designs"), Path("designs/skeleton_network.v"))
```

### Available types

| Type (`ConfigurationID`) | ID | Skeleton and test case | Needed module |
|--------------------------|----|------------------------|---------------|
| `Echo` | 1 | `EchoCase` | |
| `ROM_LUT` | 2 | `RomCase`, elasticAI.creator | |
| `RAM` | 3 | `RamCase` | `BRAM_SINGLE` |
| `MULT` | 4 | `MultCase` | `MULT_SIGNED` (not the sequential `mult_booth_signed.v`) |
| `Filters` | 5 | `FilterCase`, elasticAI.preprocessor | |
| `EventWindower` | 6 | not implemented | |
| `NeuralNetworks` | 7 | `NetworkCase`, elasticAI.creator | |
| `Preprocessor` | 8 | `PreprocessorCase`, elasticAI.preprocessor | |
| `MAC` | 9 | `MacCase` | `MAC_CORE` and `MULT_SIGNED` |
| `UNKNOWN` | 15 | all other IDs | |

The skeletons of this package are in `template/skeleton`. The needed modules are not part of it, they are available in
elasticAI.creator and elasticAI.preprocessor.

### Interface of a skeleton
The start lock, status, clock cycles and number of results are handled in `test_dut.v` for all skeletons.

| Port | Meaning |
|------|---------|
| `RSTN`, `EN` | Synchronous reset (low active) and selection. The DUT is in reset as long as it is not selected |
| `TRGG_START_CALC` | High for one clock cycle, starts one run. Never high while `BUSY` is high |
| `BUSY` | High from the clock cycle behind the start until a new start is possible. It has to come out of registers |
| `DOWNSTREAM_READY` | High as long as `DATA_OUT` is a valid result, goes low with the start. With a result, it goes high at the latest when `BUSY` goes low |
| `MOD_RDY` | The DUT can take new data |
| `ADR`, `RnW`, `DATA_IN` | Writing the inputs, starting with address 0 |
| `ADR`, `DATA_OUT` | Reading the outputs, starting with address 0. They are stable until the next start |
| `DATA_HEAD`, `DATA_ID` | Header (type, sizes, bitwidths) and ID |

A value which is wider than the data bus takes several addresses, the lowest word first. The skeletons of this package have
their values at the upper bits of the data field (`get_data_scaling_value`), the ones of elasticAI.creator and
elasticAI.preprocessor at the lower bits.

### ID of a skeleton
`get_dut_config(slot).dut_id` returns a 64 bit hash of the skeleton and its modules. Write it
into the design before building the bitstream, otherwise it is 0:
```python
from pathlib import Path

from elasticai.fpga_testing.verilog_hash import update_skeleton_ids

update_skeleton_ids(Path("designs"))
```
The IDs of the types 2, 5, 7 and 8 are written by elasticAI.creator and elasticAI.preprocessor and stay unchanged.

## Operating a DUT
```python
device.select_device_for_testing(slot)
device.write_data([3, -5], is_signed=True)
device.start()
status = device.wait_until_ready()
if status.is_done:
    result = device.read_data(num_values=1, is_signed=True)
```

| `InterfaceRunner` | Effect |
|-------------------|--------|
| `start()` | Starts one run, ignored while the DUT is busy |
| `stop()` | Resets the selected DUT (deselects and selects it again), so write its inputs again before the next start |
| `do_reset()` | Resets the complete logic of the FPGA, afterwards the first DUT is selected |
| `write_data()`, `read_data()` | Writes the inputs and reads the outputs |
| `get_status()`, `wait_until_ready()` | `StatusDUT` with `is_busy`, `is_done` (the last run has a result), `is_overflow`, `is_mod_ready` and `num_results` (since the selection or reset, modulo 4096) |
| `get_dut_config(slot)` | `ConfigurationDUT` with the type, sizes, bitwidths, ID and `clock_cycles` of the DUT |

`clock_cycles` is the latency of the last run from the start to the result. `0` means no result (also for `RAM`, which needs no
start), `262143` an overflow. It is cleared by the next start, a reset and selecting another DUT.

## Protocol
A frame is `CMD (2 bit) | ADR | DATA`, filled with zeros in front of `CMD` to complete bytes (by default 3 byte). The commands and
registers are described in [template/README.md](template/README.md). `VerilogProtocol` creates the frames without a device:
```python
from elasticai.fpga_testing import VerilogProtocol

protocol = VerilogProtocol(bitwidth_data=16, bitwidth_adr=6)
protocol.select_dut(1)  # b'\x02\x00\x02'
protocol.write(adr=3, data=-2, is_signed=True)
protocol.read(adr=3)
```

## Integrating your own device
Only the transmission of the bytes has to be implemented. [`arty7_device.py`](template/arty7/arty7_device.py) is a complete
example for a UART.
```python
from elasticai.fpga_testing import InterfaceHandler, InterfaceRunner, run_embedded_test


class MyHandler(InterfaceHandler):
    def __init__(self, host: str) -> None: ...

    @property
    def is_active(self) -> bool: ...  # True if the communication is open

    def open(self) -> None: ...

    def close(self) -> None: ...

    def fpga_transfer_data(self, data: bytes) -> bytes: ...  # returns as many bytes as were sent


class MyDevice(InterfaceRunner):
    def __init__(self, host: str = "auto") -> None:
        super().__init__(MyHandler(host), num_delay_messages=1)


if __name__ == "__main__":
    run_embedded_test(device=MyDevice, show_plots=False)
```
- `fpga_transfer_data()` gets one or more complete frames and returns the bytes which are received meanwhile (full duplex like
  SPI), without changing them.
- `num_delay_messages` is the number of frames by which the answers are delayed. The FPGA answers with the next frame (1),
  increase it if your interface delays them further.
- Other bitwidths of the design are given to `InterfaceRunner` (`bitwidth_adr`, `bitwidth_data`).
- `do_reset()` needs `fpga_do_logic_reset()` in the handler, otherwise it raises `NotImplementedError`.
- `start_fpga(handler)` powers and starts an FPGA behind an MCU. It needs `fpga_set_power_state()`,
  `fpga_do_program_reset()` and `fpga_do_logic_reset()` in the handler.

Test `get_dut_config()` first and then the echo. `LoopbackHandler` in `runner/interface_runner_test.py` shows a handler for
tests without a board.

## Tests of this repository
```bash
uv run pytest -m "not hardware and not simulation"   # without hardware and simulator
uv run pytest -m simulation                          # cocotb, needs Icarus Verilog
```
