# Framework for Hardware Characterization 
This Python package provides APIs for testing Verilog code on FPGAs. This repo includes templates for different devices and Python code in order to test them.
This is also part of the elasticAI ecosystem for deploying deep learning techniques on heterogeneous platform (MCU+FPGA/ASIC). 

## Contents
| Module | Content |
|--------|---------|
| `elasticai.fpga_testing.copy_design` | Functions for copying the design files, the cocotb tests and the skeletons of a board into your project |
| `elasticai.fpga_testing.runner` | Test routines for running the test cases on a device (`run_embedded_test`) and the interface for the device API (`InterfaceHandler`, `InterfaceRunner`) |
| `elasticai.fpga_testing.simulation` | cocotb helpers for simulating Verilog code (`cocotb_runner`, `cocotb_pytest`, `cocotb_stream`, ...), copied from `elasticai.creator.testing` |
| `elasticai.fpga_testing.arithmetic` | Fixed-point parameters, arithmetic and conversion into binary/decimal/hex strings (`FxpParams`, `FxpArithmetic`, `FxpConverter`) |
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

| Board | Function for copying the design | `DEVICE` / `PACKAGE` in the `Makefile` |
|-------|---------------------------------|-----------------------------------------|
| Digilent Arty-A7 ([Link](https://digilent.com/reference/programmable-logic/arty-a7/start?srsltid=AfmBOoqeya_KoM1qKi6M-j7AMEs77-xNVkFL-W1l7ACA632gUgNiiGkL)) | `copy_design_arty7_files()` | `AMD` / `xc7a100tcsg324-1` |
| UDE-IES elasticAI.hardware V5 ([Link](https://github.com/es-ude/elastic-ai.hardware/tree/master/v5/revision_2)) | `copy_design_env5_files()` | `AMD` / `xc7s50ftgb196-1` |
| UDE-IES elasticAI.hardware v6 mini ([Link](https://github.com/es-ude/elastic-ai.hardware/tree/master/v6)) | `copy_design_env6mini_files()` | `UP5K` / `sg48` |

## How to init the project
Please enter the following codes into the Python terminal in order to initialize the project structure into your project path (once at initialization):
```python
from elasticai.fpga_testing import init_project_folder, copy_oss_cad_scripts

init_project_folder()
copy_oss_cad_scripts()
```
As default value, the destination (arguments in both functions) are the project folder which includes a ```pyproject.toml``` file.

`copy_oss_cad_scripts()` updates the scripts (`scripts/*.mk`) on every call. The main files `Makefile`, `fpga.nix`, `devenv.nix` and `devenv.yaml` are only copied if they do not exist, so your settings (e.g. `DEVICE`, `TOP`, `FREQ`) are kept. Delete a file to get the current template again.

In order to get the design files for a specific device (e.g. for ENV5 with AMD Spartan-7), you have to enter this:
```python
from elasticai.fpga_testing import copy_design

copy_design.copy_design_env5_files()
```
The design files are copied into the folder `designs` (together with the cocotb tests, see below).

### Bitwidth of address and data
The frames use 6 bit for the address and 16 bit for the data by default. Both can be set when the design is copied:
```python
copy_design.copy_design_env5_files(bitwidth_adr=14, bitwidth_data=8)
```
The values are written into `top_module.v`, the test runner and the testbenches. The device class has to use the same values (arguments `bitwidth_adr` and `bitwidth_data` of `InterfaceRunner`). The address needs at least 4 bit, the data 8 or 16 bit. A frame is filled with zeros to complete bytes.

With 8 bit data, only the echo DUT of the template works with its default parameters. The skeletons `FILTER` and `RAM` need a smaller `BITWIDTH_IN` then, the `MATH` skeletons need 16 bit data.

### Handshake signals

| Signal             | Direction   | Meaning                       | env5             | env6 mini                 |
|--------------------|-------------|-------------------------------|------------------|---------------------------|
| `DOWNSTREAM_READY` | FPGA -> MCU | The DUT is done               | L12 (MCU GPIO15) | pin 12 (`FPGA_GPIO0`, 20) |
| `UPSTREAM_READY`   | MCU -> FPGA | The receiver can take data    | M13 (MCU GPIO13) | pin 11 (`FPGA_GPIO1`, 21) |

`UPSTREAM_READY` is synchronised in `top_module.v` and passed through `TEST_ENVIRONMENT` to every skeleton (input
`UPSTREAM_READY`). The skeletons of this repo do not evaluate it, their output `DOWNSTREAM_READY`
drives the pin `DOWNSTREAM_READY`. 
> [!NOTE]
> The Arty A7 has no MCU. `UPSTREAM_READY` is set by hand with the switch **SW0** (pin A8): switch up means the
> receiver can take data. LED[2] shows this signal and LED[3] shows `DOWNSTREAM_READY`.

## Building the bitstream
`DEVICE` and `PACKAGE` of the board (see the table above) are selected in the `Makefile` of the project by the `copy_design_*_files()` functions, if the file `Makefile` exists next to the folder `designs` (or if it is given with the argument `makefile`). Only the settings of the board are changed, so you have to set `TOP` and `FREQ` on your own. Build the bitstream in the ``devenv`` shell:
```bash
make bitstream
```
The result is available in the folder `build` (`TOP_MODULE.bit` for AMD, `TOP_MODULE.bin` for Lattice). Further targets are `synthesize`, `flash` (using openFPGALoader) and `clean`.

For each release of this repo, the CI builds the bitstreams of the three boards above with the template designs and attaches them to the release (`bitstream-<board>-<tag>.<bit|bin>`).

## Simulating the design with cocotb
The functions `copy_design_arty7_files()`, `copy_design_env5_files()` and `copy_design_env6mini_files()` copy the cocotb tests together with the design files. The tests are written into the folder `tests` next to the design folder (or into the folder given with `dest_tests`):
- `cocotb_funcs.py`: Generic functions used by all testbenches (clock and reset, building/splitting frames, UART and SPI transmission)
- `uart_echo_bench.py`, `uart_led_bench.py` (Arty A7) or `spi_echo_bench.py`, `spi_led_bench.py` (ENV5, ENV6.mini): cocotb testbenches (Echo-DUT and LED control). The commands, addresses and bitwidths of the protocol are defined at the top of each testbench, so they can be changed there
- `<board>_test.py`: pytest runner which simulates all Verilog files of the folder `designs` with each testbench (marker `simulation`). In this repo it is stored as `template/<board>/<board>_runner.py` next to the design files and is renamed while copying

```python
from elasticai.fpga_testing import copy_design

copy_design.copy_design_env6mini_files()
```
```bash
uv run pytest tests/env6_mini_test.py
```
The runner uses the marker `simulation` and needs Icarus Verilog.
The design of the ENV6.mini uses the iCE40 primitive `SB_GB` as clock buffer. It is bypassed in the simulation with the define `SIMULATION` (set by the runner `env6_mini_test.py`).

For your own testbenches, use the function `run_cocotb_sim_for_src_dir` of the module `elasticai.fpga_testing.simulation.cocotb_runner` (the copied runners show how it is called):
```python
from elasticai.fpga_testing.simulation.cocotb_runner import run_cocotb_sim_for_src_dir

run_cocotb_sim_for_src_dir(
    src_files=sorted(path_designs.rglob("*.v")),  # Verilog files of the design
    top_module_name="TOP_MODULE",
    cocotb_test_module="uart_echo_bench",         # Python module with the cocotb testbench
    params={"UART_CNT_BAUDRATE": 27},             # Parameters of the top module
    defines={"SIMULATION": 1},                    # Defines (Verilog only)
)
```


## Test structures (skeletons) on the device
The file `test_dut.v` (module `TEST_ENVIRONMENT`) is copied together with the design. It connects the protocol of the board with the DUT slots and delivers a 128 bit header per DUT, which is read by `get_dut_config`. The upper 64 bit are the ID of the skeleton (`DATA_ID`). The lower 64 bit hold the number of DUTs (6 bit) and the 38 bit `DATA_HEAD` of the skeleton (DUT type 4 bit, number of inputs and outputs 12 bit each, their bitwidths 5 bit each), the bits above are zero. The template contains the Echo skeleton in slot 1 (`SKELETON_ECHO`). All other slots are unused.

Further skeletons are copied into a folder with `copy_skeleton`. The file is named `skeleton_<name>_<id>.v`. It has to be instantiated in `test_dut.v` as the next DUT:
```python
from pathlib import Path
from elasticai.fpga_testing.copy_design import TargetsSkeleton, copy_skeleton

copy_skeleton(name=TargetsSkeleton.FILTER, num_id=2, dest=Path("designs/dut"))
```
### ID of a skeleton
Each skeleton has a 64 bit ID, which is returned by `get_dut_config(slot).dut_id`:

| DUT type          | ID                                             |
|-------------------|------------------------------------------------|
| 0 (unused slot)   | `0x00000000DEADBEEF`                           |
| 1 (echo)          | `0x0000000001234567`                           |
| all other types   | hash of the skeleton and the modules it uses   |

The hash is written into `localparam SKELETON_ID` of the skeletons with `update_skeleton_ids`. Call it after adding your DUT and before building the bitstream. Without this call the ID is 0. All used modules have to lie in the given folder:
```python
from pathlib import Path
from elasticai.fpga_testing.verilog_hash import update_skeleton_ids

update_skeleton_ids(Path("designs"))
```

Available skeletons: `FILTER`, `ROM`, `RAM`, `MATH_MULT` and `MATH_MAC`. The DUT type in the header decides which test case runs on the device (`ConfigurationID`):

| DUT type | ID | Test case on the computer (`runner/cases`) |
|----------|----|---------------------------|
| Echo | 1 | `EchoCase` |
| ROM (LUT) | 2 | `RomCase` |
| RAM | 3 | `RamCase` |
| Math | 4 | `MathCase` |
| Filters | 5 | `FilterCase` (Bode plot) |
| Event windower, elasticAI.creator DNN, processing pipeline | 6 - 8 | not implemented (raise `NotImplementedError`) |

## Running the tests on the device
`run_embedded_test(device=MyDevice)` (see below for the device class) reads the header of all slots of `TEST_ENVIRONMENT` and runs a test case for each DUT, whose type (see table above) is listed in `selected_dut` of the file `config/Config_Exp.yaml`. The slot of the DUT is used to select it on the device. The file contains `host` (`auto` as default) and `selected_dut`. It is created with default values at the first run, as well as the settings of each test case (`config/Config_<slot>_<case>.yaml`). The folder `config` and the folder `runs` are created by `init_project_folder()`. The results of each run are saved in `runs/<date>_<time>_<case>_<slot>`: the plots and the data as HDF5 file `results_<case>.h5` (with the settings of the test case as attribute). The files can be read with `read_measurement(path, load_settings=True)` from `elasticai.hw_measurements` (the same format as the measurements of the DAQ systems). Lists of arrays with different lengths (e.g. one waveform per frequency) are returned as lists.

### Adding a test case
All test cases are derived from `ExperimentCase` (`runner/cases/base.py`). The base class reads the header, loads the settings, transmits the frames, saves and plots. A new case implements four methods and is registered in `CASES` of `runner/routine.py`:

| Method | Content |
|--------|---------|
| `default_settings()` | Settings (dataclass) depending on the header of the DUT |
| `stimuli()` | List of frame streams (e.g. one per frequency), built with `self.frames` |
| `evaluate(answers, durations)` | Dict with the results, which are saved as HDF5 file |
| `plot(result, path, block_plot)` | Figures of the results |

## Ready-made host files
`copy_design_<board>_files` also copies the python file which runs the tests on the board next to the design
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
`DeviceAPI` is handed to `InterfaceRunner` as handler, so it needs `is_active`, `open()`, `close()` and `transfer()`.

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

    def transfer(self, data: bytes) -> bytes:
        raise NotImplementedError("Sending the bytes and returning the same number of received bytes")


class MyDevice(InterfaceRunner):
    def __init__(self, host: str = "auto", num_delay_messages: int = 1) -> None:
        super().__init__(MyHandler(host), num_delay_messages=num_delay_messages)


if __name__ == "__main__":
    run_embedded_test(device=MyDevice, show_plots=False)
```
The class itself (not an object) is handed over. The routine creates it with `device(host=...)`, where `host` is taken from the experiment settings (`config/Config_Exp.yaml`).

`InterfaceRunner` has two functions without effect, which can be overridden if your runtime API supports them: `do_reset()` and `set_led_mcu(state)`.

### What `transfer()` does
`transfer(data)` sends the bytes to the device and returns the bytes which are received meanwhile, as many as were sent
(full duplex like SPI). It does not know the protocol: it must not change, add or remove bytes.

`data` holds one or more complete frames, so its length differs from call to call (default bitwidths, 3 byte per frame):

| Call of `InterfaceRunner`                                  | Frames per call        | Bytes                      |
|------------------------------------------------------------|------------------------|----------------------------|
| LED, selecting the DUT, `do_inference_empty` (per cycle)   | 1                      | 3                          |
| Data of a test case                                        | 2 (the last one may be 1) | 6 (3)                   |
| `get_dut_config`                                           | 9 + `num_delay_messages` | 30 with a delay of 1     |

The answer to a frame arrives `num_delay_messages` frames later (see below). `InterfaceRunner` removes this offset, so
`transfer()` returns the received bytes unchanged.

`open()` and `close()` of `InterfaceRunner` call the functions of the handler with the same name. The test cases open
the communication before a run and close it afterwards.

### Delayed answers
`num_delay_messages` is the number of frames, by which the answers of the device are delayed. The default is 1: the FPGA answers a frame together with the next one. Increase it, if your interface delays the answers further. The routines use it for reading the header, remove the first frames from the received data and call `do_inference_empty` with the same number at the end of a test, so no sample is lost.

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
The bitwidths can be passed to `InterfaceRunner` as well. Reading the header of a DUT (128 bit) needs a `bitwidth_data` which divides 128 (e.g. 8, 16 or 32). The Verilog templates and the test cases are tested with the default values only.

### Checking the implementation
1. Create the classes from the template and fill the methods of the handler.
2. Start with the echo test. The test routine only uses the DUTs, which are reported by `get_dut_config`, and only runs the cases from the experiment settings (`config/Config_Exp.yaml`). Therefore, `get_dut_config` should be the first function that is tested on the real device.
3. Tests without a board are possible with a handler, which returns the bytes from an own model. `LoopbackHandler` in `elasticai/fpga_testing/runner/interface_runner_test.py` is an example.

## Tests of this repository
```bash
uv run pytest -m "not hardware and not simulation"   # Fast tests without hardware and simulator
uv run pytest -m simulation                          # Simulations with cocotb (needs Icarus Verilog)
```
The tests write into the folder `temp_test` of the project, which is deleted at the start and the end of each test session. The tests of the board templates (`template/<board>/<board>_test.py`) copy the design with the cocotb tests into this folder and run the copied runner (`echo` and `led`). They are not part of the package and are not copied into your project.
