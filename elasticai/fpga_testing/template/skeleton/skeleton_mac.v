//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     11.06.2026, 22:04,43
// Last Change on:  25.12.2026
// Copied on: 	    {$date_copy_created}
// Module Name:     SKELETON_MAC
// Target Devices:  FPGA
// Tool Versions:   1v1
// Description:     Skeleton for testing math operations on device (MAC)
// Dependencies:    MAC_CORE (mac_core.v of elasticAI.creator and elasticAI.preprocessor) and its MULT_SIGNED
//
// State: 	        Simulated with MAC_CORE, not tested on hardware!
// Improvements:    None
// Parameters:      BITWIDTH_IN 	--> Bitwidth of input data
//                  BITWIDTH_SYS 	--> Bitwidth of data bus on device
//                  BITWIDTH_ADR    --> Bitwidth of address range
//                  NUM_PARAMS      --> Number of weights (and of data values)
//                  NUM_MULT        --> Number of multipliers working in parallel
//                  BITS_SCALE_BIAS --> Left shift of the bias (number of fraction bits for fixed-point data)
//                  BITS_SCALE_DOUT --> Right shift of the result (number of fraction bits for fixed-point data)
// Data:            Address 0: bias, 1 ... NUM_PARAMS: data, then the weights. The output is rounded and clamped to
//                  BITWIDTH_IN by MAC_CORE
//////////////////////////////////////////////////////////////////////////////////


module SKELETON_MAC#(
    parameter integer BITWIDTH_IN = 8,
    parameter integer BITWIDTH_SYS = 16,
    parameter integer BITWIDTH_ADR = 6,
    parameter integer NUM_PARAMS = 16,
    parameter integer NUM_MULT = 2,
    parameter integer BITS_SCALE_BIAS = 0,
    parameter integer BITS_SCALE_DOUT = 0
)(
    input wire CLK_SYS,
    input wire RSTN,
    input wire EN,
    input wire TRGG_START_CALC,
    input wire RnW,
    input wire [BITWIDTH_ADR-1:0] ADR,
    input wire [BITWIDTH_SYS-1:0] DATA_IN,
    output wire [BITWIDTH_SYS-1:0] DATA_OUT,
    output wire [37:0] DATA_HEAD,
    output wire [63:0] DATA_ID,
    output wire BUSY,
    output wire MOD_RDY,
    output wire DOWNSTREAM_READY
);

localparam integer BITWIDTH_OFFSET = BITWIDTH_SYS - BITWIDTH_IN;
localparam integer SIZE_INPUT = 2 * NUM_PARAMS + 1;
localparam integer SIZE_OUTPUT = 1;
// Steps with data, one further step adds the last products
localparam integer NUM_STEPS = (NUM_PARAMS + NUM_MULT - 1) / NUM_MULT;
localparam integer BITWIDTH_STEP = $clog2(NUM_STEPS + 2);

assign DATA_HEAD = {4'd4, SIZE_INPUT[11:0], SIZE_OUTPUT[11:0], BITWIDTH_IN[4:0], BITWIDTH_IN[4:0]};
// Set by update_skeleton_ids() (hash of this file and the modules it uses)
localparam [63:0] SKELETON_ID = 64'h0000_0000_0000_0000;
assign DATA_ID = SKELETON_ID;

// --- Control lines
reg is_busy, is_done;
reg [BITWIDTH_STEP-1:0] cnt_step;
reg [BITWIDTH_IN-1:0] data_dut [0:SIZE_INPUT-1];
reg [BITWIDTH_IN-1:0] data_result;
wire do_calc;
wire [BITWIDTH_IN-1:0] data_mac;

assign BUSY = is_busy;
assign DOWNSTREAM_READY = is_done;
assign MOD_RDY = !is_busy;
assign DATA_OUT = {data_result, {BITWIDTH_OFFSET{1'd0}}};
assign do_calc = is_busy && (cnt_step <= NUM_STEPS);

// --- Values of each step, filled up with zeros
wire [BITWIDTH_IN*NUM_MULT*(NUM_STEPS+1)-1:0] wght_all, data_all;
wire [BITWIDTH_IN*NUM_MULT-1:0] wght_step, data_step;
genvar k0;
generate
    for(k0 = 0; k0 < NUM_MULT * (NUM_STEPS + 1); k0 = k0 + 1) begin : INPUT_VALUES
        if(k0 < NUM_PARAMS) begin : USED
            assign data_all[(k0*BITWIDTH_IN)+:BITWIDTH_IN] = data_dut[1 + k0];
            assign wght_all[(k0*BITWIDTH_IN)+:BITWIDTH_IN] = data_dut[NUM_PARAMS + 1 + k0];
        end else begin : ZERO
            assign data_all[(k0*BITWIDTH_IN)+:BITWIDTH_IN] = 'd0;
            assign wght_all[(k0*BITWIDTH_IN)+:BITWIDTH_IN] = 'd0;
        end
    end
endgenerate
assign data_step = data_all[(cnt_step*NUM_MULT*BITWIDTH_IN)+:(NUM_MULT*BITWIDTH_IN)];
assign wght_step = wght_all[(cnt_step*NUM_MULT*BITWIDTH_IN)+:(NUM_MULT*BITWIDTH_IN)];

// --- Testing routine
integer i0;
always@(posedge CLK_SYS) begin
    if(!(RSTN && EN)) begin
        is_busy <= 1'd0;
        is_done <= 1'd0;
        cnt_step <= 'd0;
        data_result <= 'd0;
        for(i0 = 0; i0 < SIZE_INPUT; i0 = i0 + 1) begin
            data_dut[i0] <= 'd0;
        end
    end else begin
        // --- Loading data to internal RAM
        if(!RnW && (ADR < SIZE_INPUT)) begin
            data_dut[ADR[$clog2(SIZE_INPUT)-1:0]] <= DATA_IN[(BITWIDTH_SYS-1)-:BITWIDTH_IN];
        end

        if(TRGG_START_CALC) begin
            is_busy <= 1'd1;
            is_done <= 1'd0;
            cnt_step <= 'd0;
        end else if(do_calc) begin
            cnt_step <= cnt_step + 'd1;
        end else if(is_busy) begin
            is_busy <= 1'd0;
            is_done <= 1'd1;
            data_result <= data_mac;
        end
    end
end

// --- DUT (JUST REPLACE HERE)
MAC_CORE#(
    .BITWIDTH(BITWIDTH_IN),
    .NUM_MULT(NUM_MULT),
    .BITS_OVERSIZE((NUM_PARAMS > 1) ? $clog2(NUM_PARAMS + 1) : 1),
    .BITS_SCALE_BIAS(BITS_SCALE_BIAS),
    .BITS_SCALE_DOUT(BITS_SCALE_DOUT)
) MAC (
    .CLK_SYS(CLK_SYS),
    .RSTN(RSTN && EN),
    .EN(EN),
    .DO_CALC(do_calc),
    .DO_CLEAR(cnt_step == 'd0),
    .DO_BIAS(1'd0),
    .IN_BIAS(data_dut[0]),
    .IN_WEIGHTS(wght_step),
    .IN_DATA(data_step),
    .OUT_DATA(data_mac)
);

endmodule
