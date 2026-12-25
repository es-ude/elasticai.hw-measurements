//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
// 
// Create Date:     15.01.2025 15:54:41
// Last Change on:  25.12.2026
// Copied on: 	    {$date_copy_created}
// Module Name:     15.01.2025 15:54:41
// Target Devices:  FPGA
// Tool Versions:   1v0
// Description:     Skeleton for testing filter structures on device
// Dependencies:    None
//
// State: 	        Works! (System Test done: 16.01.2025)
// Improvements:    None
// Parameters:      BITWIDTH_IN 	--> Bitwidth of input data
//                  BITWIDTH_SYS 	--> Bitwidth of data bus on device
//////////////////////////////////////////////////////////////////////////////////


module SKELETON_FILT#(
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
assign DATA_HEAD = {4'd5, 12'd1, 12'd1, BITWIDTH_IN[4:0], BITWIDTH_IN[4:0]};
// Set by update_skeleton_ids() (hash of this file and the modules it uses)
localparam [63:0] SKELETON_ID = 64'h0000_0000_0000_0000;
assign DATA_ID = SKELETON_ID;

wire module_drdy, module_dvalid;
wire [BITWIDTH_IN-1:0] data_filt_in, data_filt_out;
assign data_filt_in = DATA_IN[BITWIDTH_OFFSET+:BITWIDTH_IN];


// The end of a run is the valid result, so the filter has to answer every start
reg is_busy, is_done;
reg [BITWIDTH_IN-1:0] data_result;
assign BUSY = is_busy;
assign DOWNSTREAM_READY = is_done;
assign MOD_RDY = module_drdy;
assign DATA_OUT = {data_result, {BITWIDTH_OFFSET{1'd0}}};

always@(posedge CLK_SYS) begin
    if(!(RSTN && EN)) begin
        is_busy <= 1'd0;
        is_done <= 1'd0;
        data_result <= 'd0;
    end else if(TRGG_START_CALC) begin
        is_busy <= 1'd1;
        is_done <= 1'd0;
    end else if(is_busy && module_drdy && module_dvalid) begin
        is_busy <= 1'd0;
        is_done <= 1'd1;
        data_result <= data_filt_out;
    end
end

// --- DUT (JUST REPLACE HERE)
Filter_IIR_1#(BITWIDTH_IN) FILT_STAGE(
    .CLK(CLK_SYS),
    .RSTN(RSTN),
    .EN(EN),
    .START_FLAG(TRGG_START_CALC),
    .DATA_IN(data_filt_in),
    .DATA_OUT(data_filt_out),
    .DATA_RDY(module_drdy),
    .DATA_VALID(module_dvalid)
);

endmodule
