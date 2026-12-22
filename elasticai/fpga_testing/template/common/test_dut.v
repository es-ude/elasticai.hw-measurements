//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     19.04.2023 21:15:14
// Last Change on:  22.12.2026
// Copied on: 	    §{date_copy_created}
// Module Name:     Top-Test Module
//////////////////////////////////////////////////////////////////////////////////


module TEST_ENVIRONMENT#(
    parameter integer BITWIDTH_DATA = 16,
    parameter integer BITWIDTH_ADR = 6,
    parameter integer NUM_DUT = 1,
    parameter integer UINT_DATATYPE = 1
)(
    input wire CLK,
    input wire RSTN,
    input wire START_FLAG,
    input wire UPSTREAM_READY,
    input wire [$clog2(NUM_DUT):0] SEL,
    input wire [BITWIDTH_ADR-1:0] ADR,
    input wire RnW,
    input wire [BITWIDTH_DATA-1:0] DATA_IN,
    output wire [BITWIDTH_DATA-1:0] DATA_OUT,
    output wire [127:0] HEAD_INFO,
    output wire RDY_FLAG
);

    //################## CONTROL LINES ################## 
    wire [BITWIDTH_DATA-1:0] dout [NUM_DUT:0];
    assign DATA_OUT = dout[SEL]; 

    wire [NUM_DUT:0] rdy_filt;
    assign RDY_FLAG = rdy_filt[SEL];
    
    //* This variable contains information about the module for read-in in Python 
    //  Upper 64 bit: ID of the selected DUT (DATA_ID). Lower 64 bit: zeros, NUM_DUTS and the 38 bit header (DATA_HEAD)
    //  - NUM_DUTS (6-bits):        Total number of DUTs available in this function (automated added here)
    //  - DUT_TYPE (4-bits):        0 = Disabled, 1 = Echo, 2 = ROM, 3 = RAM, 4 = Math, 5 = Filter, 6 = Pre-Processing, 7 = elasticAI.creator,  8 = End-To-End Processor
    //  - NUM_INPUTS (12-bits):      Number of used inputs
    //  - NUM_OUTPUTS (12-bits):     Number of used outputs
    //  - BITWIDTH_IN (5-bits):     Bitwidth of input data
    //  - BITWIDTH_OUT (5-bits):    Bitwidth of output data
    wire [37:0] head_array [NUM_DUT:0];
    wire [63:0] id_array [NUM_DUT:0];
    assign HEAD_INFO = {id_array[SEL], 20'd0, NUM_DUT[5:0], head_array[SEL]};

    // SEL == 'd0 will be skipped!
    assign dout[0] = 'd0123;
    assign head_array[0] = {4'd0, 12'd0, 12'd1, 5'd0, BITWIDTH_DATA[4:0]};
    assign rdy_filt[0] = 1'd0; 
    assign id_array[0] = 64'h0000_0000_DEAD_BEEF;

    // Unused DUT slots (SEL > 1) are tied to constant values
    genvar idx_dut;
    generate
        for(idx_dut = 'd2; idx_dut <= NUM_DUT; idx_dut = idx_dut + 'd1) begin : UNUSED_DUT
            assign dout[idx_dut] = 'd0;
            assign head_array[idx_dut] = 'd0;
            assign rdy_filt[idx_dut] = 1'd0;
            assign id_array[idx_dut] = 64'h0000_0000_DEAD_BEEF;
        end
    endgenerate

    //################## List with DUT ################## 
    SKELETON_ECHO#(
        .BITWIDTH_SYS(BITWIDTH_DATA)
    ) DUT_01 (
        .CLK_SYS(CLK),
        .RSTN(RSTN),
        .EN(SEL == 'd1),
        .TRGG_START_CALC(START_FLAG),
        .UPSTREAM_READY(UPSTREAM_READY),
        .DATA_IN(DATA_IN),
        .DATA_OUT(dout[1]),
        .DATA_HEAD(head_array[1]),
        .DATA_ID(id_array[1]),
        .DOWNSTREAM_READY(rdy_filt[1])
    );    

endmodule
