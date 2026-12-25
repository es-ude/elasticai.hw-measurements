from functools import partial

import cocotb
from cocotb_funcs import (
    build_frame,
    clk_cycles,
    frame_bits,
    led_is_on,
    spi_transmission,
    start_clock_and_reset,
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
    dut.SPI_CSN.value = 1
    dut.SPI_MOSI.value = "Z"
    dut.SPI_SCLK.value = 0
    await start_clock_and_reset(dut)

    for adr, data, state_led in LED_SEQUENCE:
        await spi_transmission(dut, frame(CMD_CNTL, adr, data))
        assert led_is_on(dut) == state_led

    await clk_cycles(dut, 16)
