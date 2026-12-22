//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     19.04.2023 21:15:14
// Last Change on:  22.12.2026
// Copied on: 	    §{date_copy_created}
// Module Name:     TOP-MODULE for elasticAI.hardware ENv6.mini
//////////////////////////////////////////////////////////////////////////////////


module TOP_MODULE#(
    parameter integer TEST_ENV_CMDS_BITWIDTH = 2,
    parameter integer TEST_ENV_ADR_WIDTH = 6,
    parameter integer TEST_ENV_DATA_BITWIDTH = 16
)(
    // --- Global signals
    input wire          CLK_SYS_EXT,
    input wire          RSTN,
    // --- General purpose I/O
    output wire         LED,
    output wire         DOWNSTREAM_READY,
    input wire          UPSTREAM_READY,
    output wire  [7:0]  PMOD,
    input wire          TRGG_EXT,
    // --- SPI Communication
    output wire         SPI_MISO,
    input wire          SPI_MOSI,
    input wire          SPI_SCLK,
    input wire          SPI_CSN
    // --- I2C Communication
    //input wire          I2C_SCL,
    //input wire          I2C_SDA
);

	// Complete bytes are transferred, the unused bits in front of CMD are zero
	localparam SPI_BITWIDTH = 8 * ((TEST_ENV_CMDS_BITWIDTH + TEST_ENV_ADR_WIDTH + TEST_ENV_DATA_BITWIDTH + 7) / 8);
    localparam integer NUM_DUT = 1;

    wire CLK_SYS;
    // --- Using the internal clock
    /*wire CLK_OSC;
    SB_HFOSC #(
        .CLKHF_DIV("0b10")  // 00=48MHz, 01=24MHz, 10=12MHz, 11=6MHz
    ) hfosc_inst (
        .CLKHFPU(1'b1),
        .CLKHFEN(1'b1),
        .CLKHF(CLK_SYS_EXT)
    );*/
    // --- Clock buffer (bypassed in simulation, because the primitive SB_GB is not available)
`ifdef SIMULATION
    assign CLK_SYS = CLK_SYS_EXT;
`else
    SB_GB gb_inst (
        .USER_SIGNAL_TO_GLOBAL_BUFFER(CLK_SYS_EXT),
        .GLOBAL_BUFFER_OUTPUT(CLK_SYS)
    );
`endif

    //Signals for SPI module
    wire spi_mod_rdy;
    wire [SPI_BITWIDTH-1:0] data_spi_to_mid, data_mid_to_spi;

    wire dut_start_flag, dut_rdy, dut_rnw;
    wire [$clog2(NUM_DUT):0] dut_sel;
    wire [TEST_ENV_ADR_WIDTH-1:0] dut_adr;
    wire [TEST_ENV_DATA_BITWIDTH-1:0] dut_din, dut_dout;
    wire [127:0] dut_header;

    //Interface for Debugging modules
    // --- Handshake with the MCU
    // DOWNSTREAM_READY: the DUT is done (FPGA -> MCU)
    // UPSTREAM_READY:   the receiver can take data (MCU -> FPGA)
    reg [1:0] shift_upstream;
    wire upstream_rdy;
    always@(posedge CLK_SYS) begin
        shift_upstream <= {shift_upstream[0], UPSTREAM_READY};
    end
    assign upstream_rdy = shift_upstream[1];
    assign DOWNSTREAM_READY = dut_rdy;
    assign PMOD = 8'b10101010;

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
    SPI_SLAVE_WCLK#(
        .BITWIDTH(SPI_BITWIDTH),
        .CPOL(1'd0),
        .CPHA(1'd0),
        .MSB(1'd1)
    ) SPI_MOD (
        .CLK_SYS(CLK_SYS),
        .RSTN(RSTN),
        .CSN(SPI_CSN),
        .SCLK(SPI_SCLK),
        .MOSI(SPI_MOSI),
        .MISO(SPI_MISO),
        .DFROM_MIDDLEWARE(data_mid_to_spi),
        .DFOR_MIDDLEWARE(data_spi_to_mid),
        .DRDY(spi_mod_rdy)
    );
    SPI_MIDDLEWARE#(
        .BITWIDTH(SPI_BITWIDTH),
        .BITWIDTH_CMDS(TEST_ENV_CMDS_BITWIDTH),
        .BITWIDTH_DATA(TEST_ENV_DATA_BITWIDTH),
        .BITWIDTH_ADR(TEST_ENV_ADR_WIDTH),
        .NUM_DUT(NUM_DUT)
    ) MIDDLEWARE(
        .CLK_SYS(CLK_SYS),
        .RSTN(RSTN),
        .FIFO_RDY(spi_mod_rdy),
        .FIFO_DIN(data_spi_to_mid),
        .FIFO_DOUT(data_mid_to_spi),
        .LED_CONTROL(LED),
        .DUT_DO_TEST(dut_start_flag),
        .DUT_SEL(dut_sel),
        .DUT_DIN(dut_din),
        .DUT_DOUT(dut_dout),
        .DUT_ADR(dut_adr),
        .DUT_RnW(dut_rnw),
        .DUT_HEADER(dut_header)
    );
endmodule
