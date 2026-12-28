//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     19.04.2023 21:15:14
// Last Change on:  26.12.2026
// Copied on: 	    §{date_copy_created}
// Module Name:     Top-Test Module
//////////////////////////////////////////////////////////////////////////////////


module TEST_ENVIRONMENT#(
    parameter integer BITWIDTH_DATA = 16,
    parameter integer BITWIDTH_ADR = 6
)(
    input wire CLK,
    input wire RSTN,
    input wire START_FLAG,
    input wire [5:0] SEL,
    input wire [BITWIDTH_ADR-1:0] ADR,
    input wire RnW,
    input wire [BITWIDTH_DATA-1:0] DATA_IN,
    output wire [BITWIDTH_DATA-1:0] DATA_OUT,
    output wire [143:0] HEAD_INFO
);

    localparam integer NUM_DUT = 1;     // Number of DUTs, at most 63 (SEL = 0 ... 62)

    //################## SELECTION OF THE DUT ##################
    // The first DUT is selected after a reset. A DUT is in reset as long as it is not selected (EN)
    wire [BITWIDTH_DATA-1:0] dout [0:NUM_DUT-1];
    wire [37:0] head_array [0:NUM_DUT-1];
    wire [63:0] id_array [0:NUM_DUT-1];
    wire [NUM_DUT-1:0] busy, mod_rdy, rdy_filt;
    wire start_dut;
    assign start_dut = START_FLAG && !busy[SEL];    // A start is ignored while the DUT is running
    assign DATA_OUT = dout[SEL];

    //################## HEADER ##################
    // From MSB: RESULTS (12), STATUS (4), ID (64), zeros (2), CLOCK_CYCLES (18), NUM_DUTS (6), DATA_HEAD of the skeleton (38)
    //  - STATUS:       Bit 0: BUSY, 1: DONE, 2: overflow of CLOCK_CYCLES, 3: MOD_RDY
    //  - DATA_HEAD:    DUT_TYPE (4), NUM_INPUTS (12), NUM_OUTPUTS (12), BITWIDTH_IN (5), BITWIDTH_OUT (5)
    wire [11:0] num_results;
    wire [17:0] cycles;
    wire [2:0] status_run;
    assign HEAD_INFO = {
        num_results, mod_rdy[SEL], status_run, id_array[SEL],
        2'd0, cycles, NUM_DUT[5:0], head_array[SEL]
    };
    RUN_MONITOR MONITOR(
        .CLK(CLK),
        .RSTN(RSTN),
        .SEL(SEL),
        .START(start_dut),
        .BUSY(busy[SEL]),
        .RDY(rdy_filt[SEL]),
        .STATUS(status_run),
        .CYCLES(cycles),
        .NUM_RESULTS(num_results)
    );

    //################## LIST WITH DUT ##################
    SKELETON_ECHO#(
        .BITWIDTH_SYS(BITWIDTH_DATA)
    ) DUT_00 (
        .CLK_SYS(CLK),
        .RSTN(RSTN),
        .EN(SEL == 'd0),
        .TRGG_START_CALC(start_dut),
        .DATA_IN(DATA_IN),
        .DATA_OUT(dout[0]),
        .DATA_HEAD(head_array[0]),
        .DATA_ID(id_array[0]),
        .BUSY(busy[0]),
        .MOD_RDY(mod_rdy[0]),
        .DOWNSTREAM_READY(rdy_filt[0])
    );

endmodule


// Status, clock cycles (start to result) and number of results of the selected DUT, cleared with reset and selection.
// The inputs are registered for a short critical path, so it is one clock cycle behind the DUT
module RUN_MONITOR(
    input wire CLK,
    input wire RSTN,
    input wire [5:0] SEL,
    input wire START,
    input wire BUSY,
    input wire RDY,
    output wire [2:0] STATUS,
    output reg [17:0] CYCLES,
    output reg [11:0] NUM_RESULTS
);
    reg [5:0] sel_dly;
    reg clear, start, busy, rdy, rdy_dly;
    reg is_running, is_done;
    reg [17:0] cnt_cycles;
    wire new_result;
    assign new_result = is_running && rdy && !rdy_dly;
    assign STATUS = {&CYCLES, is_done, busy || new_result};

    always@(posedge CLK) begin
        sel_dly <= SEL;
        clear <= !RSTN || (SEL != sel_dly);
        start <= START;
        busy <= BUSY;
        rdy <= RDY;
        rdy_dly <= rdy;

        if(clear) begin
            is_running <= 1'd0;
            is_done <= 1'd0;
            cnt_cycles <= 'd0;
            CYCLES <= 'd0;
            NUM_RESULTS <= 'd0;
        end else if(start) begin
            is_running <= 1'd1;
            is_done <= 1'd0;
            cnt_cycles <= 'd1;
            CYCLES <= 'd0;
        end else if(is_running) begin
            is_running <= busy && !new_result;
            cnt_cycles <= (&cnt_cycles) ? cnt_cycles : cnt_cycles + 'd1;
            if(new_result) begin
                is_done <= 1'd1;
                CYCLES <= cnt_cycles;
                NUM_RESULTS <= NUM_RESULTS + 'd1;
            end
        end
    end
endmodule
