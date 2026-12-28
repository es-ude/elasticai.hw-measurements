# Hardware tests with pytest

`hardware_test_fixture` is the counterpart of `cocotb_test_fixture` for a real board: one test creates the design from the
Verilog template, builds the bitstream (package [fpga-build-tools](https://github.com/AErbsloeh/fpga_build_tools)),
flashes it and runs a testbench with the `InterfaceRunner` of the board. Supported board: elasticAI.env6-mini.

## Example

```python
import pytest

from elasticai.fpga_testing import InterfaceRunner


def echo_bench(device: InterfaceRunner, values: list[int]) -> None:
    """Testbench: gets the InterfaceRunner of the board and the data of the test"""
    device.select_device_for_testing(0)  # slot 0 is the echo of the template
    for value in values:
        device.write_data([value])
        device.start()
        device.wait_until_ready()
        assert device.read_data(1) == [value]


@pytest.mark.hardware
@pytest.mark.parametrize("values", [[0, 1, 0x7FFF, 0xFFFF]])
def test_echo(hardware_test_fixture, values):
    hardware_test_fixture.build()  # creates the design and the bitstream
    hardware_test_fixture.run(echo_bench)  # flashes it and runs the testbench
```

The fixture is registered in the `conftest.py` of the project root (already done in this repository):

```python
pytest_plugins = ["elasticai.fpga_testing.on_device.hardware_pytest"]
```

The testbench is a normal function without a decorator. It gets the parameters of `pytest.mark.parametrize` and the values
of `write()` as arguments, the names have to match. So instead of `parametrize` this works too:

```python
hardware_test_fixture.write({"values": [1, 2, 3]})
```

## Functions of `HardwareTestFixture`

### Changing the design (before `build()`)
All of them return the fixture, so the calls can be chained. After one of them `build()` has to be called again.

| Function | Effect |
|----------|--------|
| `add_skeleton(kind, parameters=None)` | Skeleton as further DUT, see below |
| `add_srcs(file, ...)` | Further files, e.g. the modules used by the skeleton which was added before. A file with the same name as one of the design replaces it |
| `set_parameter(name, value, file="top_module.v")` | Default of a `parameter` of a file of the design (not of a `localparam`) |
| `set_design(design)` | Template of a board (`TargetsDevice`) or a `Path` with an own design, a relative one belongs to the project, e.g. `Path("designs")` [Default: `TargetsDevice.ENV6_MINI`] |
| `set_board(board, design=None)` | Other board, a class derived from `HardwareBoard` [Default: `Env6MiniBoard`], optionally with its design |
| `set_jobs("oss" \| "vivado")` | Job manager which builds the bitstream |

### Building and running

| Function | Effect | Returns |
|----------|--------|---------|
| `create_design()` | Creates the design with its ID, without building | Folder of the design |
| `build()` | `create_design()` and building the bitstream (once per design and test session) | Path of the bitstream |
| `run(bench)` | Flashes the bitstream of `build()`, checks the ID and calls `bench(device, **data)`. Does not build | Value of `bench` |
| `write({"name": value})` | Further arguments of the testbench, nothing is written to the FPGA | The fixture |

### Attributes

| Attribute | Content |
|-----------|---------|
| `board`, `jobs` | Board and job manager of the test |
| `artifact_dir` | Temporary folder of the test. Only if the test fails, it is copied into `build_hw/<module>/<test>` of the project |
| `design_dir` | Design of the test, created again by `create_design()` and `build()` |
| `design_id` | Hash of the Verilog files (after `create_design()`) |

`run()` compares the content of the flash with the bitstream before the testbench starts, so a test never runs on an old
bitstream. The flash is only written if its content differs. Each design is only built once per session (`design_id`).

## Adding skeletons

```python
from elasticai.fpga_testing.copy_design import TargetsSkeleton

hardware_test_fixture.add_skeleton(TargetsSkeleton.MULT, {"BITWIDTH_IN": 8})
hardware_test_fixture.add_srcs("my_designs/mult_signed.v")  # module MULT_SIGNED, used by the skeleton
hardware_test_fixture.build()
hardware_test_fixture.run(mult_bench)  # own testbench, which selects slot 1
```

- The types are `ram`, `mult`, `mac` (`TargetsSkeleton` or the
  name as string).
- These skeletons contain a placeholder for the DUT (marked with `JUST REPLACE HERE`). Its module is not part of this
  package and has to be added with `add_srcs()`, otherwise the build fails.
- An own skeleton is given as `Path`. Its ports have to be the ones of the skeletons in `template/skeleton`.
- Each skeleton gets its own folder, named by slot and type like `00_echo`: `01_mult` has the skeleton and all files of the
  following `add_srcs()`. Files added before the first skeleton are in `dut`. A file which is used by two skeletons is only
  in the folder of the first one, otherwise its module would be defined twice.
- The ID (hash) of a skeleton only needs its folder: `update_skeleton_ids(hardware_test_fixture.design_dir / "01_mult")`.
  With shared files use the complete `design_dir`.
- The echo of the template has slot 0, the added skeletons get the slots 1, 2, ... in the order of the calls.
- `BITWIDTH_SYS` and `BITWIDTH_ADR` are set from the test environment, other parameters keep their default.

`add_skeleton()` instantiates the skeleton in `test_dut.v` and increments `NUM_DUT` there. The number of DUTs is only
defined in this file (`localparam`): the selection `SEL` has a fixed width of 6 bits, so `top_module.v` and the middleware
do not depend on it. The host reads it from the header with `get_dut_configs()`. A design has at most 63 DUTs, a selected
slot behind `NUM_DUT` has no valid header.

## Own test cases for `run_embedded_test`

`run_embedded_test` tests the DUTs which are already on the board. The type of a DUT (`ConfigurationID` in its header)
selects the test case. Types without a case in this package, e.g. a network of elasticAI.creator, get an own one with the
argument `cases`. This package does not have to be changed for it. Ready-made cases are in elasticAI.creator (`NetworkCase`,
`RomCase`) and elasticAI.preprocessor (`PreprocessorCase`, `FilterCase`), a simple own one looks like this:

```python
from dataclasses import dataclass
from functools import partial

from elasticai.fpga_testing import ExperimentCase, run_embedded_test
from elasticai.fpga_testing.definitions import ConfigurationID


@dataclass
class NetworkSettings:
    timeout: float = 1.0


class NetworkCase(ExperimentCase[NetworkSettings]):
    name = "network"  # name of the result folder and file

    def __init__(self, device, slot, samples, reference, settings=None):
        super().__init__(device, slot, settings)
        self.samples = samples
        self.reference = reference

    def default_settings(self):
        return NetworkSettings()

    def measure(self):
        outputs = []
        for sample in self.samples:
            self.device.write_data(sample, bitwidth=self.header.bitwidth_input, is_signed=True)
            self.device.start()
            self.device.wait_until_ready(self.settings.timeout)
            outputs.append(
                self.device.read_data(
                    self.header.num_outputs, bitwidth=self.header.bitwidth_output, is_signed=True
                )
            )
        return {"data_out": outputs, "data_ref": self.reference}

    def check(self, result):  # optional, prints and saves "passed"
        return result["data_out"] == result["data_ref"]

    def plot(self, result, path, block_plot):
        pass
```

```python
from env6_mini_device import DeviceEnv6Mini  # host file of copy_design_files()

run_embedded_test(
    device=DeviceEnv6Mini,
    show_plots=False,
    cases={ConfigurationID.NeuralNetworks: partial(NetworkCase, samples=samples, reference=reference)},
)
```

- `samples` and `reference` are lists with the integer values of each run. `partial` hands them over, as `run_embedded_test`
  only passes `device` and `slot`.
- Types in `cases` are always tested, they need no entry in `selected_dut`.
- Other settings are handed over in the same way: `partial(NetworkCase, ..., settings=NetworkSettings(timeout=5.0))`.
- For a preprocessor use `ConfigurationID.Preprocessor` in the same way.

## Job manager
The bitstream is built with `OssJobs` (default) or `VivadoJobs` of fpga-build-tools, for all tests with
`pytest --hw-jobs=vivado` (or permanently with `addopts` in the `pyproject.toml`), for one test with `set_jobs("vivado")`.

| `--hw-jobs` | FPGA | Requirements |
|-------------|------|--------------|
| `oss` | iCE40 (env6-mini), AMD | OSS CAD Suite in `~/oss-cad-suite` (or on the `PATH`), for AMD the devenv shell with openXC7 |
| `vivado` | only AMD | Docker and Vivado, see the README of fpga-build-tools |

Multiplications use the DSP blocks of the FPGA. If it has too few of them, the environment variable `DSP=0` builds them with LUTs.

The env6-mini has an iCE40, so it can only be built with `oss`. For `vivado` a board class with `device="AMD"` and the
part as `package` is needed (not included yet). Its constraints (`.xdc`) define the clocks. The queue of Vivado is shared
by all projects: the tests neither restart nor stop a running runner.

## Running the tests of the template on the env6-mini
The file `template/env6_mini/env6_mini_hw_test.py` tests the ID, the echo, the status, the clock cycles and the reset. It
creates the design from the template in a temporary folder, the folder `designs` of a project is not used.
`copy_design_files()` copies the file into the folder `tests`, in a runtime it can be moved to `2_api`. Requirements:
- `make` and the OSS CAD Suite in `~/oss-cad-suite` (or `yosys`, `nextpnr-ice40` and `icepack` on the `PATH`)
- the folder `2_api` of [elasticai.runtime.ENv6mini](https://github.com/es-ude/elasticai.runtime.ENv6mini) (package `api`)
- an env6-mini on USB with a firmware with FPGA support

```bash
uv run --group hardware pytest env6_mini_hw_test.py  # in 2_api of the runtime
```
Without the package `api` these tests are skipped, e.g. in this repository. The folder of the project must not contain
spaces (restriction of `make`).
