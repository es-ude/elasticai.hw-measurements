import pytest

from elasticai.hw_measurements.driver import DriverMXO4X
from elasticai.hw_measurements.units import HIGH, LOW, NEGATIVE, NEUTRAL, OFF, POSITIVE

from .system_test_base import DriverSystemTest


class TestMXO4X(DriverSystemTest):
    """The outputs of the generators stay off, no analysis is started and no file is written"""

    driver_class = DriverMXO4X

    @pytest.fixture
    def fra(self, device: DriverMXO4X):
        yield device
        device.fra_exit()

    @pytest.mark.parametrize(
        "function, args, command, value",
        [
            ("gen_frequency", (12_500.0,), "WGEN1:FREQ?", 12_500.0),
            ("gen_frequency", (2_500.0, 2), "WGEN2:FREQ?", 2_500.0),
            ("gen_amplitude", (1.08,), "WGEN1:VOLT?", 1.0),  # corrected by the driver with 1 / 1.08
            ("gen_offset", (0.25,), "WGEN1:VOLT:OFFS?", 0.25),
            ("dig_threshold", (1.5, 2), "PBUS1:THR2?", 1.5),
            ("trig_level", (0.1, 1), "TRIG:EVEN1:LEV1?", 0.1),
            ("trig_edge_level", (0.5,), "TRIG:ANED:LEV?", 0.5),
            ("trig_delay", (0.001,), "TRIG:MEV:SEQ1:DEL?", 0.001),
            ("trig_b_trigger_count", (3,), "TRIG:MEV:SEQ1:COUN?", 3),
            ("trig_reset_event_timeout_time", (0.5,), "TRIG:MEV:SEQ:RES:TIM:TIME?", 0.5),
            ("export_manual_start", (-0.5,), "EXP:WAV:STAR?", -0.5),
            ("export_manual_stop", (0.5,), "EXP:WAV:STOP?", 0.5),
        ],
    )
    def test_value_is_set(
        self, device: DriverMXO4X, function: str, args: tuple, command: str, value: float
    ) -> None:
        assert not getattr(device, function)(*args)
        assert float(self.query(device, command)) == pytest.approx(value)

    @pytest.mark.parametrize(
        "function, args",
        [
            ("set_display_activation", (False,)),
            ("set_display_activation", (True,)),
            ("set_static_display_text", ("System test",)),
            *[
                ("gen_function", (name,))
                for name in ("SINE", "SQUARE", "RAMP", "DC", "PULSE", "CARDINAL", "CARDIAC", "GAUSS")
            ],
            *[("gen_function", (name,)) for name in ("LORENTZ", "EXP RISE", "EXP FALL", "ARBITRARY")],
            ("gen_preset", ()),
            ("gen_disable", ()),
            *[("dig_technology", (tech,)) for tech in (15, 25, 165, 125, 9, -13, 38, 20, 0)],
            ("dig_enable", (range(4),)),
            ("dig_disable", (0,)),
            ("dig_show_dig_signals", ()),
            ("dig_hide_dig_signals", ()),
            ("dig_show_bus", ()),
            ("dig_hide_bus", ()),
            *[("dig_hysteresis", (level,)) for level in ("NORMAL", "MEDIUM", 2)],
            ("dig_hysteresis_coupling", (True,)),
            *[
                ("dig_bus_data_format", (name,))
                for name in ("HEX", "OCT", "BIN", "ASCII", "SIGNED", "UNSIGNED")
            ],
            ("sshot_destination", ("CLIPBOARD",)),
            ("sshot_destination", ("FILE",)),
            ("sshot_file_format", ("JPG",)),
            ("sshot_file_format", ("PNG",)),
            ("sshot_invert_colours", (False,)),
            ("sshot_white_background", (True,)),
            ("sshot_include_signal_bar", (True,)),
            ("sshot_include_dialog_box", (False,)),
            ("trig_event_mode", (True,)),
            ("trig_event_mode", (False,)),
            *[("trig_source", (source,)) for source in ("C2", "EXT", "LINE", "C1")],
            ("trig_toggle_reset_event", (False,)),
            ("trig_toggle_reset_event_timeout", (False,)),
            *[("trig_sequence_type", (name,)) for name in ("ABR", "A")],
            *[("trig_edge_direction", (direction,)) for direction in (NEGATIVE, NEUTRAL, POSITIVE)],
            *[("trig_edge_coupling", (name,)) for name in ("AC", "DC", "DCLimit")],
            *[("trig_edge_filter", (name,)) for name in (LOW, HIGH, OFF)],
            *[("trig_edge_highpass", (cutoff,)) for cutoff in (5, 50)],
            *[("trig_edge_lowpass", (cutoff,)) for cutoff in (50, 50_000)],
            ("trig_edge_noisereject", (True,)),
            ("trig_find_level", ()),
            ("trig_export_on_trigger", (False,)),
            *[("export_scope", (name,)) for name in ("ALL", "CURSOR", "GATE", "MANUAL", "DISPLAY")],
            ("export_cursor_set", (1,)),
            ("export_sources", ("C1",)),
        ],
    )
    def test_setting_is_accepted(self, device: DriverMXO4X, function: str, args: tuple) -> None:
        assert not getattr(device, function)(*args)

    @pytest.mark.parametrize(
        "function, args, command, value",
        [
            ("fra_freq_start", (1_000.0,), "FRAN:FREQ:STAR?", 1_000.0),
            ("fra_freq_stop", (100_000.0,), "FRAN:FREQ:STOP?", 100_000.0),
            ("fra_generator_amplitude", (0.5,), "FRAN:GEN:AMPL?", 0.5),
        ],
    )
    def test_fra_value_is_set(
        self, fra: DriverMXO4X, function: str, args: tuple, command: str, value: float
    ) -> None:
        fra.fra_enter()
        getattr(fra, function)(*args)
        assert float(self.query(fra, command)) == pytest.approx(value)

    @pytest.mark.parametrize(
        "function, args",
        [
            ("fra_generator", (1,)),
            ("fra_input_channel", (1,)),
            ("fra_output_channel", (2,)),
            ("fra_repeat", (False,)),
            ("fra_autoscale", (True,)),
            ("fra_reset", ()),
            ("fra_wait_for_finish", ()),
        ],
    )
    def test_fra_setting_is_accepted(self, fra: DriverMXO4X, function: str, args: tuple) -> None:
        assert not getattr(fra, function)(*args)

    @pytest.mark.parametrize(
        "function, args",
        [
            ("gen_function", ("XX",)),
            ("gen_amplitude", (13,)),
            ("gen_offset", (6,)),
            ("gen_set_default_index", (3,)),
            ("dig_set_default_logic_group", (5,)),
            ("dig_technology", (1,)),
            ("dig_threshold", (9,)),
            ("dig_enable", (16,)),
            ("dig_hysteresis", ("XX",)),
            ("dig_bus_data_format", ("XX",)),
            ("sshot_set_default_config", (3,)),
            ("sshot_destination", ("XX",)),
            ("sshot_file_format", ("BMP",)),
            ("trig_source", ("C5",)),
            ("trig_sequence_type", ("XX",)),
            ("trig_level", (0, 5)),
            ("trig_edge_direction", (2,)),
            ("trig_edge_coupling", ("XX",)),
            ("trig_edge_filter", (2,)),
            ("trig_edge_highpass", (6,)),
            ("trig_edge_lowpass", (6,)),
            ("export_scope", ("XX",)),
            ("export_cursor_set", (3,)),
            ("export_sources", ("C5",)),
            ("export_set_filename", ("test.txt",)),
            ("fra_generator", (3,)),
            ("fra_input_channel", (5,)),
            ("fra_output_channel", (5,)),
        ],
    )
    def test_invalid_argument(self, device: DriverMXO4X, function: str, args: tuple) -> None:
        assert getattr(device, function)(*args) is True

    @pytest.mark.parametrize(
        "function_set, function_get",
        [
            ("gen_set_default_index", "gen_get_default_index"),
            ("dig_set_default_logic_group", "dig_get_default_logic_group"),
            ("sshot_set_default_config", "sshot_get_default_config"),
        ],
    )
    def test_default_index(self, device: DriverMXO4X, function_set: str, function_get: str) -> None:
        for index in (2, 1):
            assert not getattr(device, function_set)(index)
            assert getattr(device, function_get)() == index

    def test_active_sources(self, device: DriverMXO4X) -> None:
        assert device.is_source_active("C1")  # Channel 1 is on after the reset
        assert not device.is_source_active("C4")
        assert not device.is_source_active("C5")

    def test_bus_header(self, device: DriverMXO4X) -> None:
        assert len(device.dig_bus_header().split(",")) == 4

    def test_export_filename(self, device: DriverMXO4X) -> None:
        filename = "/home/storage/userData/system_test.csv"
        assert not device.export_set_filename(filename)
        assert device.export_get_filename() == filename

    def test_screenshot_filename(self, device: DriverMXO4X) -> None:
        filename = "/home/storage/userData/system_test.png"
        device.sshot_set_filename(filename)
        assert filename in device.sshot_get_filename()

    def test_command_stack(self, device: DriverMXO4X, capsys: pytest.CaptureFixture) -> None:
        device.get_id(do_print=False)
        device.view_cmd_stack(entries=1)
        assert "*IDN?" in capsys.readouterr().out
