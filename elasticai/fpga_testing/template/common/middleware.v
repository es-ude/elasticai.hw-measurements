//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     19.04.2023 21:15:14
// Last Change on:  26.12.2026
// Copied on: 	    §{date_copy_created}
// Module Name:     Middleware, translates the frames of the host into the control of the DUTs
// Target Devices:  FPGA
// Tool Versions:   1v0
// Dependencies:    None
//
// State: 	        Tested!
// Improvements:    None
// Comments:        BITWIDTH_DATA has to be 8 or 16, BITWIDTH_ADR has to be at least 5
// Parameters:      BITWIDTH_DATA   --> Number of bits for data handling of the protocol
//                  BITWIDTH_ADR    --> Number of bits for address width
//////////////////////////////////////////////////////////////////////////////////
// Frame: {CMD (2 bit), ADR, DATA}, MSB first. The answer comes with the NEXT frame: {CMD, ADR} of the request and the data
//  - CMD 0: Control, bits of ADR: 0 = start, 1 = select DUT (DATA[6:1]), 2 = set LED (DATA[0]), 3 = toggle LED
//  - CMD 1: Write DATA to ADR of the DUT
//  - CMD 2: Read ADR of the DUT
//  - CMD 3: Read word ADR of the header
// Complete description: README.md in the folder `template` of elasticai.fpga_testing


module TEST_MIDDLEWARE#(
    parameter integer BITWIDTH_ADR = 6,
    parameter integer BITWIDTH_DATA = 16
)(
    // Global signals
    input wire                              CLK_SYS,
    input wire                              RSTN,
    // Frames from and to the interface (SPI, UART)
    input wire                              FIFO_RDY,
    input wire [BITWIDTH_ADR+BITWIDTH_DATA+1:0] FIFO_DIN,
    output reg [BITWIDTH_ADR+BITWIDTH_DATA+1:0] FIFO_DOUT,
    // Output signals
    output reg                              LED_CONTROL,
    output reg                              DUT_DO_TEST,
    output reg [5:0]                        DUT_SEL,
    output reg [BITWIDTH_DATA-1:0]          DUT_DIN,
    input wire [BITWIDTH_DATA-1:0]          DUT_DOUT,
    output reg [BITWIDTH_ADR-1:0]           DUT_ADR,
    output reg                              DUT_RnW,
    input wire [143:0]                      DUT_HEADER
);
    localparam integer REG_DUT_CNTL = 0, REG_DUT_WR = 1, REG_DUT_RD = 2, REG_HEADER = 3;

    reg drdy_dly, do_update_data, start_test;
    reg [1:0] shift_answer;
    reg [1:0] last_cmds;
    wire [1:0] sel_cmds;
    wire [BITWIDTH_ADR-1:0] sel_adr;
    wire [BITWIDTH_DATA-1:0] sel_data;

    // --- Slicing header information
    localparam NUM_HEAD_TRANSMISSION = 144 / BITWIDTH_DATA;
    localparam BITWIDTH_HEAD_ADR = $clog2(NUM_HEAD_TRANSMISSION);
    wire [BITWIDTH_DATA-'d1:0] data_head_send [NUM_HEAD_TRANSMISSION-1:0];
    genvar i1;
    for(i1 = 0; i1 < NUM_HEAD_TRANSMISSION; i1 = i1 + 1) begin
        assign data_head_send[i1] = DUT_HEADER[i1* BITWIDTH_DATA+:BITWIDTH_DATA];
    end

    // Addresses behind the last word deliver zeros
    reg [BITWIDTH_DATA-1:0] head_word;
    always@(posedge CLK_SYS) head_word <= (DUT_ADR < NUM_HEAD_TRANSMISSION) ? data_head_send[DUT_ADR[BITWIDTH_HEAD_ADR-1:0]] : 'd0;

    // --- Data handler for Test module
    assign sel_cmds = FIFO_DIN[(BITWIDTH_DATA+BITWIDTH_ADR)+:2];
    assign sel_adr = FIFO_DIN[BITWIDTH_DATA+:BITWIDTH_ADR];
    assign sel_data = FIFO_DIN[0+:BITWIDTH_DATA];

    // --- Implemented data protocol
    // The answer is built two cycles after the update of DUT_ADR, so a synchronous RAM has already delivered its data
    always@(posedge CLK_SYS) begin
        if(!RSTN) begin
            drdy_dly <= 1'd1;
            do_update_data <= 1'd0;
            shift_answer <= 2'd0;
            last_cmds <= 'd0;
            FIFO_DOUT <= 'd0;

            LED_CONTROL <= 1'd0;
            start_test <= 1'd0;
            DUT_DO_TEST <= 1'd0;
            DUT_SEL <= 'd0;
            DUT_RnW <= 1'd1;
            DUT_ADR <= 'd0;
            DUT_DIN <= 'd0;
        end else begin
            drdy_dly <= FIFO_RDY;
            do_update_data <= FIFO_RDY && !drdy_dly;
            shift_answer <= {shift_answer[0], do_update_data};
            last_cmds <= (do_update_data) ? sel_cmds : last_cmds;
            FIFO_DOUT <= (shift_answer[1]) ? {last_cmds, DUT_ADR, ((last_cmds == REG_HEADER) ? head_word : DUT_DOUT)} : FIFO_DOUT;

            LED_CONTROL     <= (do_update_data && sel_cmds == REG_DUT_CNTL && |sel_adr[3:2])    ? ((sel_adr[3]) ? !LED_CONTROL : sel_data[0])  : LED_CONTROL;
            start_test      <= do_update_data && sel_cmds == REG_DUT_CNTL && sel_adr[0];
            DUT_DO_TEST     <= start_test;
            DUT_SEL         <= (do_update_data && sel_cmds == REG_DUT_CNTL && sel_adr[1])       ? sel_data[6:1] : DUT_SEL;
            DUT_RnW         <= (do_update_data)                                                 ? !(sel_cmds == REG_DUT_WR) : DUT_RnW;
            DUT_ADR         <= (do_update_data)                                                 ? sel_adr : DUT_ADR;
            DUT_DIN         <= (do_update_data && sel_cmds == REG_DUT_WR)                       ? sel_data : DUT_DIN;
        end
    end
endmodule
