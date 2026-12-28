from unittest.mock import MagicMock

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

    def fpga_transfer_data(self, data: bytes) -> bytes:
        self.sent += data
        return bytes(data)


class DummyRunner(InterfaceRunner):
    """Device without FPGA for the tests of the experiments and routines (the header is set by the test)"""

    _device_mode: int = 0

    def __init__(self, host: str = "auto") -> None:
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


def create_runner(**kwargs) -> tuple[InterfaceRunner, LoopbackHandler]:
    handler = LoopbackHandler()
    return InterfaceRunner(handler, **kwargs), handler


def test_open_and_close() -> None:
    dut, _ = create_runner()
    dut.open()
    assert dut.is_active
    dut.close()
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
    dut.open()
    dut.get_dut_config(1)
    assert handler.active


def test_get_dut_configs_returns_the_used_slots() -> None:
    assert list(DummyRunner().get_dut_configs()) == [0]


def test_do_reset_uses_the_reset_of_the_board() -> None:
    handler = MagicMock()
    InterfaceRunner(handler).do_reset()
    handler.fpga_do_logic_reset.assert_called_once_with()


def test_do_reset_without_reset_line() -> None:
    with pytest.raises(NotImplementedError, match="LoopbackHandler"):
        create_runner()[0].do_reset()


def test_control_frames_are_sent() -> None:
    dut, handler = create_runner()
    dut.select_device_for_testing(1)
    dut.set_led_fpga(True)
    dut.toggle_led_fpga()
    assert handler.sent == b"\x02\x00\x02\x04\x00\x01\x08\x00\x00"


def test_split_into_packets() -> None:
    rslt = create_runner()[0]._split_into_packets(bytes(range(15)))
    assert rslt == [b"\x00\x01\x02\x03\x04\x05", b"\x06\x07\x08\t\n\x0b", b"\x0c\r\x0e"]


@pytest.mark.parametrize("num_delay", [0, 1, 2])
def test_transmit_removes_the_delayed_frames(num_delay: int) -> None:
    dut, handler = create_runner(num_delay_messages=num_delay)
    answer, duration = dut._transmit(bytes(range(12)), is_signed=True)
    # The loopback has no delay: the first answers are removed and the empty frames are at the end
    assert answer == [258, 1029, 1800, 2571][num_delay:] + [0] * num_delay
    assert handler.sent == bytes(range(12)) + bytes(3 * num_delay)
    assert duration >= 0


class StatusHandler(LoopbackHandler):
    """Answering each status request with the next status word (16 bit data, delay of one frame)"""

    def __init__(self, *status: int) -> None:
        super().__init__()
        self.status = list(status)

    def fpga_transfer_data(self, data: bytes) -> bytes:
        self.sent += data
        status = self.status.pop(0) if len(self.status) > 1 else self.status[0]
        return bytes(4) + status.to_bytes(2, "big") + bytes(max(0, len(data) - 6))


def test_wait_until_ready_returns_the_last_status() -> None:
    status = InterfaceRunner(StatusHandler(1, 1, 2)).wait_until_ready()
    assert (status.is_busy, status.is_done) == (False, True)


def test_wait_until_ready_with_timeout() -> None:
    with pytest.raises(TimeoutError):
        InterfaceRunner(StatusHandler(1)).wait_until_ready(timeout=0.0)


def test_read_data_removes_the_delayed_frame() -> None:
    dut, handler = create_runner()
    assert dut.read_data(3, adr_start=2) == [0, 0, 0]
    protocol = dut._protocol
    assert handler.sent == b"".join(protocol.read(adr) for adr in (2, 3, 4)) + protocol.empty()


def test_run_inference_writes_starts_waits_and_reads() -> None:
    handler = StatusHandler(1, 1, 1, 2)  # write, start, busy, done
    dut = InterfaceRunner(handler)
    dut.run_inference([-1], num_outputs=2, is_signed=True)
    protocol = dut._protocol
    status = protocol.status_request(1)
    read = protocol.read(0) + protocol.read(1) + protocol.empty()
    assert handler.sent == protocol.write(0, 0xFFFF) + protocol.trigger() + 2 * status + read


def test_run_inference_without_result() -> None:
    with pytest.raises(RuntimeError, match="no result"):
        InterfaceRunner(StatusHandler(0)).run_inference([1])


def test_start_stop_and_write_data() -> None:
    dut, handler = create_runner()
    dut.select_device_for_testing(3)
    dut.write_data([-1], is_signed=True)
    dut.start()
    dut.stop()
    protocol = dut._protocol
    select, deselect = protocol.select_dut(3), protocol.select_dut(63)
    assert handler.sent == select + protocol.write(0, 0xFFFF) + protocol.trigger() + deselect + select
