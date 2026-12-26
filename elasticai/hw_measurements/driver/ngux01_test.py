import math
import re

import pytest

from elasticai.hw_measurements.driver import DriverNGUX01

from .system_test_base import DriverSystemTest


class TestNGUX01(DriverSystemTest):
    driver_class = DriverNGUX01

    @pytest.mark.parametrize("quantity", ["voltage", "current", "power", "energy"])
    def test_measurement(self, device: DriverNGUX01, quantity: str) -> None:
        assert math.isfinite(getattr(device, f"get_measurement_{quantity}")())

    @pytest.mark.parametrize("value", [6, 20])
    def test_voltage_range(self, device: DriverNGUX01, value: int) -> None:
        assert not device.set_voltage_range(value)
        assert device.get_voltage_range() == pytest.approx(value)

    @pytest.mark.parametrize("value", [0.01, 0.1, 2])
    def test_current_range(self, device: DriverNGUX01, value: float) -> None:
        assert not device.set_current_range(value)
        assert device.get_current_range() == pytest.approx(value)

    @pytest.mark.parametrize("value", [0.00001, 0.001, 0.01, 0.1, 2])
    def test_current_readback_range(self, device: DriverNGUX01, value: float) -> None:
        assert not device.set_current_readback_range(value)
        assert float(self.query(device, "SENS:CURR:RANG?")) == pytest.approx(value)

    @pytest.mark.parametrize(
        "function, value, command",
        [
            ("set_voltage", 1.5, "VOLT?"),
            ("set_voltage", -1.5, "VOLT?"),
            ("set_current", 0.05, "CURR?"),
            ("set_output_impedance", 1.0, "OUTP:IMP?"),
        ],
    )
    def test_source_parameter(
        self, device: DriverNGUX01, function: str, value: float, command: str
    ) -> None:
        getattr(device, function)(value)
        assert float(self.query(device, command)) == pytest.approx(value, abs=1e-4)

    def test_current_limits(self, device: DriverNGUX01) -> None:
        device.set_current_limits(-0.02, 0.03)
        assert float(self.query(device, "CURR:ALIM?")) == pytest.approx(0.03, abs=1e-4)
        assert float(self.query(device, "CURR:ALIM:LOW?")) == pytest.approx(-0.02, abs=1e-4)

    @pytest.mark.parametrize("mode, answer", [(1, "SINK"), (2, "SOUR"), (0, "AUTO")])
    def test_output_mode(self, device: DriverNGUX01, mode: int, answer: str) -> None:
        device.set_output_mode(mode)
        assert self.query(device, "OUTP:MODE?").upper().startswith(answer)

    def test_output_is_off(self, device: DriverNGUX01) -> None:
        device.output_deactivated()
        assert self.query(device, "OUTP:GEN?") in ("0", "OFF")

    @pytest.mark.parametrize("rate", [0.1, 1, 10, 50, 250, 500])
    def test_fastlog_sample_rate(self, device: DriverNGUX01, rate: float) -> None:
        assert not device.set_fastlog_sample_rate(rate)
        assert device.get_fastlog_sample_rate() == pytest.approx(rate)

    def test_fastlog_duration(self, device: DriverNGUX01) -> None:
        device.set_fastlog_duration(5)
        assert device.get_fastlog_duration() == 5

    @pytest.mark.parametrize("state", [True, False])
    def test_fastlog_trigger(self, device: DriverNGUX01, state: bool) -> None:
        device.set_fastlog_triggered(state)
        assert device.get_fastlog_triggered() is state

    def test_fastlog_is_not_running(self, device: DriverNGUX01) -> None:
        assert not device.is_fastlog_running()
        assert device.event_handler(device.is_fastlog_finished, lambda text: text, "done") == "done"

    def test_usb_stick_state(self, device: DriverNGUX01) -> None:
        assert device.is_usb_connected() != device.is_usb_disconnected()
        assert not device.has_usb_switched_state()

    def test_system_time(self, device: DriverNGUX01, capsys: pytest.CaptureFixture) -> None:
        device.do_get_system_time()
        device.do_get_system_runtime()
        assert re.search(
            r"System time: \d\d:\d\d,\d\d\nActual runtime: [\d.]+ sec", capsys.readouterr().out
        )

    @pytest.mark.parametrize(
        "function, value",
        [
            ("set_voltage_range", 5),
            ("set_current_range", 1),
            ("set_current_readback_range", 1),
            ("set_fastlog_sample_rate", 5),
        ],
    )
    def test_invalid_argument(self, device: DriverNGUX01, function: str, value: float) -> None:
        assert getattr(device, function)(value) is True
