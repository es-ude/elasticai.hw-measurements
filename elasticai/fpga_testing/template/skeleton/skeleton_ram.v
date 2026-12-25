//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
// 
// Create Date:     29.01.2025 06:24:33
// Last Change on:  25.12.2026
// Copied on: 	    {$date_copy_created}
// Module Name:     SKELETON_RAM
// Target Devices:  FPGA
// Tool Versions:   1v0
// Description:     Skeleton for testing RAM structures on device
// Dependencies:    None
//
// State: 	        Not tested!
// Improvements:    None
// Parameters:      BITWIDTH_IN --> Bitwidth of input data
//                  BITWIDTH_SYS --> Bitwidth of data bus on device
//					ADR_WIDTH 		--> Bitwidth of adress range
//////////////////////////////////////////////////////////////////////////////////


module SKELETON_RAM#(
    parameter integer BITWIDTH_IN = 12,
    parameter integer BITWIDTH_SYS = 16,
	parameter integer BITWIDTH_ADR = 6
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
localparam integer NUM_POSITIONS = 2 ** BITWIDTH_ADR-'d4;
assign DATA_HEAD = {4'd3, NUM_POSITIONS[11:0], NUM_POSITIONS[11:0], BITWIDTH_IN[4:0], BITWIDTH_IN[4:0]};
// Set by update_skeleton_ids() (hash of this file and the modules it uses)
localparam [63:0] SKELETON_ID = 64'h0000_0000_0000_0000;
assign DATA_ID = SKELETON_ID;

wire en_module, we_module;
wire [BITWIDTH_IN-1:0] ram_din, ram_dout;
assign en_module = EN && RSTN && !TRGG_START_CALC;
assign we_module = !RnW;
assign ram_din = DATA_IN[(BITWIDTH_SYS-'d1)-:BITWIDTH_IN];
assign DATA_OUT = {ram_dout, {BITWIDTH_OFFSET{1'd0}}};
// The memory needs no start, each value can be written and read directly
assign BUSY = 1'd0;
assign DOWNSTREAM_READY = 1'd1;
assign MOD_RDY = 1'd1;

// --- DUT INTEGRATION (JUST REPLACE HERE)
BRAM_SINGLE#(
    BITWIDTH_IN,
    NUM_POSITIONS,
    ""
) DUT (
    .CLK_RAM(CLK_SYS),
    .EN(en_module),
    .WE(we_module),
    .ADR(ADR),
    .DIN(ram_din),
    .DOUT(ram_dout)
);

endmodule
