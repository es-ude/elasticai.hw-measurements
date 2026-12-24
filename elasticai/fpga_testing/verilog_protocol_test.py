import pytest

from elasticai.fpga_testing.definitions import ProtocolRegisterID, StatusDUT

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


def test_decode_header_separates_clock_cycles_from_the_other_fields() -> None:
    protocol = VerilogProtocol(bitwidth_data=16, bitwidth_adr=6)
    value = (0xA5 << 64) | (0xFFFFF << 44) | (3 << 38) | (4 << 34) | (8 << 5) | 16
    words = [(value >> (16 * adr)) & 0xFFFF for adr in reversed(range(8))]
    answer = protocol.empty() * 2 + b"".join(protocol.write(0, word) for word in words)

    result = protocol.decode_header(answer)

    assert (result.dut_id, result.clock_cycles) == (0xA5, 0xFFFFF)
    assert (result.num_duts, result.dut_type) == (3, 4)
    assert (result.bitwidth_input, result.bitwidth_output) == (8, 16)


@pytest.mark.parametrize("value, expected", [(1, 2**15), (15, 2**1), (16, 1)])
def test_get_scaling_value(value: int, expected: int) -> None:
    assert VerilogProtocol(bitwidth_data=16).get_data_scaling_value(value) == expected


@pytest.mark.parametrize("value", [0, 18])
def test_get_scaling_value_outofrange(value: int) -> None:
    with pytest.raises(ValueError):
        VerilogProtocol(bitwidth_data=16).get_data_scaling_value(value)


def test_stop_uses_its_own_control_bit() -> None:
    assert VerilogProtocol(bitwidth_data=16, bitwidth_adr=6).stop() == bytes([0b00010000, 0, 0])


@pytest.mark.parametrize("bitwidth_data, first_adr", [(8, 16), (16, 8), (32, 4)])
def test_status(bitwidth_data: int, first_adr: int) -> None:
    protocol = VerilogProtocol(bitwidth_data=bitwidth_data, bitwidth_adr=6)
    num_words = 32 // bitwidth_data
    words = [protocol.header(first_adr + idx) for idx in range(num_words)]
    assert protocol.status_request(num_delay=1) == b"".join(words) + protocol.empty()

    value = (0x1234 << 16) | 0b1110
    mask = 2**bitwidth_data - 1
    answer = [protocol.empty()] + [
        protocol.write(0, (value >> (idx * bitwidth_data)) & mask) for idx in range(num_words)
    ]
    assert protocol.decode_status(b"".join(answer)) == StatusDUT(
        is_busy=False, is_done=True, is_overflow=True, is_mod_ready=True, num_results=0x1234
    )


@pytest.mark.parametrize("bitwidth, num_words", [(0, 1), (8, 1), (12, 2), (24, 3)])
def test_values_with_several_words(bitwidth: int, num_words: int) -> None:
    protocol = VerilogProtocol(bitwidth_data=8, bitwidth_adr=14)
    values = [-3, 100, -128]
    frames = protocol.write_values(values, adr_start=4, bitwidth=bitwidth, is_signed=True)
    assert len(protocol.split(frames)) == 3 * num_words
    assert protocol.split(frames)[0] == protocol.write(4, 0xFD)  # Lowest word first
    assert len(protocol.split(protocol.read_values(3, bitwidth=bitwidth))) == 3 * num_words

    extended = b"".join(
        protocol.write(0, (value >> (8 * word)) & 0xFF) for value in values for word in range(num_words)
    )
    assert protocol.decode_values(extended, bitwidth, is_signed=True) == values


def test_value_which_is_too_large() -> None:
    with pytest.raises(OverflowError):
        VerilogProtocol(bitwidth_data=8, bitwidth_adr=14).write_values(
            [2048], bitwidth=12, is_signed=True
        )
