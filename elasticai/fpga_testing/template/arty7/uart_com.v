//////////////////////////////////////////////////////////////////////////////////
// Company:         University of Duisburg-Essen, Intelligent Embedded Systems Lab
// Engineer:        AE
//
// Create Date:     14:15:47 03/05/2019
// Last Change on:  25.12.2026
// Copied on: 	    §{date_copy_created}
// Module Name:     UART Physical Implementation 
// Target Devices:  FPGA
// Tool Versions:   1v1
// Processing:      Oversampling the RX/TX lines for protocol handling (LSB first)
// Dependencies:    None
//
// State: 	        Works on hardware!
// Improvements:    None
// Comments:        Receiving and sending run at the same time: each received byte starts the transmission of one
//                  byte (UART_DIN). A low level on RX shorter than a quarter of a bit is no start bit
// Parameters:      BITRATE     --> Factor for building the BAUDRATE
//                  BITWIDTH    --> BITWIDTH FOR DATA TRANSMISSION
//                  NSAMP       --> Oversampling ratio of UART input (at least 4)
//////////////////////////////////////////////////////////////////////////////////
// Calculating the variable: cntCYC = f_sys/(n* BAUDRATE), mit f_sys = 100 MHz (=Sampling rate)
// Example #1: BAUDRATE = 115.200 (n = 4) --> 217
// Example #2: BAUDRATE = 921.600 (n = 4) --> 27


module UART_COM#(
    parameter integer BITRATE = 'd26,
    parameter integer BITWIDTH = 'd8,
    parameter integer NSAMP = 'd4
)(
    input wire CLK_SYS,
    input wire RSTN,
    // --- Communication signals (from external device)
    input wire RX,
    output reg TX,
    // --- Controlling the Middleware / FIFO buffer (FPGA internal)
    input wire UART_START_FLAG,
    input wire [BITWIDTH-'d1:0] UART_DIN,
    output reg [BITWIDTH-'d1:0] UART_DOUT,
    output wire UART_RDY
);
    localparam STATE_IDLE = 2'd0, STATE_START = 2'd1, STATE_READ = 2'd2, STATE_STOP = 2'd3;
    localparam integer BIT_CYCLES = BITRATE * NSAMP;
    localparam integer BIT_HALF = BIT_CYCLES / 2;

    // ----------------------------- RECEIVING -----------------------------
    reg [1:0] state;
    reg [2:0] shift_rx;
    reg [1:0] samples;
    reg [BITWIDTH-'d1:0] buffer_rx;
    reg [$clog2(BIT_CYCLES)-'d1:0] cnt_rx;
    reg [$clog2(BITWIDTH)-'d1:0] bit_rx;
    reg rx_active;
    wire rx_sync, rx_falling, rx_value, rx_sample_done, rx_bit_done, rx_start_valid;

    // RX is asynchronous to CLK_SYS: two flip-flops for synchronisation, the third one for edge detection
    assign rx_sync = shift_rx[1];
    assign rx_falling = shift_rx[2] && !shift_rx[1];
    // Majority of three samples around the middle of the bit
    assign rx_value = (samples[0] && samples[1]) || (samples[0] && rx_sync) || (samples[1] && rx_sync);
    assign rx_sample_done = (cnt_rx == BIT_HALF + BITRATE);
    assign rx_bit_done = (cnt_rx == BIT_CYCLES-'d1);
    assign rx_start_valid = (state == STATE_START) && rx_sample_done && !rx_value;

    always@(posedge CLK_SYS) begin
        if(!RSTN) begin
            state <= STATE_IDLE;
            shift_rx <= 3'b111;
            samples <= 2'b11;
            buffer_rx <= 'd0;
            cnt_rx <= 'd0;
            bit_rx <= 'd0;
            rx_active <= 1'd0;
            UART_DOUT <= 'd0;
        end else begin
            shift_rx <= {shift_rx[1:0], RX};
            samples <= (cnt_rx == BIT_HALF - BITRATE || cnt_rx == BIT_HALF) ? {samples[0], rx_sync} : samples;
            cnt_rx <= (state == STATE_IDLE || rx_bit_done) ? 'd0 : cnt_rx + 'd1;
            case(state)
                STATE_IDLE: begin
                    bit_rx <= 'd0;
                    state <= (rx_falling) ? STATE_START : STATE_IDLE;
                end
                STATE_START: begin
                    rx_active <= rx_active || rx_start_valid;
                    if(rx_sample_done && rx_value) begin
                        state <= STATE_IDLE;    // Only a glitch
                    end else begin
                        state <= (rx_bit_done) ? STATE_READ : STATE_START;
                    end
                end
                STATE_READ: begin
                    buffer_rx <= (rx_sample_done) ? {rx_value, buffer_rx[BITWIDTH-'d1:1]} : buffer_rx;
                    if(rx_bit_done) begin
                        bit_rx <= bit_rx + 'd1;
                        state <= (bit_rx == BITWIDTH-'d1) ? STATE_STOP : STATE_READ;
                    end
                end
                STATE_STOP: begin
                    // Ready in the middle of the stop bit, so the next start bit is not missed
                    if(cnt_rx == BIT_HALF) begin
                        UART_DOUT <= buffer_rx;
                        rx_active <= 1'd0;
                        state <= STATE_IDLE;
                    end
                end
            endcase
        end
    end

    // ------------------------------ SENDING ------------------------------
    reg [BITWIDTH-'d1:0] buffer_tx;
    reg [$clog2(BIT_CYCLES)-'d1:0] cnt_tx;
    reg [$clog2(BITWIDTH+'d2)-'d1:0] bit_tx;    // 0 = start bit, 1 ... BITWIDTH = data, BITWIDTH + 1 = stop bit
    reg tx_active, tx_only;
    wire tx_free, tx_start_only;

    // A new byte can start in the second half of the stop bit, if the other device is a bit faster
    assign tx_free = !tx_active || (bit_tx == BITWIDTH+'d1 && cnt_tx >= BIT_HALF);
    assign tx_start_only = UART_START_FLAG && UART_RDY;
    assign UART_RDY = !rx_active && !tx_only;

    always@(posedge CLK_SYS) begin
        if(!RSTN) begin
            TX <= 1'd1;
            buffer_tx <= 'd0;
            cnt_tx <= 'd0;
            bit_tx <= 'd0;
            tx_active <= 1'd0;
            tx_only <= 1'd0;
        end else if((rx_start_valid || tx_start_only) && tx_free) begin
            TX <= 1'd0;
            cnt_tx <= 'd0;
            bit_tx <= 'd0;
            tx_active <= 1'd1;
            tx_only <= !rx_start_valid;
        end else if(tx_active) begin
            if(cnt_tx == BIT_CYCLES-'d1) begin
                cnt_tx <= 'd0;
                bit_tx <= bit_tx + 'd1;
                if(bit_tx == 'd0) begin
                    // The FIFO updates UART_DIN during the start bit
                    TX <= UART_DIN[0];
                    buffer_tx <= {1'd1, UART_DIN[BITWIDTH-'d1:1]};
                end else if(bit_tx <= BITWIDTH) begin
                    TX <= buffer_tx[0];         // The ones shifted in deliver the stop bit
                    buffer_tx <= {1'd1, buffer_tx[BITWIDTH-'d1:1]};
                end else begin
                    tx_active <= 1'd0;
                    tx_only <= 1'd0;
                end
            end else begin
                cnt_tx <= cnt_tx + 'd1;
            end
        end
    end
endmodule
