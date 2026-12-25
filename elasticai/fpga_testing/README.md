# Framework for Hardware Characterization 
This Python package provides APIs for testing Verilog code on FPGAs. This repo includes templates for different devices and Python code in order to test them.
This is also part of the elasticAI ecosystem for deploying deep learning techniques on heterogeneous platform (MCU+FPGA/ASIC). 

## Contents
| Module | Content |
|--------|---------|
| `elasticai.fpga_testing.copy_design` | Functions for copying the design files, the cocotb tests and the skeletons of a board into your project |
| `elasticai.fpga_testing.runner` | Test routines for running the test cases on a device (`run_embedded_test`) and the interface for the device API (`InterfaceHandler`, `InterfaceRunner`) |
| `elasticai.fpga_testing.simulation` | cocotb helpers for simulating Verilog code (`cocotb_runner`, `cocotb_pytest`), copied from `elasticai.creator.testing` |
| `elasticai.fpga_testing.arithmetic` | Fixed-point parameters, arithmetic and conversion into binary/decimal/hex strings (`FxpParams`, `FxpArithmetic`, `FxpConverter`) |
| `elasticai.fpga_testing.on_device` | pytest fixture `hardware_test_fixture` which builds, flashes and tests a design on a board |
| `elasticai.fpga_testing.verilog_hash` | `calculate_verilog_hash(folder)`: 64-bit hash of all Verilog files of a folder, independent of comments and white space |

## Installation - Third-Party Code
The bitstreams are generated with open-source tools, which are provided by ``devenv`` (see `fpga.nix`). After initialization and starting ``devenv shell``, the environment checks if they are installed:
- Lattice ICE40UP5K and CologneChip GateMate A1: OSS CAD Suite. If it is missing, install it with the command `download_oss_cad` in the ``devenv`` shell (`check_oss_cad_available` shows if a newer version is available).
- AMD Artix-7 and Spartan-7: openXC7 (Yosys, nextpnr-xilinx, Project X-Ray), which is installed by Nix.

For the simulation with cocotb, Icarus Verilog (`iverilog`) is necessary.

## Supported FPGA devices in the workflow
- [x] Lattice ICE40UP5K (SG48)
- [x] CologneChip CCGM1A1
- [x] AMD Spartan-7 S50
- [x] AMD Artix-7 100T (Arty A7)
- [ ] AMD Spartan-7 S15 (WIP)

## Building FPGA designs for testing
We provide a basic structure for testing FPGA designs on

| Board | Name for `copy_design_files()` | `DEVICE` / `PACKAGE` in the `Makefile` |
|-------|---------------------------------|-----------------------------------------|
| Digilent Arty-A7 ([Link](https://digilent.com/reference/programmable-logic/arty-a7/start?srsltid=AfmBOoqeya_KoM1qKi6M-j7AMEs77-xNVkFL-W1l7ACA632gUgNiiGkL)) | `TargetsDevice.ARTY7` | `AMD` / `xc7a100tcsg324-1` |
| UDE-IES elasticAI.hardware V5 ([Link](https://github.com/es-ude/elastic-ai.hardware/tree/master/v5/revision_2)) | `TargetsDevice.ENV5` | `AMD` / `xc7s50ftgb196-1` |
| UDE-IES elasticAI.hardware v6 mini ([Link](https://github.com/es-ude/elastic-ai.hardware/tree/master/v6)) | `TargetsDevice.ENV6_MINI` | `UP5K` / `sg48` |

## How to init the project
Please enter the following codes into the Python terminal in order to initialize the project structure into your project path (once at initialization):
```python
from elasticai.fpga_testing import copy_oss_cad_scripts

copy_oss_cad_scripts()
```
As default value, the destination is the project folder which includes a ```pyproject.toml``` file. All further folders (`designs`, `tests`, `config`, `runs`) are created when they are needed.

`copy_oss_cad_scripts()` updates the scripts (`scripts/*.mk`) on every call. The main files `Makefile`, `fpga.nix`, `devenv.nix` and `devenv.yaml` are only copied if they do not exist, so your settings (e.g. `DEVICE`, `TOP`, `FREQ`) are kept. Delete a file to get the current template again.

In order to get the design files for a specific device (e.g. for ENV5 with AMD Spartan-7), you have to enter this:
```python
from elasticai.fpga_testing.copy_design import TargetsDevice, copy_design_files

copy_design_files(TargetsDevice.ENV5)
```
The design files are copied into the folder `designs` (together with the cocotb tests, see below).

### Bitwidth of address and data
The frames use 6 bit for the address and 16 bit for the data by default. Both can be set when the design is copied:
```python
copy_design_files(TargetsDevice.ENV5, bitwidth_adr=14, bitwidth_data=8)
```
The values are written into `top_module.v` and the host file, the testbenches read them from the top module. An own device class has to use the same values (arguments `bitwidth_adr` and `bitwidth_data` of `InterfaceRunner`). The address needs at least 5 bit, the data 8 or 16 bit. A frame is filled with zeros to complete bytes.

With 8 bit data, only the echo DUT of the template works with its default parameters. The skeleton `RAM` needs a smaller `BITWIDTH_IN` then, the `MULT` skeleton transmits only the upper 8 bit of its result.

### Status instead of handshake pins
No board has handshake pins, the state of a run is read with the status word (`get_status()`). The free pins are commented
out in `io.xdc` (env5) and `io.pcf` (env6 mini), so they can be used for an own design. On the Arty A7, LED[1] shows the
start and LED[3] a valid result.

The env5 has one exception: due to an error of the board, the MCU cannot read the DONE pin of the FPGA. Its top module passes
the end of the configuration to pin P13 (`FPGA_DONE`, GPIO14 of the MCU, which needs a pull-down). A design has only one
`STARTUPE2`, so an own DUT must not use this primitive.

## Building the bitstream
The design folder can contain Verilog files, headers (`.vh`, `.svh`) and memory files (`.mem`, `.hex`), also in subfolders. Use only the file names in `` `include `` and `$readmemh`.

`DEVICE` and `PACKAGE` of the board (see the table above) are selected in the `Makefile` of the project by `copy_design_files()`, if the file `Makefile` exists next to the folder `designs` (or if it is given with the argument `makefile`). Only the settings of the board are changed, so you have to set `TOP` and `FREQ` on your own. Build the bitstream in the ``devenv`` shell:
```bash
make bitstream
```
The result is available in the folder `build` (`TOP_MODULE.bit` for AMD, `TOP_MODULE.bin` for Lattice). Further targets are `synthesize`, `flash` (using openFPGALoader) and `clean`.

For each release of this repo, the CI builds the bitstreams of the three boards above with the template designs and attaches them to the release (`bitstream-<board>-<tag>.<bit|bin>`).

## Simulating the design with cocotb
`copy_design_files()` copies the cocotb tests together with the design files. The tests are written into the folder `tests` next to the design folder (or into the folder given with `dest_tests`):
- `cocotb_funcs.py`: Generic functions used by all testbenches (clock and reset, building/splitting frames, UART and SPI transmission)
- `uart_echo_bench.py`, `uart_led_bench.py` (Arty A7) or `spi_echo_bench.py`, `spi_led_bench.py` (ENV5, ENV6.mini): cocotb testbenches (Echo-DUT and LED control). The commands and addresses of the protocol are defined at the top of each testbench, the bitwidths are read from the top module
- `<board>_test.py`: pytest runner which simulates all Verilog files of the folder `designs` with each testbench (marker `simulation`). In this repo it is stored as `template/cocotb/board_runner.py` for all boards

```python
from elasticai.fpga_testing.copy_design import TargetsDevice, copy_design_files

copy_design_files(TargetsDevice.ENV6_MINI)
```
```bash
uv run pytest tests/env6_mini_test.py
```
The runner uses the marker `simulation` and needs Icarus Verilog.
The design of the ENV6.mini uses the iCE40 primitive `SB_GB` as clock buffer. It is bypassed in the simulation with the define `SIMULATION` (set by the runner), as well as the primitive `STARTUPE2` of the ENV5.

For your own testbenches, use the function `run_cocotb_sim` of the module `elasticai.fpga_testing.simulation.cocotb_runner` (the copied runners show how it is called):
```python
from elasticai.fpga_testing.simulation.cocotb_runner import run_cocotb_sim

run_cocotb_sim(
    src_files=sorted(path_designs.rglob("*.v")),  # Verilog files of the design
    top_module_name="TOP_MODULE",
    cocotb_test_module="uart_echo_bench",         # Python module with the cocotb testbench
    params={"UART_CNT_BAUDRATE": 27},             # Parameters of the top module
    defines={"SIMULATION": 1},                    # Defines (Verilog only)
)
```


## Test structures (skeletons) on the device
The file `test_dut.v` (module `TEST_ENVIRONMENT`) is copied together with the design. It connects the protocol of the board with the DUT slots and delivers a 128 bit header per DUT, which is read by `get_dut_config`. The upper 64 bit are the ID of the skeleton (`DATA_ID`). The lower 64 bit hold the clock cycles of the last run (20 bit), the number of DUTs (6 bit) and the 38 bit `DATA_HEAD` of the skeleton (DUT type 4 bit, number of inputs and outputs 12 bit each, their bitwidths 5 bit each). The template contains the Echo skeleton in slot 1 (`SKELETON_ECHO`). All other slots are unused. The number of DUTs is the `localparam NUM_DUT` of this file, the selection has 6 bits (at most 63 DUTs).

The top module of each board connects its interface (`template/spi` or `template/uart`) with the same middleware (`middleware.v`). The protocol is described at the top of this file.

A further skeleton is added with `add_skeleton_to_design`. It instantiates the skeleton as the next DUT in `test_dut.v` and increments `NUM_DUT`. The skeleton file has to be in the design folder:
```python
from pathlib import Path
from elasticai.fpga_testing.on_device.skeleton import add_skeleton_to_design

slot = add_skeleton_to_design(Path("designs"), Path("designs/skeleton_network.v"))
```
The skeletons of this repo are in `template/skeleton`. In the hardware tests, `hardware_test_fixture.add_skeleton()` does both (see [on_device/README.md](on_device/README.md)).

### Interface of a skeleton
All skeletons have the same interface, also the ones of elasticAI.creator and elasticAI.preprocessor. Everything which is
the same for all of them (start lock, stop, status, clock cycles, number of results) is done in `test_dut.v`.

| Port | Meaning |
|------|---------|
| `RSTN`, `EN` | Synchronous reset (low active) and selection of the slot. The DUT is in reset as long as it is not selected |
| `TRGG_START_CALC` | High for one clock cycle, starts one run. Never high while `BUSY` is high (start lock in `test_dut.v`) |
| `BUSY` | High from the clock cycle behind the start until a new start is possible. It has to come out of registers |
| `DOWNSTREAM_READY` | High as long as `DATA_OUT` is a valid result, goes low with the start. If the run has a result, it goes high at the latest when `BUSY` goes low |
| `MOD_RDY` | The DUT can take new data, read as `is_mod_ready` of the status |
| `ADR`, `RnW`, `DATA_IN` | Writing the inputs, starting with address 0 (optional, a skeleton with one input only needs `DATA_IN`) |
| `ADR`, `DATA_OUT` | Reading the outputs, starting with address 0. They are stable until the next start |
| `DATA_HEAD`, `DATA_ID` | Header (type, sizes, bitwidths) and ID |

A value which is wider than the data bus takes several addresses, the lowest word first. The skeletons `ECHO`,
`RAM`, `MULT` and `MAC` of this repo expect and deliver their values at the upper bits of the data field
(`get_data_scaling_value`), the ones of elasticAI.creator and elasticAI.preprocessor at the lower bits.

### Operating a DUT
```python
device.select_device_for_testing(slot)
device.write_data([3, -5], is_signed=True)
device.start()
status = device.wait_until_ready()
if status.is_done:
    result = device.read_data(num_values=1, is_signed=True)
```

| Command | `InterfaceRunner` | Frame |
|---------|-------------------|-------|
| Start | `start()` | Control register, address bit 0. Ignored while the DUT is busy |
| Stop | `stop()` | Control register, address bit 4. Resets the selected DUT, so write its inputs again before the next start |
| Write, read | `write_data()`, `read_data()` | Commands *write* and *read* with the address inside the DUT |
| Header | `get_dut_config(slot)` | Command *header*, the first 128 bit |
| Status | `get_status()`, `wait_until_ready()` | Command *header*, the 32 bit behind the header |

`StatusDUT` contains `is_busy`, `is_done` (the last run has a result), `is_overflow` (of the clock cycles), `is_mod_ready` (`MOD_RDY`
of the DUT) and `num_results`
(since the DUT was selected or stopped, modulo 65536). A run without a result is possible, e.g. of a decimator.

### Latency in clock cycles
`test_dut.v` counts the clock cycles from the start to the result for every DUT. The value of the last run is read with the
header:
```python
cycles = device.get_dut_config(slot).clock_cycles
```
`run_embedded_test` saves it as `clock_cycles` in the result file. The time is `clock_cycles / f_clk` (e.g. 25 MHz on the ENV6.mini).

- `0`: no result (also for the `RAM` skeleton, which needs no start)
- `1048575` (2^20 - 1): overflow, the run was longer
- The value is cleared by the next start, by the stop and by selecting another DUT

### Modules for the skeletons
The skeletons of this repo instantiate a module which is not part of it. It has to be added to the design:

| Skeleton | Module | Available in elasticAI.creator and elasticAI.preprocessor |
|----------|--------|-----------------------------------------------------------|
| `MULT` | `MULT_SIGNED` | `mult_dsp_signed.v`, `mult_lut_signed.v`, `mult_dadda_s*.v` (not the sequential `mult_booth_signed.v`) |
| `MAC` | `MAC_CORE` and `MULT_SIGNED` | `mac_core.v` |
| `RAM` | `BRAM_SINGLE` | `bram_single_port.v` |

### ID of a skeleton
Each skeleton has a 64 bit ID, which is returned by `get_dut_config(slot).dut_id`:

| DUT type          | ID                                             |
|-------------------|------------------------------------------------|
| 0 (unused slot)   | `0xDEADBEEFDEADBEEF`                           |
| 2 (ROM), 5 (filter), 7 (network), 8 (preprocessor) | hash of the files behind the skeleton, written by elasticAI.creator or elasticAI.preprocessor |
| all other types   | hash of the skeleton and the modules it uses   |

The hash is written into `localparam SKELETON_ID` of the skeletons with `update_skeleton_ids`. Call it after adding your DUT and before building the bitstream. Without this call the ID is 0. All used modules have to lie in the given folder:
```python
from pathlib import Path
from elasticai.fpga_testing.verilog_hash import update_skeleton_ids

update_skeleton_ids(Path("designs"))
```

Available skeletons: `RAM`, `MULT` and `MAC`. The ones for a ROM and a network are in elasticAI.creator, the ones for a filter and a preprocessing chain in elasticAI.preprocessor, together with their test cases. The DUT type in the header decides which test case runs on the device (`ConfigurationID`):

| DUT type | ID | Test case on the computer (`runner/cases`) |
|----------|----|---------------------------|
| Echo | 1 | `EchoCase` |
| ROM_LUT | 2 | `RomCase` of elasticAI.creator (`creator_plugins/skeleton/device_cases.py`) |
| RAM | 3 | `RamCase` |
| MULT | 4 | `MultCase` |
| Filters | 5 | `FilterCase` of elasticAI.preprocessor (`preprocessor_plugins/skeleton/device_cases.py`) |
| Event windower | 6 | not implemented |
| NeuralNetworks | 7 | `NetworkCase` of elasticAI.creator |
| Preprocessor | 8 | `PreprocessorCase` of elasticAI.preprocessor |
| MAC | 9 | `MacCase` |
| UNKNOWN | 15 | all other IDs |

The cases of the other repos are handed over with `cases`, see [Adding a test case](#adding-a-test-case). A selected type without a test case raises `NotImplementedError`.

## Running the tests on the device
`run_embedded_test(device=MyDevice)` (see below for the device class) reads the header of all slots of `TEST_ENVIRONMENT` and runs a test case for each DUT, whose type (see table above) is listed in `selected_dut` of the file `config/Config_Exp.yaml`. The slot of the DUT is used to select it on the device. The file contains `host` (`auto` as default) and `selected_dut`. It is created with default values at the first run, as well as the settings of each test case (`config/Config_<slot>_<case>.yaml`). The settings do not contain values of the header (e.g. bitwidths), so they stay valid for a new design. A settings file with other entries is rejected, delete it then. The results of each run are saved in `runs/<date>_<time>_<case>_<slot>`: the plots and the data as HDF5 file `results_<case>.h5` (with the settings of the test case as attribute). `EchoCase`, `RamCase`, `MultCase` and `MacCase` compare the answers with the expected values: the result is printed and saved as `passed`. The files can be read with `read_measurement(path, load_settings=True)` from `elasticai.hw_measurements` (the same format as the measurements of the DAQ systems). Lists of arrays with different lengths (e.g. one waveform per frequency) are returned as lists.

### Adding a test case
All test cases are derived from `ExperimentCase`. The base class reads the header, loads the settings, opens the device, selects the DUT, saves (together with the latency `clock_cycles`) and plots. A case for the DUT of another repo stays in this repo and is handed over with `cases`:

```python
from functools import partial

from elasticai.fpga_testing import run_embedded_test
from elasticai.fpga_testing.definitions import ConfigurationID

run_embedded_test(device=MyDevice, cases={ConfigurationID.NeuralNetworks: partial(MyNetworkCase, samples=samples)})
```
The keys are DUT types of the header. These types are always run (they need no entry in `selected_dut`) and replace the case of this package for the same type. Each value is called with `device` and `slot`, so further data is passed with `partial`.

| Method | Content |
|--------|---------|
| `default_settings()` | Settings (dataclass), without the values of the header (`self.header`) |
| `check(result)` | Optional: True if the result is as expected (printed and saved as `passed`) |
| `plot(result, path, block_plot)` | Figures of the results |

and one of these two ways:

| Method | Content |
|--------|---------|
| `measure()` | Operates the DUT step by step and returns a dict with the results. Needed if the case has to wait for the DUT |
| `stimuli()` and `evaluate(answers, durations)` | List of frame streams, built with `self.frames`, which are sent without waiting, and the dict with the results of their answers |

```python
class MyNetworkCase(ExperimentCase[MySettings]):
    name = "network"
    config_label = "Network"

    def __init__(self, device, slot, samples):
        super().__init__(device, slot)
        self.samples = samples

    def default_settings(self):
        return MySettings()

    def measure(self):
        outputs = []
        for sample in self.samples:
            self.device.write_data(sample, bitwidth=self.header.bitwidth_input, is_signed=True)
            self.device.start()
            self.device.wait_until_ready()
            outputs.append(
                self.device.read_data(self.header.num_outputs, bitwidth=self.header.bitwidth_output, is_signed=True)
            )
        return {"data_out": outputs}

    def plot(self, result, path, block_plot):
        pass
```

## Ready-made host files
`copy_design_files()` also copies the python file which runs the tests on the board next to the design
folder (argument `dest_host` for another folder). An existing file is kept, only its bitwidths are
updated.

| File                  | Board               | Transmission                                |
|-----------------------|---------------------|---------------------------------------------|
| `arty7_device.py`     | Arty A7             | Serial port                                 |
| `env5_device.py`      | elasticAI.env5      | MCU, `DeviceAPI` of the runtime              |
| `env6_mini_device.py` | elasticAI.env6-mini | MCU, `DeviceAPI` of the runtime              |

The files for the boards with MCU need the package `api` of the runtime, so run them in the environment of its folder
`2_api` after adding this package there (`uv add elasticai-hw-measurements`), e.g.
`uv run python ../1_fpga/env6_mini_device.py`. The firmware has to be built with FPGA support,
`DeviceAPI` of the runtime has to declare the FPGA (`_has_fpga = True`) and the bitstream has to be in the flash of the
FPGA (written with `FlashFPGA` of the runtime). The firmware transfers one frame of 3 byte with each call, so other
bitwidths need the same frame size.
`DeviceAPI` is handed to `InterfaceRunner` as handler, so it needs `is_active`, `open()`, `close()` and `fpga_transfer_data()`.
`start_fpga()` switches the power on and starts the FPGA with `fpga_set_power_state()`, `fpga_do_program_reset()` and
`fpga_do_logic_reset()` of `DeviceAPI`.

## Hardware tests with pytest
`hardware_test_fixture` builds a design, flashes it on a real board (elasticAI.env6-mini) and runs a testbench on it.
Functions, examples and requirements are described in [on_device/README.md](on_device/README.md).

## Integrating your own device API
The test routines (`run_embedded_test`) need a device, which is built of three parts:

| Part | Task | Who |
|------|------|-----|
| `InterfaceHandler` | Sending and receiving bytes | You |
| `VerilogProtocol` | Frames of the test environment on the FPGA | Package |
| `InterfaceRunner` | Connects both and offers the functions of the test cases | Package |

So you only implement the transmission with the runtime API of your board (which is not part of this package). The host files of the boards (see [Ready-made host files](#ready-made-host-files)) are complete examples, e.g. [`arty7_device.py`](template/arty7/arty7_device.py) for the Arty A7 with a UART.

```python
from elasticai.fpga_testing import InterfaceHandler, InterfaceRunner, run_embedded_test


class MyHandler(InterfaceHandler):
    def __init__(self, host: str) -> None:
        raise NotImplementedError("Preparing your handle (serial port, USB, SPI bridge, ...)")

    @property
    def is_active(self) -> bool:
        raise NotImplementedError("True if the communication is open")

    def open(self) -> None:
        raise NotImplementedError("Opening the communication")

    def close(self) -> None:
        raise NotImplementedError("Closing the communication")

    def fpga_transfer_data(self, data: bytes) -> bytes:
        raise NotImplementedError("Sending the bytes and returning the same number of received bytes")


class MyDevice(InterfaceRunner):
    def __init__(self, host: str = "auto", num_delay_messages: int = 1) -> None:
        super().__init__(MyHandler(host), num_delay_messages=num_delay_messages)


if __name__ == "__main__":
    run_embedded_test(device=MyDevice, show_plots=False)
```
The class itself (not an object) is handed over. The routine creates it with `device(host=...)`, where `host` is taken from the experiment settings (`config/Config_Exp.yaml`).

`do_reset()` of `InterfaceRunner` needs the reset line of the FPGA. Implement `fpga_do_logic_reset()` in your handler, if your board supports it. Otherwise it raises `NotImplementedError`.

### What `fpga_transfer_data()` does
`fpga_transfer_data(data)` sends the bytes to the device and returns the bytes which are received meanwhile, as many as were sent
(full duplex like SPI). It does not know the protocol: it must not change, add or remove bytes.

`data` holds one or more complete frames, so its length differs from call to call (default bitwidths, 3 byte per frame):

| Call of `InterfaceRunner`                                  | Frames per call        | Bytes                      |
|------------------------------------------------------------|------------------------|----------------------------|
| `start()`, `stop()`, LED, selecting the DUT                | 1                      | 3                          |
| `write_data()`, `read_data()`, data of a test case         | 2 (the last one may be 1) | 6 (3)                   |
| `get_status()`                                             | 2 + `num_delay_messages` | 9 with a delay of 1      |
| `get_dut_config`                                           | 9 + `num_delay_messages` | 30 with a delay of 1     |

The answer to a frame arrives `num_delay_messages` frames later (see below). `InterfaceRunner` removes this offset, so
`fpga_transfer_data()` returns the received bytes unchanged.

`open()` and `close()` of `InterfaceRunner` call the functions of the handler with the same name. The test cases open
the communication before a run and close it afterwards.

### Delayed answers
`num_delay_messages` is the number of frames, by which the answers of the device are delayed. The default is 1: the FPGA answers a frame together with the next one. Increase it, if your interface delays the answers further. The routines use it for reading the header, remove the first frames from the received data and send the same number of empty frames at the end, so no sample is lost.

### Data frames
A frame is `CMD (2 bit) | ADR (bitwidth_adr) | DATA (bitwidth_data)`, by default 6 and 16 bit (3 byte). If the bits do not fill complete bytes, zeros are added in front of `CMD`. The frames can also be created without a device:

```python
from elasticai.fpga_testing import VerilogProtocol

protocol = VerilogProtocol(bitwidth_data=16, bitwidth_adr=6)
protocol.select_dut(1)        # b'\x02\x00\x02'
protocol.write(adr=3, data=-2, is_signed=True)
protocol.read(adr=3)
protocol.parse(answer_frame, is_signed=True)
```
The bitwidths can be passed to `InterfaceRunner` as well. The Verilog templates support 8 and 16 bit data.

### Checking the implementation
1. Create the classes from the template and fill the methods of the handler.
2. Start with the echo test. The test routine only uses the DUTs, which are reported by `get_dut_config`, and only runs the cases from the experiment settings (`config/Config_Exp.yaml`). Therefore, `get_dut_config` should be the first function that is tested on the real device.
3. Tests without a board are possible with a handler, which returns the bytes from an own model. `LoopbackHandler` in `elasticai/fpga_testing/runner/interface_runner_test.py` is an example.

## Tests of this repository
```bash
uv run pytest -m "not hardware and not simulation"   # Fast tests without hardware and simulator
uv run pytest -m simulation                          # Simulations with cocotb (needs Icarus Verilog)
```
The tests write into the folder `temp_test` of the project, which is deleted at the start and the end of each test session. The simulation of the board templates (`copy_design_simulation_test.py`) copies the design with the cocotb tests into this folder and runs the copied runner (`echo` and `led`).
