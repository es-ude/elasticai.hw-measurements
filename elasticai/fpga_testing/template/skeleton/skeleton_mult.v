//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     11.06.2026, 22:04,43
// Last Change on:  25.12.2026
// Copied on: 	    {$date_copy_created}
// Module Name:     SKELETON_MULT
// Target Devices:  FPGA
// Tool Versions:   1v1
// Description:     Skeleton for testing a combinational multiplier on device
// Dependencies:    MULT_SIGNED with the ports A, B and Q, e.g. mult_dsp_signed.v, mult_lut_signed.v or mult_dadda_s*.v of
//                  elasticAI.creator and elasticAI.preprocessor (not the sequential mult_booth_signed.v)
//
// State: 	        Works! (System Test done: 16.01.2025)
// Improvements:    None
// Parameters:      BITWIDTH_IN 	--> Bitwidth of input data
//                  BITWIDTH_SYS 	--> Bitwidth of data bus on device
//                  BITWIDTH_ADR    --> Bitwidth of address range
//////////////////////////////////////////////////////////////////////////////////


module SKELETON_MULT#(
    parameter integer BITWIDTH_IN = 8,
    parameter integer BITWIDTH_SYS = 16,
    parameter integer BITWIDTH_ADR = 6
)(
    input wire CLK_SYS,
    input wire RSTN,
    input wire EN,
    input wire TRGG_START_CALC,
    input wire RnW,
    input wire [BITWIDTH_ADR-'d1:0] ADR,
    input wire [BITWIDTH_SYS-'d1:0] DATA_IN,
    output wire [BITWIDTH_SYS-'d1:0] DATA_OUT,
    output wire [37:0] DATA_HEAD,
    output wire [63:0] DATA_ID,
    output wire BUSY,
    output wire MOD_RDY,
    output wire DOWNSTREAM_READY
);

localparam integer WAIT_CYC_MULT = 1;
localparam integer BITWIDTH_OFFSET = BITWIDTH_SYS - BITWIDTH_IN;
localparam integer BITWIDTH_OUT = 2 * BITWIDTH_IN;
// If the result does not fit into the data bus, only its upper bits are transmitted (this bitwidth is in the header)
localparam integer BITWIDTH_SENT = (BITWIDTH_OUT > BITWIDTH_SYS) ? BITWIDTH_SYS : BITWIDTH_OUT;

localparam integer NUM_MULT = 1;
localparam integer SIZE_INPUT = 2;
localparam integer SIZE_OUTPUT = 1;

assign DATA_HEAD = {4'd4, SIZE_INPUT[11:0], SIZE_OUTPUT[11:0], BITWIDTH_IN[4:0], BITWIDTH_SENT[4:0]};
// Set by update_skeleton_ids() (hash of this file and the modules it uses)
localparam [63:0] SKELETON_ID = 64'h0000_0000_0000_0000;
assign DATA_ID = SKELETON_ID;

// --- Control lines
reg run_test, is_done;
reg [$clog2(WAIT_CYC_MULT):0] cnt_mult_wait;

reg [BITWIDTH_IN-1:0] data_dut [SIZE_INPUT-1:0];

reg [SIZE_OUTPUT*BITWIDTH_OUT-1:0] pipe_dut_out;
wire signed [SIZE_OUTPUT*BITWIDTH_OUT-1:0] data_mul;
assign BUSY = run_test;
assign DOWNSTREAM_READY = is_done;
assign MOD_RDY = !run_test;

// --- Converting data
if(BITWIDTH_SYS > BITWIDTH_OUT) begin
    assign DATA_OUT = {pipe_dut_out[0+:BITWIDTH_OUT], {(BITWIDTH_SYS-BITWIDTH_OUT){1'd0}}};
end else begin
    assign DATA_OUT = pipe_dut_out[(BITWIDTH_OUT-1)-:BITWIDTH_SENT];
end

// --- Testing routine
integer i0;
always@(posedge CLK_SYS) begin
    if(!(RSTN && EN)) begin
        run_test <= 1'd0;
        is_done <= 1'd0;
        cnt_mult_wait <= 'd0;
        pipe_dut_out <= 'd0;
        for(i0 = 0; i0 < SIZE_INPUT; i0 = i0 + 1) begin
            data_dut[i0] <= 'd0;
        end
    end else begin
        // --- Loading data to internal RAM
        if(!RnW && (ADR < SIZE_INPUT)) begin
            data_dut[ADR[$clog2(SIZE_INPUT)-1:0]] <= DATA_IN[(BITWIDTH_SYS-'d1)-:BITWIDTH_IN];
        end

        // --- Pipelining Multiplier Input (1-Delay Stage)
        if(run_test) begin
            run_test <= (cnt_mult_wait == WAIT_CYC_MULT) ? 1'd0 : run_test;
            is_done <= (cnt_mult_wait == WAIT_CYC_MULT);
            cnt_mult_wait <= (cnt_mult_wait == WAIT_CYC_MULT) ? 'd0 : cnt_mult_wait + 'd1;
            pipe_dut_out <= data_mul;
        end else begin
            run_test <= TRGG_START_CALC;
            is_done <= is_done && !TRGG_START_CALC;
            cnt_mult_wait <= 'd0;
            pipe_dut_out <= pipe_dut_out;
        end
    end
end

// --- DUT (JUST REPLACE HERE)
MULT_SIGNED#(
    .BITWIDTH(BITWIDTH_IN)
) MULT (
    .A(data_dut[0]),
    .B(data_dut[1]),
    .Q(data_mul)
);

endmodule
