# Framework for Hardware Characterization
This Python package provides APIs for handling the measurement devices within the IES laboratory incl. automated results analysis.
This is also part of the elastic AI ecosystem for deploying deep learning techniques on heterogeneous platform (MCU+FPGA/ASIC). 

## Using the package release in other Repos
The package is not on PyPI, it is added from GitHub:
```bash
uv add "elasticai-hw-measurements @ git+https://github.com/es-ude/elastic-ai.hw-measurements.git"
```
An example is given in this [Python file](example/data_analysis.py).

The base package covers the FPGA testing and the data processing. The build scripts for the FPGAs are in the package
[fpga-build-tools](https://github.com/AErbsloeh/fpga_build_tools), which uv installs as well. Two extras add the rest:

| Extra         | Needed for                                                              |
|---------------|-------------------------------------------------------------------------|
| `instruments` | the drivers of the lab devices and the UART of the Arty A7 (`pyserial`, `pyvisa`, `pyvisa-py`, `rsinstrument`) |
| `simulation`  | the cocotb simulation (`elasticai.fpga_testing.simulation`, `cocotb`)   |

```bash
uv add "elasticai-hw-measurements[instruments,simulation] @ git+https://github.com/es-ude/elastic-ai.hw-measurements.git"
```
A fixed version is used with the tag at the end of the address (e.g. `.git@v0.7.3`), a newer one is loaded with
`uv lock --upgrade-package elasticai-hw-measurements` and `uv sync`.

The next step is the README of the sub-package, see [Structure](#structure).

## Installation
### Python for Developing
We recommended to install all python packages for using this API with a virtual environment (venv). Therefore, we also recommend to `uv` ([Link](https://docs.astral.sh/uv/)) package manager. `uv` is not a standard package installed on your OS. 
After installation, you can put-in ``uv sync`` into a terminal and the venv will be builded with installing all packages.

We also recommend to use ``devenv``.

## Structure
This repo includes two sub-packages:
- Testing Verilog code on real FPGA ([Link to Readme](elasticai/fpga_testing/README.md))
- Testing analog components of your system ([Link to Readme](elasticai/hw_measurements/README.md))