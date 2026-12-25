//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     19.04.2023 21:15:14
// Last Change on:  25.12.2026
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
    input wire STOP_FLAG,
    input wire [5:0] SEL,
    input wire [BITWIDTH_ADR-1:0] ADR,
    input wire RnW,
    input wire [BITWIDTH_DATA-1:0] DATA_IN,
    output wire [BITWIDTH_DATA-1:0] DATA_OUT,
    output wire [159:0] HEAD_INFO,
    output wire RDY_FLAG
);

    // Number of DUT slots (without the empty slot 0), at most 63 as SEL and the header have 6 bits
    localparam integer NUM_DUT = 1;

    //################## CONTROL LINES ################## 
    wire [BITWIDTH_DATA-1:0] dout [NUM_DUT:0];
    // Slots behind NUM_DUT do not exist and deliver zeros
    localparam integer BITWIDTH_SLOT = $clog2(NUM_DUT + 1);
    wire sel_valid;
    wire [BITWIDTH_SLOT-1:0] slot;
    assign sel_valid = (SEL <= NUM_DUT[5:0]);
    assign slot = SEL[BITWIDTH_SLOT-1:0];
    assign DATA_OUT = sel_valid ? dout[slot] : 'd0;

    wire [NUM_DUT:0] rdy_filt;
    assign RDY_FLAG = sel_valid ? rdy_filt[slot] : 1'd0;
    
    //################## START, STOP AND STATUS OF A RUN ##################
    // Interface to each skeleton (the same for all of them):
    //  - TRGG_START_CALC: Pulse which starts a run. A trigger is ignored here while the DUT is running (start lock)
    //  - RSTN:            Also low for one clock cycle with the stop command, which resets the selected DUT. The inputs
    //                     have to be written again before the next start
    //  - BUSY:            High from the clock cycle behind the start until a new start is possible (out of a register)
    //  - MOD_RDY:         High if the module in the skeleton can take a new run (for networks: MOD_RDY of the network). It is
    //                     only shown in the status, the start lock uses BUSY
    //  - DOWNSTREAM_READY: High as long as DATA_OUT is a valid result, goes low with the start. If a run has a result,
    //                     it goes high at the latest when BUSY goes low
    wire [NUM_DUT:0] busy, mod_rdy;
    wire busy_dut, start_dut, rstn_dut, new_result;
    assign busy_dut = sel_valid && busy[slot];
    assign start_dut = START_FLAG && !STOP_FLAG && !busy_dut;
    assign rstn_dut = RSTN && !STOP_FLAG;

    // CLOCK_CYCLES: from the start to the result. 0: no result, all ones: overflow
    localparam integer BITWIDTH_CYCLES = 20;
    reg [BITWIDTH_CYCLES-1:0] cnt_cycles, cycles;
    reg [15:0] num_results;
    reg [5:0] sel_dly;
    reg rdy_dly, is_running, is_done;
    assign new_result = is_running && RDY_FLAG && !rdy_dly;
    always@(posedge CLK) begin
        sel_dly <= SEL;
        rdy_dly <= RDY_FLAG;
        if(!rstn_dut || (SEL != sel_dly)) begin
            is_running <= 1'd0;
            is_done <= 1'd0;
            cnt_cycles <= 'd0;
            cycles <= 'd0;
            num_results <= 'd0;
        end else if(start_dut) begin
            is_running <= 1'd1;
            is_done <= 1'd0;
            cnt_cycles <= 'd1;
            cycles <= 'd0;
        end else if(is_running) begin
            is_running <= busy_dut && !new_result;
            cnt_cycles <= (&cnt_cycles) ? cnt_cycles : cnt_cycles + 'd1;
            if(new_result) begin
                is_done <= 1'd1;
                cycles <= cnt_cycles;
                num_results <= num_results + 'd1;
            end
        end
    end

    //* This variable contains information about the module for read-in in Python 
    //  Upper 64 bit: ID of the selected DUT (DATA_ID). Lower 64 bit: CLOCK_CYCLES, NUM_DUTS and the 38 bit header (DATA_HEAD)
    //  - CLOCK_CYCLES (20-bits):   Clock cycles of the last run of the selected DUT (see above)
    //  - NUM_DUTS (6-bits):        Total number of DUTs available in this function (automated added here)
    //  - DUT_TYPE (4-bits):        0 = Disabled, 1 = Echo, 2 = ROM, 3 = RAM, 4 = MULT, 5 = Filter, 6 = Event windower,
    //                              7 = Neural network (elasticAI.creator), 8 = Preprocessor (elasticAI.preprocessor), 9 = MAC, 15 = Unknown
    //  - NUM_INPUTS (12-bits):      Number of used inputs
    //  - NUM_OUTPUTS (12-bits):     Number of used outputs
    //  - BITWIDTH_IN (5-bits):     Bitwidth of input data
    //  - BITWIDTH_OUT (5-bits):    Bitwidth of output data
    //  Behind these 128 bit (160 bit in total):
    //  - STATUS (16-bits):         Bit 0: BUSY, bit 1: DONE (the last run has a result), bit 2: overflow of CLOCK_CYCLES,
    //                              bit 3: MOD_RDY of the selected DUT
    //  - RESULTS (16-bits):        Number of results since the DUT was selected or stopped (modulo 65536)
    wire [15:0] status;
    assign status = {12'd0, sel_valid && mod_rdy[slot], &cycles, is_done, busy_dut};
    wire [37:0] head_array [0:NUM_DUT];
    wire [63:0] id_array [0:NUM_DUT];
    assign HEAD_INFO = {num_results, status, sel_valid ? id_array[slot] : 64'd0, cycles, NUM_DUT[5:0], sel_valid ? head_array[slot] : 38'd0};

    // SEL == 'd0 will be skipped!
    assign dout[0] = 'd0123;
    assign head_array[0] = {4'd0, 12'd0, 12'd1, 5'd0, BITWIDTH_DATA[4:0]};
    assign rdy_filt[0] = 1'd0;
    assign busy[0] = 1'd0;
    assign mod_rdy[0] = 1'd0;
    assign id_array[0] = 64'hDEAD_BEEF_DEAD_BEEF;

    //################## List with DUT ################## 
    SKELETON_ECHO#(
        .BITWIDTH_SYS(BITWIDTH_DATA)
    ) DUT_01 (
        .CLK_SYS(CLK),
        .RSTN(rstn_dut),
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
