//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     19.04.2023 21:15:14
// Last Change on:  25.12.2026
// Copied on: 	    §{date_copy_created}
// Module Name:     TOP-MODULE for elasticAI.hardware ENv5
//////////////////////////////////////////////////////////////////////////////////


module TOP_MODULE#(
    parameter integer TEST_ENV_ADR_WIDTH = 6,
    parameter integer TEST_ENV_DATA_BITWIDTH = 16
)(
    // --- Global signals
    input wire          CLK_SYS,
    input wire          RSTN,
    // --- General purpose I/O
    output wire         LED,
    output wire         FPGA_DONE,  // High as soon as the FPGA is configured
    // --- UART Communication
    output wire         SPI_MISO,
    input wire          SPI_MOSI,
    input wire          SPI_SCLK,
    input wire          SPI_CSN
);

	// Complete bytes are transferred, the unused bits in front of CMD are zero
	localparam SPI_BITWIDTH = 8 * ((2 + TEST_ENV_ADR_WIDTH + TEST_ENV_DATA_BITWIDTH + 7) / 8);
    
    // --- Reset, synchronous to CLK_SYS: all modules leave it in the same clock cycle
    (* ASYNC_REG = "TRUE" *) reg [1:0] shift_rstn = 2'd0;
    wire rstn_sync;
    assign rstn_sync = shift_rstn[1];
    always@(posedge CLK_SYS) begin
        shift_rstn <= {shift_rstn[0], RSTN};
    end

    //Signals for SPI module
    wire spi_mod_rdy;
    wire [SPI_BITWIDTH-1:0] data_spi_to_mid, data_mid_to_spi;
    
    wire dut_start_flag, dut_stop_flag, dut_rdy, dut_rnw;  
    wire [5:0] dut_sel;
    wire [TEST_ENV_ADR_WIDTH-1:0] dut_adr;
    wire [TEST_ENV_DATA_BITWIDTH-1:0] dut_din, dut_dout;
    wire [159:0] dut_header;
    
    // --- Configuration done
    // The DONE pin of the FPGA is not available for the MCU on the ENv5 (error of the board). So the end of the startup
    // (EOS), which is the same event, is passed to a GPIO of the MCU. All other functions of the primitive are not used
`ifdef SIMULATION
    assign FPGA_DONE = 1'd1;
`else
    STARTUPE2#(
        .PROG_USR("FALSE"),
        .SIM_CCLK_FREQ(0.0)
    ) STARTUP (
        .CFGCLK(),
        .CFGMCLK(),
        .EOS(FPGA_DONE),
        .PREQ(),
        .CLK(1'd0),
        .GSR(1'd0),
        .GTS(1'd0),
        .KEYCLEARB(1'd1),
        .PACK(1'd0),
        .USRCCLKO(1'd0),
        .USRCCLKTS(1'd1),
        .USRDONEO(1'd1),
        .USRDONETS(1'd1)
    );
`endif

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
    SPI_SLAVE_WCLK#(
        .BITWIDTH(SPI_BITWIDTH),
        .CPOL(1'd0),
        .CPHA(1'd0),
        .MSB(1'd1)
    ) SPI_MOD (
        .CLK_SYS(CLK_SYS),
        .RSTN(rstn_sync),
        .CSN(SPI_CSN),
        .SCLK(SPI_SCLK),
        .MOSI(SPI_MOSI),
        .MISO(SPI_MISO),
        .DFROM_MIDDLEWARE(data_mid_to_spi),
        .DFOR_MIDDLEWARE(data_spi_to_mid),
        .DRDY(spi_mod_rdy)
    );
    TEST_MIDDLEWARE#(
        .BITWIDTH_DATA(TEST_ENV_DATA_BITWIDTH),
        .BITWIDTH_ADR(TEST_ENV_ADR_WIDTH)
    ) MIDDLEWARE(
        .CLK_SYS(CLK_SYS),
        .RSTN(rstn_sync),
        .FIFO_RDY(spi_mod_rdy),
        .FIFO_DIN(data_spi_to_mid),
        .FIFO_DOUT(data_mid_to_spi),
        .LED_CONTROL(LED),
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
