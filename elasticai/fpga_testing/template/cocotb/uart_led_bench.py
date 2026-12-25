from functools import partial

import cocotb
from cocotb_funcs import (
    build_frame,
    clk_cycles,
    frame_bits,
    led_is_on,
    start_clock_and_reset,
    uart_cycles_per_bit,
    uart_transmission,
)

CMD_CNTL = 0

ADR_LED_SET = 0b000100
ADR_LED_TOGGLE = 0b001000

# Address and data of the control register, state of the LED afterwards
LED_SEQUENCE = [
    (ADR_LED_SET, 1, True),
    (ADR_LED_SET, 0, False),
    (ADR_LED_SET, 1, True),
    (ADR_LED_SET, 0, False),
    (ADR_LED_TOGGLE, 0, True),
    (ADR_LED_TOGGLE, 0, False),
    (ADR_LED_TOGGLE, 0, True),
    (ADR_LED_TOGGLE, 0, False),
]


@cocotb.test()
async def top_module(dut):
    frame = partial(build_frame, bits=frame_bits(dut))
    cycles_per_bit = uart_cycles_per_bit(dut)

    dut.UART_RX.value = 1
    await start_clock_and_reset(dut)

    for adr, data, state_led in LED_SEQUENCE:
        await uart_transmission(dut, frame(CMD_CNTL, adr, data), cycles_per_bit)
        assert led_is_on(dut) == state_led

    await clk_cycles(dut, cycles_per_bit)
