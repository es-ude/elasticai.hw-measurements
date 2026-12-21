# Framework for Hardware Characterization 
This Python package provides APIs for testing Verilog code on FPGAs. This repo includes templates for different devices and Python code in order to test them.
This is also part of the elasticAI ecosystem for deploying deep learning techniques on heterogeneous platform (MCU+FPGA/ASIC). 

## Contents
| Module | Content |
|--------|---------|
| `elasticai.fpga_testing.copy_design` | Functions for copying the design files, the cocotb tests and the skeletons of a board into your project |
| `elasticai.fpga_testing.runner` | Test routines for running the test cases on a device (`run_embedded_test`) and the interface `InterfaceRunner` for the device API |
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
The file `test_dut.v` (module `TEST_ENVIRONMENT`) is copied together with the design. It connects the protocol of the board with the DUT slots and delivers a 32 bit header per DUT (number of DUTs, DUT type, number of inputs/outputs and their bitwidths), which is read by `get_dut_config`. The template contains the Echo skeleton in slot 1 (`SKELETON_ECHO`). All other slots are unused.

Further skeletons are copied into a folder with `copy_skeleton`. The file is named `skeleton_<name>_<id>.v`. It has to be instantiated in `test_dut.v` as the next DUT:
```python
from pathlib import Path
from elasticai.fpga_testing.copy_design import TargetsSkeleton, copy_skeleton

copy_skeleton(name=TargetsSkeleton.FILTER, num_id=2, dest=Path("designs/dut"))
```
Available skeletons: `FILTER`, `ROM`, `RAM`, `MATH_MULT` and `MATH_MAC`. The DUT type in the header decides which test case runs on the device (`ConfigurationID`):

| DUT type | ID | Test case on the computer |
|----------|----|---------------------------|
| Echo | 1 | `run_echo_on_target` |
| ROM (LUT) | 2 | `run_rom_test_on_target` |
| RAM | 3 | `run_ram_test_on_target` |
| Math | 4 | `run_math_on_target` |
| Filters | 5 | `run_filter_on_target` (Bode plot) |
| Event windower, elasticAI.creator DNN, processing pipeline | 6 - 8 | not implemented (raise `NotImplementedError`) |

## Running the tests on the device
`run_embedded_test(device=MyDevice)` (see below for the device class) reads the header of all DUTs and runs the test cases of those DUTs, which are available on the device and are listed in `selected_dut` of the file `config/Config_Exp.yaml`. The file contains `com_port` (`AUTOCOM` as default) and `selected_dut`. It is created with default values at the first run, as well as the settings of each test case (`config/Config_<id>_<case>.yaml`). The folder `config` and the folder `runs` are created by `init_project_folder()`. The results of each run are saved in `runs/<date>_<time>_<case>_<id>`: the plots and the data as HDF5 file `results_<case>.h5` (with the settings of the test case as attribute). The files can be read with `read_measurement(path, load_settings=True)` from `elasticai.hw_measurements` (the same format as the measurements of the DAQ systems). Lists of arrays with different lengths (e.g. one waveform per frequency) are returned as lists.

## Integrating your own device API
The test routines (`run_embedded_test`) do not talk to a board directly. They use a device class, which is derived from `InterfaceRunner` (`elasticai.fpga_testing.InterfaceRunner`). This is the only interface a device API has to follow. The example `example/fpga_testing_arty7.py` implements it for the Arty A7 with a UART. The following template is a starting point for your own device (e.g. a microcontroller, which forwards the frames to the FPGA). Methods, which are not implemented yet, raise a `NotImplementedError`:

```python
from elasticai.fpga_testing import ConfigurationDUT, InterfaceRunner, run_embedded_test


class MyDevice(InterfaceRunner):
    def __init__(self, com_port: str = "AUTOCOM") -> None:
        # num_delay_messages: Number of answer frames, which the device delays (see "Delayed answers")
        super().__init__(com_port=com_port, num_delay_messages=0)
        # Open your own handle here (serial port, USB, SPI bridge, ...)

    @property
    def is_active(self) -> bool:
        raise NotImplementedError("True if the communication is open")

    def do_reset(self) -> None:
        raise NotImplementedError("Resetting the device (may be empty)")

    def open_serial(self) -> None:
        raise NotImplementedError("Opening the communication")

    def close_serial(self) -> None:
        raise NotImplementedError("Closing the communication")

    def get_dut_config(self, num_target: int) -> ConfigurationDUT:
        raise NotImplementedError("Reading the header, returning self._process_dut_config(value)")

    def select_device_for_testing(self, num_dut: int) -> None:
        raise NotImplementedError("Sending self._get_bytes_dut_selection(num_dut) to the device")

    def set_led_mcu(self, state: bool) -> None:
        raise NotImplementedError("Switching the LED of the MCU (may be empty)")

    def set_led_fpga(self, state: bool) -> None:
        raise NotImplementedError("Switching the LED of the FPGA (may be empty)")

    def toggle_led_fpga(self) -> None:
        raise NotImplementedError("Toggling the LED of the FPGA (may be empty)")

    def do_inference(self, data: bytes) -> bytes:
        raise NotImplementedError("Sending the frames and returning the received bytes")

    def do_inference_empty(self, num_cycles: int) -> bytes:
        raise NotImplementedError("Sending num_cycles empty frames and returning the received bytes")


if __name__ == "__main__":
    run_embedded_test(device=MyDevice, show_plots=False)
```
The class itself (not an object) is handed over. The routine creates it with `device(com_port=...)`, where `com_port` is taken from the experiment settings (`config/Config_Exp.yaml`). Therefore, the constructor must accept the keyword `com_port`.

### Data frames
All commands and data are exchanged in frames with 24 bit (3 byte), which are the same for all boards: `CMD (2 bit) | ADR (6 bit) | DATA (16 bit)`. The register of `CMD` is `Control` (0), `Write` (1), `Read` (2) or `Header` (3) (`ProtocolRegisterID`). `InterfaceRunner` provides the helper functions for building and decoding them, so you do not have to handle the bits on your own:

| Helper | Function |
|--------|----------|
| `_data_to_hex(reg, adr, data, is_signed)` | Building one frame |
| `_data_from_hex(frame, is_signed)` | Extracting the data of one frame |
| `slice_data_to_packet_size(data)` | Splitting a byte array into single frames |
| `_get_bytes_dut_selection(num_dut)` | Frame for selecting a DUT (`Control`, address 2) |
| `_process_dut_config(value)` | Decoding the 32 bit header into `ConfigurationDUT` |

### Methods to implement
The following methods are abstract, so Python refuses to create a class without them:

| Method | Task |
|--------|------|
| `is_active` (property) | `True` if the communication is open. `do_inference` is only called then. |
| `open_serial()` / `close_serial()` | Opening and closing the communication. They are called around every test run. |
| `do_reset()` | Resetting the device (may be empty) |
| `get_dut_config(num_target)` | Reading the header of the DUT with the number `num_target` and returning it as `ConfigurationDUT`. `get_dut_configs()` of the base class calls it for all DUTs (`num_duts` is read from DUT 0). |
| `select_device_for_testing(num_dut)` | Selecting the DUT for the next test. Send `_get_bytes_dut_selection(num_dut)` to the device. |
| `set_led_mcu(state)` / `set_led_fpga(state)` / `toggle_led_fpga()` | Switching the LEDs (may be empty, if the board has none). `Control` frame, address 4 for the FPGA LED, address 8 for toggling. |
| `do_inference(data)` | Sending the bytes (frames of the test data) and returning the received bytes of the answer |
| `do_inference_empty(num_cycles)` | Sending `num_cycles` empty frames (`reg=0, adr=0, data=0`) and returning the answer. It is used for getting the last samples, which are still in the pipeline of the device. |

### Delayed answers
If the device answers some frames later than it received them (e.g. the first answers are header frames), pass the number of these frames as `num_delay_messages` to `super().__init__`. The routines remove these first frames from the received data (`get_slicing_position`) and call `do_inference_empty` with the same number at the end of a test, so no sample is lost.

### Checking the implementation
1. Create the class from the template and fill the methods.
2. Start with the echo test. The test routine only uses the DUTs, which are reported by `get_dut_config`, and only runs the cases from the experiment settings (`config/Config_Exp.yaml`). Therefore, `get_dut_config` should be the first function that is tested on the real device.
3. Tests without a board are possible with a device class, which returns the frames from an own model. `DummyRunner` in `elasticai/fpga_testing/runner/interface_runner_test.py` is an example.

## Tests of this repository
```bash
uv run pytest -m "not hardware and not simulation"   # Fast tests without hardware and simulator
uv run pytest -m simulation                          # Simulations with cocotb (needs Icarus Verilog)
```
The tests write into the folder `temp_test` of the project, which is deleted at the start and the end of each test session. The tests of the board templates (`template/<board>/<board>_test.py`) copy the design with the cocotb tests into this folder and run the copied runner (`echo` and `led`). They are not part of the package and are not copied into your project.
