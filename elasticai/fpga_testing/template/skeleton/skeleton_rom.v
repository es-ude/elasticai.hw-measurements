//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
// 
// Create Date:     15.01.2025 15:54:21
// Last Change on:  25.12.2026
// Copied on: 	    {$date_copy_created}
// Module Name:     SKELETON_ROM
// Target Devices:  FPGA
// Tool Versions:   1v0
// Description:     Skeleton for testing ROM structures on device
// Dependencies:    None
//
// State: 	        Works!
// Improvements:    None
// Parameters:      BITWIDTH_IN     --> Bitwidth of input data
//                  BITWIDTH_SYS    --> Bitwidth of data bus on device
//////////////////////////////////////////////////////////////////////////////////

module SKELETON_ROM#(
    parameter integer BITWIDTH_IN = 16,
    parameter integer BITWIDTH_SYS = 16
)(
    input wire CLK_SYS,
    input wire RSTN,
    input wire EN,
    input wire TRGG_START_CALC,
    input wire [BITWIDTH_SYS-1:0] DATA_IN,
    output wire [BITWIDTH_SYS-1:0] DATA_OUT,
    output wire [37:0] DATA_HEAD,
    output wire [63:0] DATA_ID,
    output wire BUSY,
    output wire MOD_RDY,
    output wire DOWNSTREAM_READY
);

localparam integer BITWIDTH_OFFSET = BITWIDTH_SYS - BITWIDTH_IN;
assign DATA_HEAD = {4'd2, 12'd0, 12'd21, 5'd0, BITWIDTH_IN[4:0]};
// Set by update_skeleton_ids() (hash of this file and the modules it uses)
localparam [63:0] SKELETON_ID = 64'h0000_0000_0000_0000;
assign DATA_ID = SKELETON_ID;

wire [BITWIDTH_IN-1:0] dout_rom;
assign DATA_OUT = {dout_rom, {BITWIDTH_OFFSET{1'd0}}};

// Each start delivers the next value of the table
reg first_value;
always@(posedge CLK_SYS) begin
    if(!(RSTN && EN)) begin
        first_value <= 1'd0;
    end else begin
        first_value <= first_value || TRGG_START_CALC;
    end
end
assign BUSY = 1'd0;
assign DOWNSTREAM_READY = first_value && !TRGG_START_CALC;
assign MOD_RDY = 1'd1;

wire din_rom;
assign din_rom = |DATA_IN && EN;

// --- DUT INTEGRATION (JUST REPLACE HERE)
LUT_WVF_GEN0 DUT(
    .CLK_SYS(CLK_SYS),
    .nRST(RSTN),
    .EN(din_rom),
    .TRGG_CNT_FLAG(TRGG_START_CALC),
    .LUT_VALUE(dout_rom),
    .LUT_END()
);

endmodule
