//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     19.04.2023 21:15:14
// Last Change on:  25.12.2026
// Copied on: 	    §{date_copy_created}
// Module Name:     TOP-MODULE for Art7-FPGA
//////////////////////////////////////////////////////////////////////////////////

// UART_CNT_BAUDRATE = 216 --> UART_BAUD = 115.200
// UART_TIMEOUT_BITS: Pause (in bits of the UART) after which an incomplete frame is discarded (256 --> 2.2 ms)
module TOP_MODULE#(
    parameter integer UART_CNT_BAUDRATE = 216,
    parameter integer UART_TIMEOUT_BITS = 256,
    parameter integer TEST_ENV_ADR_WIDTH = 6,
    parameter integer TEST_ENV_DATA_BITWIDTH = 16
)(
    // --- Global signals
    input wire          CLK_SYS,
    input wire          RSTN,
    // --- General purpose I/O
    output wire [3:0]   LED,
    // --- UART Communication
    output wire         UART_TX,
    input wire          UART_RX
);
    localparam UART_BITWIDTH = 8;
    localparam integer UART_NSAMP = 4;
    localparam integer FRAME_BITWIDTH = 2 + TEST_ENV_ADR_WIDTH + TEST_ENV_DATA_BITWIDTH;
    // Complete bytes are transferred, the unused bits in front of CMD are zero
    localparam integer UART_FIFO_BYTE_SIZE = (FRAME_BITWIDTH + 7) / UART_BITWIDTH;
    
    // --- Reset, synchronous to CLK_SYS: all modules leave it in the same clock cycle
    (* ASYNC_REG = "TRUE" *) reg [1:0] shift_rstn = 2'd0;
    wire rstn_sync;
    assign rstn_sync = shift_rstn[1];
    always@(posedge CLK_SYS) begin
        shift_rstn <= {shift_rstn[0], RSTN};
    end

    //Signals for UART module
    wire uart_mod_rdy;
    wire [UART_BITWIDTH-1:0] data_uart_to_fifo, data_fifo_to_uart;
    
    wire uart_fifo_rdy;
    wire [UART_BITWIDTH*UART_FIFO_BYTE_SIZE-1:0] data_fifo_to_mid, data_mid_to_fifo;
    wire [FRAME_BITWIDTH-1:0] answer_mid;
    assign data_mid_to_fifo = answer_mid;
    
    wire dut_start_flag, dut_stop_flag, dut_rdy, dut_rnw;  
    wire [5:0] dut_sel;
    wire [TEST_ENV_ADR_WIDTH-1:0] dut_adr;
    wire [TEST_ENV_DATA_BITWIDTH-1:0] dut_din, dut_dout;
    wire [159:0] dut_header;
    
    // LED[1]: start of the DUT, LED[2]: not used, LED[3]: the DUT has a valid result

    //Interface for Debugging modules
    assign LED[3:1] = {dut_rdy, 1'd0, dut_start_flag};
    
    //##########################################################
    //UNTER-MODULE: DEVICE UNDER TEST    
    TEST_ENVIRONMENT#(
        .BITWIDTH_DATA(TEST_ENV_DATA_BITWIDTH), 
        .BITWIDTH_ADR(TEST_ENV_ADR_WIDTH)
    ) DUT(
        .CLK(CLK_SYS),
        .RSTN(rstn_sync),
        .START_FLAG(dut_start_flag),
        .STOP_FLAG(dut_stop_flag),
        .SEL(dut_sel),
        .ADR(dut_adr),
        .RnW(dut_rnw),
        .DATA_IN(dut_din),
        .DATA_OUT(dut_dout),
        .HEAD_INFO(dut_header),
        .RDY_FLAG(dut_rdy)
    );
       
    //##########################################################    
    //UNTER-MODULE: Communication + DUT_Handler in DataHandler
    UART_COM#(
        .BITRATE(UART_CNT_BAUDRATE),
        .BITWIDTH(UART_BITWIDTH),
        .NSAMP(UART_NSAMP)
    ) UART_MOD (
        .CLK_SYS(CLK_SYS),
        .RSTN(rstn_sync),
        .RX(UART_RX),
        .TX(UART_TX),
        .UART_DIN(data_fifo_to_uart),
        .UART_DOUT(data_uart_to_fifo),
        .UART_RDY(uart_mod_rdy)
    );
    UART_FIFO#(
        .FIFO_SIZE(UART_FIFO_BYTE_SIZE),
        .BITWIDTH(UART_BITWIDTH),
        .TIMEOUT_CYCLES(UART_TIMEOUT_BITS * UART_NSAMP * UART_CNT_BAUDRATE)
    ) UART_FIFO(
        .CLK_SYS(CLK_SYS),
        .RSTN(rstn_sync),
        .UART_RDY_FLAG(uart_mod_rdy),
        .UART_DIN(data_uart_to_fifo),
        .UART_DOUT(data_fifo_to_uart),
        .FIFO_IN(data_mid_to_fifo),
        .FIFO_OUT(data_fifo_to_mid),
        .FIFO_RDY(uart_fifo_rdy)  
    );
    TEST_MIDDLEWARE#(
        .LED_RESET(1'd0),
        .BITWIDTH_DATA(TEST_ENV_DATA_BITWIDTH),
        .BITWIDTH_ADR(TEST_ENV_ADR_WIDTH)
    ) MIDDLEWARE(
        .CLK_SYS(CLK_SYS),
        .RSTN(rstn_sync),
        .FIFO_RDY(uart_fifo_rdy),
        .FIFO_DIN(data_fifo_to_mid[FRAME_BITWIDTH-1:0]),
        .FIFO_DOUT(answer_mid),
        .LED_CONTROL(LED[0]),
        .DUT_DO_TEST(dut_start_flag),
        .DUT_DO_STOP(dut_stop_flag),
        .DUT_SEL(dut_sel),
        .DUT_DIN(dut_din),
        .DUT_DOUT(dut_dout),
        .DUT_ADR(dut_adr),
        .DUT_RnW(dut_rnw),
        .DUT_HEADER(dut_header)
    );
endmodule
