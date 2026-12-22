//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     11.06.2026, 22:04,43
// Last Change on:  22.12.2026
// Copied on: 	    {$date_copy_created}
// Module Name:     SKELETON_MATH_MAC
// Target Devices:  FPGA
// Tool Versions:   1v1
// Description:     Skeleton for testing math operations on device (MAC)
// Dependencies:    None
//
// State: 	        Works! (System Test done: 16.01.2025)
// Improvements:    None
// Parameters:      BITWIDTH_IN 	--> Bitwidth of input data
//                  BITWIDTH_SYS 	--> Bitwidth of data bus on device
//                  BITWIDTH_ADR    --> Bitwidth of address range
//////////////////////////////////////////////////////////////////////////////////


module SKELETON_MATH_MAC#(
    parameter integer BITWIDTH_IN = 8,
    parameter integer BITWIDTH_SYS = 16,
    parameter integer BITWIDTH_ADR = 6
)(
    input wire CLK_SYS,
    input wire RSTN,
    input wire EN,
    input wire TRGG_START_CALC,
    input wire UPSTREAM_READY,
    input wire RnW,
    input wire [BITWIDTH_ADR-1:0] ADR,
    input wire [BITWIDTH_SYS-1:0] DATA_IN,
    output wire [BITWIDTH_SYS-1:0] DATA_OUT,
    output wire [37:0] DATA_HEAD,
    output wire [63:0] DATA_ID,
    output wire DOWNSTREAM_READY
);

localparam integer WAIT_CYC_MULT = 1;
localparam integer BITWIDTH_OFFSET = BITWIDTH_SYS - BITWIDTH_IN;
localparam integer BITWIDTH_OUT = 2 * BITWIDTH_IN;

localparam integer NUM_PARAMS = 16;
localparam integer SIZE_INPUT = 2*16 + 1;
localparam integer SIZE_OUTPUT = 1;
localparam integer NUM_MULT = 2;

assign DATA_HEAD = {4'd4, SIZE_INPUT[11:0], SIZE_OUTPUT[11:0], BITWIDTH_IN[4:0], BITWIDTH_OUT[4:0]};
// Set by update_skeleton_ids() (hash of this file and the modules it uses)
localparam [63:0] SKELETON_ID = 64'h0000_0000_0000_0000;
assign DATA_ID = SKELETON_ID;

// --- Control lines
reg run_test;
reg [$clog2(WAIT_CYC_MULT):0] cnt_mult_wait;

reg [BITWIDTH_IN-1:0] data_dut [SIZE_INPUT-1:0];

reg [SIZE_OUTPUT*BITWIDTH_OUT-1:0] pipe_dut_out;
wire signed [SIZE_OUTPUT*BITWIDTH_OUT-1:0] data_mul;

// --- Converting data
genvar k0;
wire [BITWIDTH_IN-1:0] bias0;
wire [BITWIDTH_IN*NUM_PARAMS-1:0] wght0, data0;

assign bias0 = data_dut[0];
for(k0 = 0; k0 < NUM_PARAMS; k0 = k0 + 1) begin
    assign data0[(k0*BITWIDTH_IN)+:BITWIDTH_IN] = data_dut[1 + k0];
    assign wght0[(k0*BITWIDTH_IN)+:BITWIDTH_IN] = data_dut[NUM_PARAMS + 1 + k0];
end

if((BITWIDTH_SYS-BITWIDTH_OUT) > 0) begin
    assign DATA_OUT = {pipe_dut_out[0+:BITWIDTH_OUT], {(BITWIDTH_SYS-BITWIDTH_OUT){1'd0}}};
end else begin
    assign DATA_OUT = pipe_dut_out[0+:BITWIDTH_OUT];
end

// --- Testing routine
integer i0;
always@(posedge CLK_SYS) begin
    if(!(RSTN && EN)) begin
        run_test <= 1'd0;
        cnt_mult_wait <= 'd0;
        pipe_dut_out <= 'd0;
        for(i0 = 'd0; i0 < SIZE_INPUT; i0 = i0 + 'd1) begin
            data_dut[i0] <= 'd0;
        end
    end else begin
        // --- Loading data to internal RAM
        data_dut[ADR] <= (!RnW) ? DATA_IN[(BITWIDTH_SYS-1)-:BITWIDTH_IN] : data_dut[ADR];

        // --- Pipelining Multiplier Input (1-Delay Stage)
        if(run_test && |DATA_IN[0+:(BITWIDTH_SYS-BITWIDTH_IN)]) begin
            run_test <= (cnt_mult_wait == WAIT_CYC_MULT) ? 1'd0 : run_test;
            cnt_mult_wait <= (cnt_mult_wait == WAIT_CYC_MULT) ? 'd0 : cnt_mult_wait + 'd1;
            pipe_dut_out <= data_mul;
        end else begin
            run_test <= TRGG_START_CALC;
            cnt_mult_wait <= 'd0;
            pipe_dut_out <= pipe_dut_out;
        end
    end
end

// --- DUT (JUST REPLACE HERE)
MAC#(BITWIDTH_IN, NUM_PARAMS, NUM_MULT) MAC(
    .CLK_SYS(CLK_SYS),
    .RSTN(RSTN),
    .EN(EN),
    .DO_CALC(run_test),
    .IN_BIAS(bias0),
    .IN_WEIGHTS(wght0),
    .IN_DATA(data0),
    .OUT_DATA(data_mul),
    .DATA_RDY(DOWNSTREAM_READY)
);

endmodule
