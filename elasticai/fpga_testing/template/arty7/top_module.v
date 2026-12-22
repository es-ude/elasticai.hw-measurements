//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     19.04.2023 21:15:14
// Last Change on:  22.12.2026
// Copied on: 	    §{date_copy_created}
// Module Name:     TOP-MODULE for Art7-FPGA
//////////////////////////////////////////////////////////////////////////////////

// UART_CNT_BAUDRATE = 216 --> UART_BAUD = 115.200
module TOP_MODULE#(
    parameter integer UART_CNT_BAUDRATE = 216,
    parameter integer TEST_ENV_CMDS_BITWIDTH = 2,
    parameter integer TEST_ENV_ADR_WIDTH = 6,
    parameter integer TEST_ENV_DATA_BITWIDTH = 16
)(
    // --- Global signals
    input wire          CLK_SYS,
    input wire          RSTN,
    // --- General purpose I/O
    output wire [3:0]   LED,
    input wire          UPSTREAM_READY,     // Switch SW0
    // --- UART Communication
    output wire         UART_TX,
    input wire          UART_RX
);
    localparam UART_BITWIDTH = 8;
    // Complete bytes are transferred, the unused bits in front of CMD are zero
    localparam integer UART_FIFO_BYTE_SIZE = (TEST_ENV_CMDS_BITWIDTH + TEST_ENV_ADR_WIDTH + TEST_ENV_DATA_BITWIDTH + 7) / UART_BITWIDTH;
    localparam integer NUM_DUT = 1;
    
    //Signals for UART module
    wire uart_mod_rdy, uart_mod_start;
    wire [UART_BITWIDTH-1:0] data_uart_to_fifo, data_fifo_to_uart;
    
    wire uart_fifo_rdy;
    wire [UART_BITWIDTH*UART_FIFO_BYTE_SIZE-1:0] data_fifo_to_mid, data_mid_to_fifo;
    
    wire dut_start_flag, dut_rdy, dut_rnw;  
    wire [$clog2(NUM_DUT):0] dut_sel;
    wire [TEST_ENV_ADR_WIDTH-1:0] dut_adr;
    wire [TEST_ENV_DATA_BITWIDTH-1:0] dut_din, dut_dout;
    wire [127:0] dut_header;
    
    // --- Handshake, shown on the LEDs (no MCU on this board)
    // LED[3]: DOWNSTREAM_READY, the DUT is done
    // LED[2]: UPSTREAM_READY, the receiver can take data. Without a MCU it is set with the switch SW0
    reg [1:0] shift_upstream;
    wire upstream_rdy;
    always@(posedge CLK_SYS) begin
        shift_upstream <= {shift_upstream[0], UPSTREAM_READY};
    end
    assign upstream_rdy = shift_upstream[1];

    //Interface for Debugging modules
    assign LED[3:1] = {dut_rdy, upstream_rdy, dut_start_flag};
    
    //##########################################################
    //UNTER-MODULE: DEVICE UNDER TEST    
    TEST_ENVIRONMENT#(
        .NUM_DUT(NUM_DUT),
        .BITWIDTH_DATA(TEST_ENV_DATA_BITWIDTH), 
        .BITWIDTH_ADR(TEST_ENV_ADR_WIDTH),
        .UINT_DATATYPE(1'd1)
    ) DUT(
        .CLK(CLK_SYS),
        .RSTN(RSTN),
        .START_FLAG(dut_start_flag),
        .UPSTREAM_READY(upstream_rdy),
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
        .NSAMP(4)
    ) UART_MOD (
        .CLK_SYS(CLK_SYS),
        .RSTN(RSTN),
        .RX(UART_RX),
        .TX(UART_TX),
        .UART_START_FLAG(uart_mod_start),
        .UART_DIN(data_fifo_to_uart),
        .UART_DOUT(data_uart_to_fifo),
        .UART_RDY(uart_mod_rdy)
    );
    UART_FIFO#(
        .FIFO_SIZE(UART_FIFO_BYTE_SIZE),
        .BITWIDTH(UART_BITWIDTH)
    ) UART_FIFO(
        .CLK_SYS(CLK_SYS),
        .RSTN(RSTN),
        .START_FLAG(1'd0),
        .UART_START_FLAG(uart_mod_start),
        .UART_RDY_FLAG(uart_mod_rdy),
        .UART_DIN(data_uart_to_fifo),
        .UART_DOUT(data_fifo_to_uart),
        .FIFO_IN(data_mid_to_fifo),
        .FIFO_OUT(data_fifo_to_mid),
        .FIFO_RDY(uart_fifo_rdy)  
    );
    UART_MIDDLEWARE#(
        .FIFO_SIZE(UART_FIFO_BYTE_SIZE),
        .BITWIDTH(UART_BITWIDTH),
        .BITWIDTH_CMDS(TEST_ENV_CMDS_BITWIDTH),
        .BITWIDTH_DATA(TEST_ENV_DATA_BITWIDTH),
        .BITWIDTH_ADR(TEST_ENV_ADR_WIDTH),
        .NUM_DUT(NUM_DUT)
    ) MIDDLEWARE(
        .CLK_SYS(CLK_SYS),
        .RSTN(RSTN),
        .FIFO_RDY(uart_fifo_rdy),
        .FIFO_DIN(data_fifo_to_mid),
        .FIFO_DOUT(data_mid_to_fifo),
        .LED_CONTROL(LED[0]),
        .DUT_DO_TEST(dut_start_flag),
        .DUT_SEL(dut_sel),
        .DUT_DIN(dut_din),
        .DUT_DOUT(dut_dout),
        .DUT_ADR(dut_adr),
        .DUT_RnW(dut_rnw),
        .DUT_HEADER(dut_header)
    );
endmodule
