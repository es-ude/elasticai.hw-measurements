import pytest

from elasticai.hw_measurements.driver import DriverRTM3004
from elasticai.hw_measurements.units import NEGATIVE, NEUTRAL, POSITIVE

from .system_test_base import DriverSystemTest


class TestRTM3004(DriverSystemTest):
    """The output of the generator stays off and no file is written. fra_freq_start() and fra_freq_stop() are not
    tested, the driver describes them as broken"""

    driver_class = DriverRTM3004

    @pytest.mark.parametrize(
        "function, args, command, value",
        [
            ("scale_vertical", (0.5,), "CHAN:SCAL?", 0.5),
            ("scale_horizontal", (1e-3,), "TIM:SCAL?", 1e-3),
            ("gen_frequency", (12_500.0,), "WGEN:FREQ?", 12_500.0),
            ("gen_amplitude", (1.5,), "WGEN:VOLT?", 1.5),
            ("gen_offset", (0.25,), "WGEN:VOLT:OFFS?", 0.25),
            ("dig_threshold", (1.5, 0), "DIG0:THR?", 1.5),
            ("trig_delay", (0.001,), "TRIG:B:DEL?", 0.001),
            ("trig_b_trigger_count", (3,), "TRIG:B:EVEN:COUN?", 3),
            ("trig_level", (0.1, 1), "TRIG:A:LEV1?", 0.1),
        ],
    )
    def test_value_is_set(
        self, device: DriverRTM3004, function: str, args: tuple, command: str, value: float
    ) -> None:
        assert not getattr(device, function)(*args)
        assert float(self.query(device, command)) == pytest.approx(value)

    @pytest.mark.parametrize(
        "function, args, command, answer",
        [
            ("trig_a_mode", ("NORMAL",), "TRIG:A:MODE?", "NORM"),
            ("trig_a_mode", ("AUTO",), "TRIG:A:MODE?", "AUTO"),
            ("trig_b_mode", ("EVENT",), "TRIG:B:MODE?", "EVEN"),
            ("trig_b_mode", ("DELAY",), "TRIG:B:MODE?", "DEL"),
            ("trig_edge_coupling", ("AC",), "TRIG:A:EDGE:COUP?", "AC"),
            ("trig_edge_coupling", ("DC",), "TRIG:A:EDGE:COUP?", "DC"),
            ("trig_source", ("CH2",), "TRIG:A:SOUR?", "CH2"),
            ("trig_source", ("CH1",), "TRIG:A:SOUR?", "CH1"),
            ("trig_edge_direction", (NEGATIVE,), "TRIG:A:EDGE:SLOP?", "NEG"),
            ("trig_edge_direction", (NEUTRAL,), "TRIG:A:EDGE:SLOP?", "EITH"),
            ("trig_edge_direction", (POSITIVE,), "TRIG:A:EDGE:SLOP?", "POS"),
        ],
    )
    def test_mode_is_set(
        self, device: DriverRTM3004, function: str, args: tuple, command: str, answer: str
    ) -> None:
        assert not getattr(device, function)(*args)
        assert self.query(device, command).upper().startswith(answer)

    @pytest.mark.parametrize(
        "function, args",
        [
            *[
                ("gen_function", (name,))
                for name in ("SINE", "SQUARE", "RAMP", "DC", "PULSE", "CARDINAL", "ARBITRARY")
            ],
            ("gen_preset", ()),
            ("gen_disable", ()),
            *[("dig_technology", (tech, 0)) for tech in ("TTL", "ECL", "CMOS", "MAN")],
            ("dig_enable", (1,)),
            ("dig_disable", (1,)),
            *[("dig_hysteresis", (level, 0)) for level in ("SMALL", "MEDIUM", 2)],
            ("trig_event_mode", (True,)),
            ("trig_event_mode", (False,)),
            ("trig_find_level", ()),
            ("trig_edge_lowpass", (True, False)),
            *[("trig_edge_noisereject", (level,)) for level in ("SMALL", "M", 3, "AUTO")],
            ("trig_export_source", ("CH1",)),
            ("trig_export_on_trigger", (False,)),
            ("fra_enter", ()),
            ("fra_input_channel", (1,)),
            ("fra_exit", ()),
        ],
    )
    def test_setting_is_accepted(self, device: DriverRTM3004, function: str, args: tuple) -> None:
        assert not getattr(device, function)(*args)

    @pytest.mark.parametrize(
        "function, args",
        [
            ("scale_vertical", (11,)),
            ("scale_horizontal", (51,)),
            ("gen_function", ("XX",)),
            ("gen_amplitude", (7,)),
            ("gen_offset", (6,)),
            ("dig_technology", ("XX", 0)),
            ("dig_threshold", (1, 16)),
            ("dig_enable", (3,)),
            ("dig_disable", (3,)),
            ("dig_hysteresis", ("XX", 0)),
            ("trig_a_mode", ("XX",)),
            ("trig_b_mode", ("XX",)),
            ("trig_source", ("CH5",)),
            ("trig_source", ("EXT", 2)),
            ("trig_edge_noisereject", ("XX",)),
            ("trig_edge_coupling", ("XX",)),
            ("trig_edge_direction", (2,)),
            ("trig_level", (0, 6)),
            ("trig_export_source", ("XX",)),
            ("fra_input_channel", (5,)),
        ],
    )
    def test_invalid_argument(self, device: DriverRTM3004, function: str, args: tuple) -> None:
        assert getattr(device, function)(*args) is True

    def test_live_test_command(self, device: DriverRTM3004) -> None:
        assert "RTM" in device.test("*IDN?")
