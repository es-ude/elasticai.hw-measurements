import pytest

from .definitions import ProtocolRegisterID
from .verilog_protocol import VerilogProtocol


@pytest.mark.parametrize(
    "data, adr, expected", [(16, 6, 3), (8, 6, 2), (12, 6, 3), (16, 8, 4), (32, 6, 5)]
)
def test_num_bytes(data: int, adr: int, expected: int) -> None:
    assert VerilogProtocol(bitwidth_data=data, bitwidth_adr=adr).num_bytes == expected


def test_frame_default() -> None:
    assert VerilogProtocol()._frame(ProtocolRegisterID.Header, 10, 2) == b"\xca\x00\x02"


def test_frame_is_padded_with_zeros_in_front() -> None:
    frames = VerilogProtocol(bitwidth_data=12, bitwidth_adr=6)
    assert frames.write(adr=1, data=0xABC) == ((1 << 18) | (1 << 12) | 0xABC).to_bytes(3, "big")


def test_negative_data_does_not_change_cmd_and_adr() -> None:
    frames = VerilogProtocol()
    frame = frames.write(adr=3, data=-2, is_signed=True)
    assert frame == b"\x43\xff\xfe"
    assert frames.parse(frame, is_signed=True) == -2
    assert frames.parse(frame) == 65534


@pytest.mark.parametrize(
    "adr, data, is_signed", [(64, 0, False), (0, 65536, False), (0, -1, False), (0, 32768, True)]
)
def test_frame_out_of_range(adr: int, data: int, is_signed: bool) -> None:
    with pytest.raises(OverflowError):
        VerilogProtocol()._frame(ProtocolRegisterID.Write, adr, data, is_signed)


def test_commands() -> None:
    frames = VerilogProtocol()
    assert frames.empty() == b"\x00\x00\x00"
    assert frames.trigger() == b"\x01\x00\x00"
    assert frames.select_dut(1) == b"\x02\x00\x02"
    assert frames.set_led(True) == b"\x04\x00\x01"
    assert frames.toggle_led() == b"\x08\x00\x00"
    assert frames.read(2) == b"\x82\x00\x00"
    assert frames.header(1) == b"\xc1\x00\x00"


def test_split() -> None:
    assert VerilogProtocol().split(bytes(range(6))) == [b"\x00\x01\x02", b"\x03\x04\x05"]


@pytest.mark.parametrize("bitwidth_data", [8, 16, 32])
@pytest.mark.parametrize("num_delay", [0, 1, 3])
def test_header_request_and_decode(bitwidth_data: int, num_delay: int) -> None:
    header = (
        (0xFEDC_BA98_7654_3210 << 64)
        | (3 << 38)
        | (2 << 34)
        | (4000 << 22)
        | (3000 << 10)
        | (12 << 5)
        | 14
    )
    protocol = VerilogProtocol(bitwidth_data=bitwidth_data)
    frames = protocol.split(protocol.header_request(1, num_delay))
    assert frames[0] == protocol.select_dut(1)

    # Model of the FPGA: header frames are answered with the word of the address, delayed by num_delay frames
    answer = [protocol.empty()] * num_delay
    for frame in frames:
        adr = (int.from_bytes(frame, "big") >> bitwidth_data) % 2**protocol.bitwidth_adr
        answer.append(protocol.write(adr, (header >> (adr * bitwidth_data)) % 2**bitwidth_data))
    result = protocol.decode_header(b"".join(answer[: len(frames)]), num_delay)
    assert (result.num_duts, result.dut_type, result.num_inputs) == (3, 2, 4000)
    assert (result.num_outputs, result.bitwidth_input, result.bitwidth_output) == (3000, 12, 14)
    assert result.dut_id == 0xFEDC_BA98_7654_3210
