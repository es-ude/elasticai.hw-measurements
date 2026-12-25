# Device Arty7 DevBoard with: xc7a35ticsg324-1L, XC7A100TCSG324-1
# ************************ I/O Definition ************************************
# CLOCK AND RESET
set_property -dict {PACKAGE_PIN E3  IOSTANDARD LVCMOS33} [get_ports CLK_SYS]
set_property -dict {PACKAGE_PIN C2  IOSTANDARD LVCMOS33} [get_ports RSTN]
set_property PULLUP true [get_ports RSTN]

# --- I/O
set_property -dict {PACKAGE_PIN T10 IOSTANDARD LVCMOS33} [get_ports {LED[3]}]
set_property -dict {PACKAGE_PIN T9  IOSTANDARD LVCMOS33} [get_ports {LED[2]}]
set_property -dict {PACKAGE_PIN J5  IOSTANDARD LVCMOS33} [get_ports {LED[1]}]
set_property -dict {PACKAGE_PIN H5  IOSTANDARD LVCMOS33} [get_ports {LED[0]}]

# Switch SW0
#set_property -dict {PACKAGE_PIN A8  IOSTANDARD LVCMOS33} [get_ports SW0]

# --- UART
set_property -dict {PACKAGE_PIN D10 IOSTANDARD LVCMOS33} [get_ports UART_TX]
set_property -dict {PACKAGE_PIN A9  IOSTANDARD LVCMOS33} [get_ports UART_RX]
set_property PULLUP true [get_ports UART_TX]
set_property PULLUP true [get_ports UART_RX]

# --- Timing Constraints (oscillator with 100 MHz)
create_clock -add -name clk_sys -period 10 [get_ports CLK_SYS]

# nextpnr-xilinx ignores the following command with a warning, Vivado evaluates it
set_false_path -from [get_ports RSTN]

# --- Faster start from the flash (only Vivado evaluates these settings)
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
set_property BITSTREAM.CONFIG.CONFIGRATE 50 [current_design]
set_property BITSTREAM.CONFIG.SPI_BUSWIDTH 1 [current_design]
