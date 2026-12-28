import os
from collections.abc import Generator
from contextlib import contextmanager
from hashlib import sha1
from math import ceil
from pathlib import Path
from time import monotonic, sleep
from typing import Any

from elasticai.fpga_testing import get_path_to_project

TOP_MODULE = "TOP_MODULE"
BITSTREAM_JOBS = ("oss", "vivado")
_CLOCK_PORT = "CLK_SYS"


def build_bitstream(
    design_dir: Path,
    build_dir: Path,
    device: str,
    package: str,
    freq: float,
    jobs: str = "oss",
    timeout: float | None = None,
) -> Path:
    """Building the bitstream of a design with the package fpga-build-tools

    "oss" uses OssJobs with the OSS CAD Suite in the home directory (~/oss-cad-suite). Without it, yosys and nextpnr have to
    be on the PATH. AMD FPGAs also need openXC7, so run it in the devenv shell.
    "vivado" uses VivadoJobs: Vivado in a local Docker container, only for AMD FPGAs.
    :param design_dir:  Folder with the Verilog files and the constraints, the top module is TOP_MODULE
    :param build_dir:   Folder for the bitstream, the reports and the logs
    :param device:      DEVICE of the FPGA (e.g. UP5K, or AMD)
    :param package:     PACKAGE of the FPGA (e.g. sg48), for AMD the part (e.g. xc7s15ftgb196-2)
    :param freq:        Target frequency in MHz (Vivado uses the constraints of the .xdc file)
    :param jobs:        Job manager which builds: "oss" or "vivado"
    :param timeout:     Maximum duration of the build in seconds [Default: 600 for oss, 1800 for vivado]
    :return:            Path to the bitstream
    :raises ValueError:    If the job manager is unknown or cannot build for this FPGA
    :raises RuntimeError:  If the build tools are missing or the build fails
    """
    if jobs not in BITSTREAM_JOBS:
        raise ValueError(f"Unknown job manager '{jobs}', use one of {BITSTREAM_JOBS}")
    if jobs == "vivado":
        if device != "AMD":
            raise ValueError(
                f"Vivado builds only for AMD FPGAs, the board has a {device}: use the job manager 'oss'"
            )
        return _build_with_vivado(design_dir, build_dir, package, freq, timeout or 1800.0)
    return _build_with_oss(design_dir, build_dir, device, package, freq, timeout or 600.0)


@contextmanager
def _oss_cad_suite_on_path() -> Generator[None]:
    """The runner takes the tools from the PATH: the OSS CAD Suite in the home directory comes first, if it is installed"""
    path = os.environ.get("PATH", "")
    tools = Path.home() / "oss-cad-suite" / "bin"
    if tools.is_dir():
        os.environ["PATH"] = f"{tools}{os.pathsep}{path}"
    try:
        yield
    finally:
        os.environ["PATH"] = path


def _build_with_oss(
    design_dir: Path, build_dir: Path, device: str, package: str, freq: float, timeout: float
) -> Path:
    from fpga_build_tools import OssJobs

    name = "design"
    runner = OssJobs(jobs_dir=build_dir / "oss_jobs")
    # The queue belongs to this test only, so its runner can be restarted and stopped
    with _oss_cad_suite_on_path():
        exit_code = runner.start(restart=True).wait()
    if exit_code != 0:
        raise RuntimeError(
            "The build runner did not start, it needs make and the OSS CAD Suite in ~/oss-cad-suite or on the PATH"
        )
    try:
        runner.submit(name, design_dir.resolve(), TOP_MODULE, device=device, package=package, freq=freq)
        _wait_for_job(runner, name, build_dir, timeout)
    finally:
        runner.stop()
    return build_dir / f"{TOP_MODULE}.{'bit' if device == 'AMD' else 'bin'}"


def _build_with_vivado(design_dir: Path, build_dir: Path, part: str, freq: float, timeout: float) -> Path:
    from fpga_build_tools import VivadoJobs

    # The queue of Vivado is shared by all projects: a running runner is neither restarted nor stopped
    runner = VivadoJobs()
    if runner.start().wait() != 0:
        raise RuntimeError("The Vivado runner did not start, check Docker and VIVADO_HOME")
    # Same name in each run (without the temporary folder), so a failed job is replaced and does not stay in the queue
    test = [str(get_path_to_project()), *build_dir.parts[-3:]]
    name = f"hw_{sha1('/'.join(test).encode()).hexdigest()[:12]}"
    runner.submit(
        name,
        design_dir.resolve(),
        TOP_MODULE,
        part=part,
        period=1000.0 / freq,
        mode="full",
        clock_port=_CLOCK_PORT,
        TIMEOUT_MIN=str(ceil(timeout / 60)),
    )
    _wait_for_job(runner, name, build_dir, timeout)
    runner.clear(name)
    return build_dir / f"{TOP_MODULE}.bit"


def _wait_for_job(runner: Any, name: str, build_dir: Path, timeout: float) -> None:
    deadline = monotonic() + timeout
    while (status := runner.job_status(name)) in ("submitted", "running"):
        if monotonic() > deadline:
            raise RuntimeError(f"The build took longer than {timeout} s")
        sleep(1)
    runner.fetch(name, build_dir)
    if status != "done":
        raise RuntimeError(f"The build {status}, see the logs in {build_dir}")
