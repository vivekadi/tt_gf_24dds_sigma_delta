/*
 * Copyright (c) 2026 Pramod B N
 * SPDX-License-Identifier: Apache-2.0
 * Adapted from ripple_carry_adder-main/src/project.v for the combined tile:
 * explicit core ports, synchronous reset, and tile-enable pause support.
 */
`default_nettype none

module popcount128_serial (
    input wire clk,
    input wire rst_n,
    input wire ena,
    input wire serial_in,
    input wire start,
    output reg serial_out,
    output reg output_valid,
    output reg busy,
    output reg done
);
    // Internal registers
    reg [7:0] accumulator;
    reg [7:0] output_shift;

    reg [6:0] bit_index;
    reg [3:0] output_count;

    reg output_phase;

    // Main sequential logic
    always @(posedge clk) begin

        if (!rst_n) begin

            accumulator  <= 8'd0;
            output_shift <= 8'd0;

            bit_index    <= 7'd0;
            output_count <= 4'd0;

            busy         <= 1'b0;
            output_phase <= 1'b0;

            serial_out   <= 1'b0;
            output_valid <= 1'b0;
            done         <= 1'b0;

        end else if (ena) begin

            // Default pulse signals
            output_valid <= 1'b0;
            done         <= 1'b0;

            // START begins a new 128-bit transaction
            if (start) begin

                accumulator  <= 8'd0;
                output_shift <= 8'd0;

                bit_index    <= 7'd0;
                output_count <= 4'd0;

                busy         <= 1'b1;
                output_phase <= 1'b0;

                serial_out   <= 1'b0;

            end

            // Input phase: receive 128 serial bits
            else if (busy && !output_phase) begin

                // Count incoming ones
                accumulator <= accumulator + {{7{1'b0}}, serial_in};

                // Check whether this is the 128th bit
                if (bit_index == 7'd127) begin

                    // Save final population count
                    output_shift <= accumulator + {{7{1'b0}}, serial_in};

                    // Switch to output phase
                    output_phase <= 1'b1;

                    // Eight output bits
                    output_count <= 4'd8;

                end else begin

                    bit_index <= bit_index + 1'b1;

                end

            end

            // Output phase: transmit 8 result bits
            else if (busy && output_phase) begin

                // Send least-significant bit first
                serial_out <= output_shift[0];

                // Shift result right
                output_shift <= {1'b0, output_shift[7:1]};

                // Output bit is valid
                output_valid <= 1'b1;

                if (output_count == 4'd1) begin

                    // All 8 result bits transmitted
                    output_count <= 4'd0;

                    output_phase <= 1'b0;
                    busy         <= 1'b0;

                    done         <= 1'b1;

                end else begin

                    output_count <= output_count - 1'b1;

                end

            end

        end
    end

endmodule
