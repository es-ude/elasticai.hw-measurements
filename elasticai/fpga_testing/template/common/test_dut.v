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
    output wire [159:0] HEAD_INFO,
    output wire RDY_FLAG
);

    localparam integer NUM_DUT = 1;     // Number of DUTs (without the empty slot 0), at most 63

    //################## SELECTION OF THE DUT ##################
    localparam integer BITWIDTH_SLOT = $clog2(NUM_DUT + 1);
    wire [BITWIDTH_DATA-1:0] dout [NUM_DUT:0];
    wire [37:0] head_array [0:NUM_DUT];
    wire [63:0] id_array [0:NUM_DUT];
    wire [NUM_DUT:0] busy, mod_rdy, rdy_filt;
    wire [BITWIDTH_SLOT-1:0] slot;
    wire sel_valid, busy_dut, start_dut;
    assign slot = SEL[BITWIDTH_SLOT-1:0];
    assign sel_valid = (SEL <= NUM_DUT[5:0]);   // Slots behind NUM_DUT deliver zeros
    assign busy_dut = sel_valid && busy[slot];
    assign start_dut = START_FLAG && !busy_dut; // A start is ignored while the DUT is running
    assign RDY_FLAG = sel_valid && rdy_filt[slot];
    assign DATA_OUT = sel_valid ? dout[slot] : 'd0;

    //################## HEADER ##################
    // From MSB: RESULTS (16), STATUS (16), ID (64), CLOCK_CYCLES (20), NUM_DUTS (6), DATA_HEAD of the skeleton (38)
    //  - STATUS:       Bit 0: BUSY, 1: DONE, 2: overflow of CLOCK_CYCLES, 3: MOD_RDY
    //  - DATA_HEAD:    DUT_TYPE (4), NUM_INPUTS (12), NUM_OUTPUTS (12), BITWIDTH_IN (5), BITWIDTH_OUT (5)
    wire [15:0] num_results;
    wire [19:0] cycles;
    wire [2:0] status_run;
    assign HEAD_INFO = {
        num_results, 12'd0, sel_valid && mod_rdy[slot], status_run, sel_valid ? id_array[slot] : 64'd0,
        cycles, NUM_DUT[5:0], sel_valid ? head_array[slot] : 38'd0
    };
    RUN_MONITOR MONITOR(
        .CLK(CLK),
        .RSTN(RSTN),
        .SEL(SEL),
        .START(start_dut),
        .BUSY(busy_dut),
        .RDY(RDY_FLAG),
        .STATUS(status_run),
        .CYCLES(cycles),
        .NUM_RESULTS(num_results)
    );

    //################## LIST WITH DUT ##################
    // Slot 0 is empty. A DUT is in reset as long as it is not selected (EN)
    assign dout[0] = 'd0123;
    assign head_array[0] = {4'd0, 12'd0, 12'd1, 5'd0, BITWIDTH_DATA[4:0]};
    assign id_array[0] = 64'hDEAD_BEEF_DEAD_BEEF;
    assign {busy[0], mod_rdy[0], rdy_filt[0]} = 3'd0;

    SKELETON_ECHO#(
        .BITWIDTH_SYS(BITWIDTH_DATA)
    ) DUT_01 (
        .CLK_SYS(CLK),
        .RSTN(RSTN),
        .EN(SEL == 'd1),
        .TRGG_START_CALC(start_dut),
        .DATA_IN(DATA_IN),
        .DATA_OUT(dout[1]),
        .DATA_HEAD(head_array[1]),
        .DATA_ID(id_array[1]),
        .BUSY(busy[1]),
        .MOD_RDY(mod_rdy[1]),
        .DOWNSTREAM_READY(rdy_filt[1])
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
    output reg [19:0] CYCLES,
    output reg [15:0] NUM_RESULTS
);
    reg [5:0] sel_dly;
    reg clear, start, busy, rdy, rdy_dly;
    reg is_running, is_done;
    reg [19:0] cnt_cycles;
    wire new_result;
    assign new_result = is_running && rdy && !rdy_dly;
    assign STATUS = {&CYCLES, is_done, busy};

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
