from dataclasses import dataclass
from functools import partial
from pathlib import Path

import pytest

from elasticai.fpga_testing import ExperimentCase, get_path_to_project
from elasticai.fpga_testing.definitions import ConfigurationDUT, ConfigurationID
from elasticai.fpga_testing.runner.interface_runner_test import DummyRunner
from elasticai.hw_measurements import read_measurement

from . import routine
from .routine import run_embedded_test


@pytest.fixture(scope="module", autouse=True)
def path(isolated_project) -> None:
    # Own project folder in temp_test, so the folder "runs" of the project stays untouched
    get_path_to_project("runs").mkdir(parents=True, exist_ok=True)


@pytest.mark.parametrize("dut_type", list(set(ConfigurationID) - set(routine.CASES)))
def test_types_without_case(capsys, dut_type: ConfigurationID) -> None:
    dut = DummyRunner
    dut.set_dut_mode(dut, dut_type)

    assert run_embedded_test(device=dut, show_plots=False) == []
    assert f"({dut_type.name}) in slot 1, it is skipped" in capsys.readouterr().out
    with pytest.raises(NotImplementedError, match=f"{dut_type.name}.*cases"):
        run_embedded_test(device=dut, selected_dut=[dut_type], show_plots=False)


@pytest.mark.slow
def test_embedded_echo_test() -> None:
    dut = DummyRunner
    dut.set_dut_mode(dut, ConfigurationID.Echo)

    path2test = run_embedded_test(device=dut, show_plots=False)[-1]
    assert "echo" in path2test.as_posix()
    assert path2test.is_dir()
    assert (path2test / "results_echo.h5").exists()


@pytest.mark.slow
def test_embedded_ram_test() -> None:
    dut = DummyRunner
    dut.set_dut_mode(dut, ConfigurationID.RAM)

    path2test = run_embedded_test(device=dut, show_plots=False)[-1]
    assert "ram" in path2test.as_posix()
    assert path2test.is_dir()
    assert (path2test / "results_ram.h5").exists()


@pytest.mark.slow
def test_embedded_mult_test() -> None:
    dut = DummyRunner
    dut.set_dut_mode(dut, ConfigurationID.MULT)

    path2test = run_embedded_test(device=dut, show_plots=False)[-1]
    assert "mult" in path2test.as_posix()
    assert path2test.is_dir()
    assert (path2test / "results_mult.h5").exists()


class TwoSlotRunner(DummyRunner):
    def get_dut_config(self, num_target: int) -> ConfigurationDUT:
        return ConfigurationDUT(
            bitwidth_input=8,
            bitwidth_output=8,
            dut_type={1: ConfigurationID.Echo, 2: ConfigurationID.Filters}.get(num_target, 0),
            num_duts=2,
            num_inputs=1,
            num_outputs=1,
        )


def test_slot_of_the_selected_type_is_used(monkeypatch) -> None:
    used_slots = list()

    class RecordingCase:
        def __init__(self, device, slot: int) -> None:
            used_slots.append(slot)

        def run(self, block_plot: bool = False):
            return None

    monkeypatch.setitem(routine.CASES, ConfigurationID.Filters, RecordingCase)
    monkeypatch.setitem(routine.CASES, ConfigurationID.Echo, RecordingCase)
    run_embedded_test(device=TwoSlotRunner, show_plots=False)
    assert used_slots == [1, 2]
    run_embedded_test(device=TwoSlotRunner, selected_dut=[ConfigurationID.Filters], show_plots=False)
    assert used_slots == [1, 2, 2]


def test_host_is_handed_over() -> None:
    hosts = list()

    class HostRunner(TwoSlotRunner):
        def __init__(self, host: str) -> None:
            super().__init__(host)
            hosts.append(host)

    run_embedded_test(device=HostRunner, host="COM7", selected_dut=[], show_plots=False)
    assert hosts == ["COM7"]


@dataclass
class OwnSettings:
    gain: int = 2


class OwnCase(ExperimentCase[OwnSettings]):
    name = "own"

    def __init__(
        self, device, slot: int, samples: list[int], settings: OwnSettings | None = None
    ) -> None:
        super().__init__(device, slot, settings)
        self.samples = samples

    def default_settings(self) -> OwnSettings:
        return OwnSettings()

    def measure(self) -> dict:
        assert self.device.is_active
        return {"data_out": [self.settings.gain * value for value in self.samples]}

    def check(self, result: dict) -> bool:
        return result["data_out"] == [2, 4]

    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        assert not self.device.is_active


def test_own_case_with_further_data(capsys) -> None:
    dut = DummyRunner
    dut.set_dut_mode(dut, ConfigurationID.NeuralNetworks)

    path = run_embedded_test(
        device=dut,
        selected_dut=[],
        show_plots=False,
        cases={ConfigurationID.NeuralNetworks: partial(OwnCase, samples=[1, 2])},
    )[-1]

    data = read_measurement(path / "results_own.h5")[0]
    assert list(data["data_out"]) == [2, 4]
    assert data["clock_cycles"] == 0
    assert data["passed"]
    assert "own (slot 1): passed" in capsys.readouterr().out


def test_own_settings_of_a_case() -> None:
    assert OwnCase(DummyRunner(), 1, samples=[]).settings == OwnSettings(gain=2)
    assert OwnCase(DummyRunner(), 1, samples=[], settings=OwnSettings(gain=3)).settings.gain == 3


def test_case_without_measure_and_stimuli() -> None:
    class EmptyCase(OwnCase):
        measure = ExperimentCase.measure

    with pytest.raises(NotImplementedError, match="stimuli"):
        EmptyCase(DummyRunner(), 1, samples=[]).run()
