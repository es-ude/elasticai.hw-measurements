import pytest

from ..definitions import ConfigurationDUT
from ..interface_handler import InterfaceHandler
from .interface_runner import InterfaceRunner


class LoopbackHandler(InterfaceHandler):
    """Returning the sent bytes"""

    def __init__(self) -> None:
        self.active = False
        self.sent = bytes()

    @property
    def is_active(self) -> bool:
        return self.active

    def open(self) -> None:
        self.active = True

    def close(self) -> None:
        self.active = False

    def transfer(self, data: bytes) -> bytes:
        self.sent += data
        return bytes(data)


class DummyRunner(InterfaceRunner):
    """Device without FPGA for the tests of the experiments and routines (the header is set by the test)"""

    _device_mode: int = 0

    def __init__(self, com_port: str = "AUTOCOM") -> None:
        super().__init__(LoopbackHandler(), num_delay_messages=0)

    def set_dut_mode(self, dut_mode: int) -> None:
        self._device_mode = dut_mode

    def get_dut_config(self, num_target: int) -> ConfigurationDUT:
        return ConfigurationDUT(
            bitwidth_input=8,
            bitwidth_output=8,
            dut_type=self._device_mode,
            num_duts=1,
            num_inputs=2,
            num_outputs=1,
        )

    def select_device_for_testing(self, num_dut: int) -> None:
        pass

    def set_led_fpga(self, state: bool) -> None:
        pass

    def do_inference_empty(self, num_cycles: int) -> bytes:
        return bytes(b"dly" * num_cycles)


def create_runner(**kwargs) -> tuple[InterfaceRunner, LoopbackHandler]:
    handler = LoopbackHandler()
    return InterfaceRunner(handler, **kwargs), handler


@pytest.mark.parametrize("value, expected", [(1, 2**15), (15, 2**1)])
def test_get_scaling_value(value: int, expected: int) -> None:
    assert create_runner()[0].get_data_scaling_value(value) == expected


@pytest.mark.parametrize("value", [0, 18])
def test_get_scaling_value_outofrange(value: int) -> None:
    with pytest.raises(ValueError):
        create_runner()[0].get_data_scaling_value(value)


def test_open_and_close() -> None:
    dut, _ = create_runner()
    dut.open_serial()
    assert dut.is_active
    dut.close_serial()
    assert not dut.is_active


def test_get_dut_config_opens_and_closes() -> None:
    dut, handler = create_runner()
    dut.get_dut_config(1)
    assert not handler.active
    # Selection of the DUT, the eight words of the 128 bit header (high word first) and one frame for the delay
    words = b"".join(bytes((0xC0 + adr, 0x00, 0x00)) for adr in [7, 6, 5, 4, 3, 2, 1, 0, 0])
    assert handler.sent == b"\x02\x00\x02" + words


def test_get_dut_config_keeps_open_connection() -> None:
    dut, handler = create_runner()
    dut.open_serial()
    dut.get_dut_config(1)
    assert handler.active


def test_get_dut_configs_returns_the_used_slots() -> None:
    assert list(DummyRunner().get_dut_configs()) == [1]


def test_control_frames_are_sent() -> None:
    dut, handler = create_runner()
    dut.select_device_for_testing(1)
    dut.set_led_fpga(True)
    dut.toggle_led_fpga()
    assert handler.sent == b"\x02\x00\x02\x04\x00\x01\x08\x00\x00"


@pytest.mark.parametrize("num_delay", [0, 1, 3])
def test_get_slicing_position(num_delay: int) -> None:
    assert create_runner(num_delay_messages=num_delay)[0].get_slicing_position == num_delay


def test_slice_data_for_transmit() -> None:
    rslt = create_runner()[0].slice_data_for_transmission(bytes(range(15)))
    assert rslt == [b"\x00\x01\x02\x03\x04\x05", b"\x06\x07\x08\t\n\x0b", b"\x0c\r\x0e"]


def test_slice_data_from_transmit() -> None:
    data = bytes(range(12))
    assert create_runner(num_delay_messages=0)[0].slice_data_from_transmission(data, True) == [
        258,
        1029,
        1800,
        2571,
    ]
    assert create_runner(num_delay_messages=2)[0].slice_data_from_transmission(data, True) == [1800, 2571]


def test_do_inference() -> None:
    data = bytes(range(15))
    assert create_runner()[0].do_inference(data) == data


@pytest.mark.parametrize("value", [0, 1, 2, 100])
def test_do_inference_empty(value: int) -> None:
    dut, handler = create_runner()
    assert dut.do_inference_empty(value) == bytes(3 * value)
    assert handler.sent == bytes(3 * value)
