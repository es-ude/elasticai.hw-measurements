import math

import pytest

from elasticai.hw_measurements.driver import DriverDMM6500

from .system_test_base import DriverSystemTest


class TestDMM6500(DriverSystemTest):
    driver_class = DriverDMM6500

    @pytest.mark.parametrize(
        "function", ["get_voltage", "get_current", "get_2wire_resistance", "get_4wire_resistance"]
    )
    def test_measurement(self, device: DriverDMM6500, function: str) -> None:
        assert math.isfinite(getattr(device, function)())

    @pytest.mark.parametrize(
        "mode, polarity",
        [("VOLT", "DC"), ("VOLT", "AC"), ("CURR", "DC"), ("CURR", "AC"), ("RES", ""), ("FRES", "")],
    )
    def test_measurement_mode(self, device: DriverDMM6500, mode: str, polarity: str) -> None:
        device.set_measurement_mode(mode, polarity)
        assert self.query(device, ":SENS:FUNC?").strip('"').startswith(mode)
        assert math.isfinite(device.read_value())

    @pytest.mark.parametrize("polarity, value", [("DC", 0.1), ("DC", 1000), ("AC", 0.1), ("AC", 750)])
    def test_voltage_range(self, device: DriverDMM6500, polarity: str, value: float) -> None:
        assert not device.set_voltage_range(value, polarity)
        assert float(self.query(device, f":SENS:VOLT:{polarity}:RANG?")) == pytest.approx(value)

    @pytest.mark.parametrize("polarity, value", [("DC", 1e-5), ("DC", 3), ("AC", 1e-3), ("AC", 3)])
    def test_current_range(self, device: DriverDMM6500, polarity: str, value: float) -> None:
        assert not device.set_current_range(value, polarity)
        assert float(self.query(device, f":SENS:CURR:{polarity}:RANG?")) == pytest.approx(value)

    @pytest.mark.parametrize("value", [10, 10**8])
    def test_2wire_resistance_range(self, device: DriverDMM6500, value: int) -> None:
        assert not device.set_2wire_resistance_range(value)
        assert float(self.query(device, ":SENS:RES:RANG?")) == pytest.approx(value)

    @pytest.mark.parametrize("compensation, max_range", [(True, 10**4), (False, 10**8), ("AUTO", 10**8)])
    def test_4wire_resistance_range(
        self, device: DriverDMM6500, compensation: bool | str, max_range: int
    ) -> None:
        assert not device.set_4wire_offset_compensation(compensation)
        assert not device.set_4wire_resistance_range(max_range)
        assert float(self.query(device, ":SENS:FRES:RANG?")) == pytest.approx(max_range)
        assert device.set_4wire_resistance_range(10 * max_range)

    @pytest.mark.parametrize(
        "function",
        [
            "set_voltage_range",
            "set_current_range",
            "set_2wire_resistance_range",
            "set_4wire_resistance_range",
        ],
    )
    def test_automatic_range(self, device: DriverDMM6500, function: str) -> None:
        assert not getattr(device, function)("AUTO")

    @pytest.mark.parametrize(
        "function, args",
        [
            ("set_voltage_range", (5,)),
            ("set_voltage_range", (1000, "AC")),
            ("set_current_range", (5,)),
            ("set_current_range", (1, "XX")),
            ("set_2wire_resistance_range", (1,)),
            ("set_2wire_resistance_range", (50,)),
            ("set_4wire_offset_compensation", ("ON",)),
        ],
    )
    def test_invalid_argument(self, device: DriverDMM6500, function: str, args: tuple) -> None:
        assert getattr(device, function)(*args) is True
