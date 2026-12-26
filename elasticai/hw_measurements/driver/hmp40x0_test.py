import math
import re

import numpy as np
import pytest

from elasticai.hw_measurements.driver import DriverHMP40X0

from .system_test_base import DriverSystemTest


class TestHMP40X0(DriverSystemTest):
    driver_class = DriverHMP40X0

    def create_driver(self, device_id: str) -> DriverHMP40X0:
        model = re.search(r"HMP40(\d)0", device_id)
        assert model is not None, f"Unknown model: {device_id}"
        return DriverHMP40X0(num_ch=int(model[1]))

    @pytest.fixture(params=range(4), ids=lambda channel: f"CH{channel + 1}")
    def channel(self, request: pytest.FixtureRequest, device: DriverHMP40X0) -> int:
        if request.param >= len(device.SetCH):
            pytest.skip("The HMP4030 has three channels")
        assert self.query(device, "OUTP:GEN?") in ("0", "OFF"), "The output has to be off"
        return request.param

    def test_channel_parameter(self, device: DriverHMP40X0, channel: int) -> None:
        device.ch_set_parameter(channel, volt=1.5, cur=0.1)
        assert float(self.query(device, "VOLT?")) == pytest.approx(1.5, abs=1e-3)
        assert float(self.query(device, "CURR?")) == pytest.approx(0.1, abs=1e-3)

    def test_measurement(self, device: DriverHMP40X0, channel: int) -> None:
        voltage, current = device.ch_read_parameter(channel)
        assert math.isfinite(voltage) and math.isfinite(current)
        info = device.SetCH[channel]
        assert (info.VoltageSense, info.CurrentSense) == (voltage, current)

    def test_arbitrary_waveform(self, device: DriverHMP40X0) -> None:
        # Only transferred to the device, it is not started
        time = np.full(8, 0.1)
        device.afg_set_waveform(0, voltage=np.linspace(0, 1, 8), current=time, time=time, num_cycles=1)
        assert device.SetCH[0].ChannelUsedAFG

    def test_output_is_off(self, device: DriverHMP40X0) -> None:
        device.output_deactivate()
        assert self.query(device, "OUTP:GEN?") in ("0", "OFF")
