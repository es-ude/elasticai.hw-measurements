//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     19.04.2023 21:15:14
// Last Change on:  25.12.2026
// Copied on: 	    §{date_copy_created}
// Module Name:     SPI middleware, translates the frames of the host into the control of the DUTs
// Target Devices:  FPGA
// Tool Versions:   1v0
// Dependencies:    None
//
// State: 	        Tested!
// Improvements:    None
// Comments:        BITWIDTH_DATA has to be a divisor of 32, BITWIDTH_ADR has to be at least 5
// Parameters:      BITWIDTH_DATA   --> Number of bits for data handling of the protocol
//                  BITWIDTH_ADR    --> Number of bits for address width
//                  BITWIDTH_CMDS   --> Number of bits for command
//////////////////////////////////////////////////////////////////////////////////
// Description of the implemented Data Protocol
// --------------------------------------------------- FRAME ---------------------------------------------------------
// A frame has 2 + A + D bits (A = BITWIDTH_ADR, D = BITWIDTH_DATA), the MSB is sent first.
//
//                      |       CMD        |      ADR       |     DATA     |
//      general         | [A+D+1 : A+D]    | [A+D-1 : D]    | [D-1 : 0]    |
//      A = 6, D = 16   | [23:22]  (2 bit) | [21:16] (6 bit)| [15:0] (16 bit)
//
//  CMD (2 bit)       | ADR (A bit)                          | DATA (D bit)       | Function
//  ------------------|--------------------------------------|--------------------|------------------------------------
//  0: REG_DUT_CNTL   | control bits, see below              | see below          | Controls LED and DUT
//  1: REG_DUT_WR     | address in the DUT                   | value              | Writes a value into the DUT
//  2: REG_DUT_RD     | address in the DUT                   | not used (0)       | Reads a value from the DUT
//  3: REG_HEADER     | number of the word, see below        | not used (0)       | Reads header and status of the DUT
//
//  REG_DUT_CNTL: each bit of ADR is one function, the bits ADR[A-1:5] are not used (0)
//  ADR bit (value)   | Name                                 | DATA               | Function
//  ------------------|--------------------------------------|--------------------|------------------------------------
//  ADR[0]  (1)       | DO_TEST                              | not used (0)       | Starts the DUT (ignored while busy)
//  ADR[1]  (2)       | SEL_DUT                              | DATA[6:1] = slot   | Selects the DUT (0 = no DUT)
//  ADR[2]  (4)       | CH_LED                               | DATA[0] = state    | Sets the LED
//  ADR[3]  (8)       | TOGGLE_LED                           | not used (0)       | Toggles the LED
//  ADR[4]  (16)      | DO_STOP                              | not used (0)       | Stops the DUT with a reset
//
//  REG_HEADER: words with D bits of HEAD_INFO, the lowest word first (content: see test_dut.v)
//  Bits of HEAD_INFO | ADR for D = 16                       | ADR for D = 8      | Content
//  ------------------|--------------------------------------|--------------------|------------------------------------
//  [127:0]           | 0 ... 7                              | 0 ... 15           | Header (ID, clock cycles, sizes, ...)
//  [143:128]         | 8                                    | 16, 17             | Status (busy, done, overflow, mod_rdy)
//  [159:144]         | 9                                    | 18, 19             | Number of results
//  All further addresses deliver 0
//
// Answer: It is sent with the NEXT frame and contains CMD and ADR of the request. DATA is the word of the header for
//         REG_HEADER, for all other commands the value of the DUT at this address
// -------------------------------------------------------------------------------------------------------------------

module SPI_MIDDLEWARE#(
    parameter integer BITWIDTH_CMDS = 2,
    parameter integer BITWIDTH_ADR = 6,
    parameter integer BITWIDTH_DATA = 16
)(
    // Global signals
    input wire                              CLK_SYS,
    input wire                              RSTN,
    // Control lines between middlware and FIFO
    input wire                              FIFO_RDY,
    input wire [BITWIDTH_CMDS+BITWIDTH_ADR+BITWIDTH_DATA-1:0] FIFO_DIN,
    output reg [BITWIDTH_CMDS+BITWIDTH_ADR+BITWIDTH_DATA-1:0] FIFO_DOUT,
    // Output signals
    output reg                              LED_CONTROL,
    output wire                             DUT_DO_TEST,
    output wire                             DUT_DO_STOP,
    output reg [5:0]                        DUT_SEL,
    output reg [BITWIDTH_DATA-1:0]          DUT_DIN,
    input wire [BITWIDTH_DATA-1:0]          DUT_DOUT,
    output reg [BITWIDTH_ADR-1:0]           DUT_ADR,
    output reg                              DUT_RnW,
    input wire [159:0]                      DUT_HEADER
);
    localparam integer REG_DUT_CNTL = 0, REG_DUT_WR = 1, REG_DUT_RD = 2, REG_HEADER = 3;

    reg [1:0] shift_drdy;
    reg [1:0] shift_test;
    reg [1:0] shift_stop;
    reg [1:0] shift_answer;
    reg [BITWIDTH_CMDS-1:0] last_cmds;
    reg trigger_test;
    reg trigger_stop;
    wire do_update_data;
    wire [BITWIDTH_CMDS-'d1:0] sel_cmds;
    wire [BITWIDTH_ADR-'d1:0] sel_adr;
    wire [BITWIDTH_DATA-'d1:0] sel_data;

    // --- Slicing header information
    localparam NUM_HEAD_TRANSMISSION = 160 / BITWIDTH_DATA;
    localparam BITWIDTH_HEAD_ADR = $clog2(NUM_HEAD_TRANSMISSION);
    wire [BITWIDTH_DATA-'d1:0] data_head_send [NUM_HEAD_TRANSMISSION-'d1:0];
    genvar i1;
    for(i1 = 0; i1 < NUM_HEAD_TRANSMISSION; i1 = i1 + 1) begin
        assign data_head_send[i1] = DUT_HEADER[i1* BITWIDTH_DATA+:BITWIDTH_DATA];
    end

    // The number of words is no power of two: addresses behind the last word deliver zeros
    wire [BITWIDTH_DATA-1:0] head_word;
    assign head_word = (DUT_ADR < NUM_HEAD_TRANSMISSION) ? data_head_send[DUT_ADR[BITWIDTH_HEAD_ADR-1:0]] : 'd0;

    // --- Data handler for Test module
    assign do_update_data = shift_drdy[0] && ~shift_drdy[1];
    assign DUT_DO_TEST = shift_test[0] ^ shift_test[1];
    assign DUT_DO_STOP = shift_stop[0] ^ shift_stop[1];
    assign sel_cmds = (FIFO_RDY) ? FIFO_DIN[(BITWIDTH_DATA+BITWIDTH_ADR)+:BITWIDTH_CMDS] : 'd0;
    assign sel_adr = (FIFO_RDY) ? FIFO_DIN[BITWIDTH_DATA+:BITWIDTH_ADR] : 'd0;
    assign sel_data = (FIFO_RDY) ? FIFO_DIN[0+:BITWIDTH_DATA] : 'd0;

    // --- Implemented data protocol
    // The answer is built two cycles after the update of DUT_ADR, so it contains the data of this address (also with a
    // synchronous RAM). This is the last cycle before the DUT reacts to DUT_DO_TEST
    always@(posedge CLK_SYS) begin
        if(~RSTN) begin
            shift_drdy <= 2'd3;
            shift_test <= 2'd0;
            shift_stop <= 2'd0;
            shift_answer <= 2'd0;
            last_cmds <= 'd0;
            FIFO_DOUT <= 'd0;

            LED_CONTROL <= 1'd1;
            trigger_test <= 1'd0;
            trigger_stop <= 1'd0;
            DUT_SEL <= 'd0;
            DUT_RnW <= 1'd1;
            DUT_ADR <= 'd0;
            DUT_DIN <= 'd0;
        end else begin
            shift_drdy <= {shift_drdy[0], FIFO_RDY};
            shift_test <= {shift_test[0], trigger_test};
            shift_stop <= {shift_stop[0], trigger_stop};
            shift_answer <= {shift_answer[0], do_update_data};
            last_cmds <= (do_update_data) ? sel_cmds : last_cmds;
            FIFO_DOUT <= (shift_answer[1]) ? {last_cmds, DUT_ADR, ((last_cmds == REG_HEADER) ? head_word : DUT_DOUT)} : FIFO_DOUT;

            LED_CONTROL     <= (do_update_data && sel_cmds == REG_DUT_CNTL && |sel_adr[3:2])    ? ((sel_adr[3]) ? ~LED_CONTROL : sel_data[0])  : LED_CONTROL;
            trigger_test    <= (do_update_data && sel_cmds == REG_DUT_CNTL && sel_adr[0])       ? ~trigger_test : trigger_test;
            trigger_stop    <= (do_update_data && sel_cmds == REG_DUT_CNTL && sel_adr[4])       ? ~trigger_stop : trigger_stop;
            DUT_SEL         <= (do_update_data && sel_cmds == REG_DUT_CNTL && sel_adr[1])       ? sel_data[6:1] : DUT_SEL;
            DUT_RnW         <= (do_update_data)                                                 ? ~(sel_cmds == REG_DUT_WR) : DUT_RnW;
            DUT_ADR         <= (do_update_data)                                                 ? sel_adr : DUT_ADR;
            DUT_DIN         <= (do_update_data && sel_cmds == REG_DUT_WR)                       ? sel_data : DUT_DIN;
        end
    end
endmodule
