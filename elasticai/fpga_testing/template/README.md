# Verilog Template: Protocol and Header

`middleware.v` translates the frames of the host into the control of the DUTs in `test_dut.v`. In Python, the frames are
created by `VerilogProtocol`.

## Frame
A frame has `2 + A + D` bits, the MSB is sent first. `A` is `BITWIDTH_ADR` (at least 5), `D` is `BITWIDTH_DATA` (8 or 16). It
is filled with zeros in front of `CMD` to complete bytes.

|                | CMD           | ADR           | DATA        |
|----------------|---------------|---------------|-------------|
| General        | `[A+D+1:A+D]` | `[A+D-1:D]`   | `[D-1:0]`   |
| A = 6, D = 16  | `[23:22]`     | `[21:16]`     | `[15:0]`    |

The answer is sent with the **next** frame. It contains `CMD` and `ADR` of the request. `DATA` is the word of the header for
`CMD = 3`, for all other commands the value of the DUT at this address.

## Commands

| CMD | Name           | ADR                | DATA      | Function                           |
|-----|----------------|--------------------|-----------|------------------------------------|
| 0   | `REG_DUT_CNTL` | control bits       | see below | Controls LED and DUT               |
| 1   | `REG_DUT_WR`   | address in the DUT | value     | Writes a value into the DUT        |
| 2   | `REG_DUT_RD`   | address in the DUT | 0         | Reads a value from the DUT         |
| 3   | `REG_HEADER`   | number of the word | 0         | Reads header and status of the DUT |

Each bit of `ADR` is one function of `REG_DUT_CNTL`:

| ADR bit (value) | Name         | DATA                | Function                                                      |
|-----------------|--------------|---------------------|---------------------------------------------------------------|
| 0 (1)           | `DO_TEST`    | 0                   | Starts the DUT (ignored while it is busy)                     |
| 1 (2)           | `SEL_DUT`    | `DATA[6:1]` = slot  | Selects the DUT (from 0), the other DUTs are in reset         |
| 2 (4)           | `CH_LED`     | `DATA[0]` = state   | Sets the LED                                                  |
| 3 (8)           | `TOGGLE_LED` | 0                   | Toggles the LED                                               |

After a reset the first DUT is selected and the LED is off. Slot 63 is no DUT: all DUTs are in reset then.
The header and the data of a slot without a DUT are not defined.

## Header and status
`REG_HEADER` reads `HEAD_INFO` (144 bit) in words with `D` bits, the lowest word first. All further addresses deliver 0.

| Bits        | ADR (D = 16) | ADR (D = 8) | Content                                                                |
|-------------|--------------|-------------|------------------------------------------------------------------------|
| `[37:0]`    | 0 to 2       | 0 to 4      | `DATA_HEAD` of the skeleton, see below                                 |
| `[43:38]`   | 2            | 4, 5        | Number of DUTs                                                         |
| `[61:44]`   | 2, 3         | 5 to 7      | Clock cycles of the last run (0 = no result, all ones = overflow)      |
| `[63:62]`   | 3            | 7           | Not used (0)                                                           |
| `[127:64]`  | 4 to 7       | 8 to 15     | ID of the DUT                                                          |
| `[131:128]` | 8            | 16          | Status: bit 0 = busy, 1 = done, 2 = overflow of the clock cycles, 3 = module ready |
| `[143:132]` | 8            | 16, 17      | Number of results since the selection or reset (modulo 4096)           |

`DATA_HEAD` (38 bit), from the MSB: type of the DUT (4, see `ConfigurationID`), number of inputs (12), number of outputs (12),
bitwidth of the inputs (5) and bitwidth of the outputs (5).
