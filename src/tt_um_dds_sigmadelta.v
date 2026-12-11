/* Copyright (c) 2026 Vivek Adi
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

module tt_um_dds_sigmadelta (
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input  wire       ena,
    input  wire       clk,
    input  wire       rst_n
);
    // Every state element is clocked by clk; serial pins are sampled inputs.
    // MOSI must be stable before SCLK rises; see docs/info.md for timing.
    (* async_reg = "true" *) reg [4:0] input_meta;
    (* async_reg = "true" *) reg [4:0] input_sync;
    reg sclk_prev, latch_prev;
    wire shift_edge = input_sync[0] & ~sclk_prev;
    wire latch_edge = input_sync[2] & ~latch_prev;
    reg [23:0] shift_reg;
    reg [23:0] ftw;
    reg [23:0] phase;
    reg [10:0] sigma_acc;

    // Track edges even while disabled, so enabling does not replay old strobes.
    always @(posedge clk) begin
        if (!rst_n) begin
            input_meta <= 5'b0;
            input_sync <= 5'b0;
            sclk_prev <= 1'b0;
            latch_prev <= 1'b0;
        end else begin
            input_meta <= ui_in[4:0];
            input_sync <= input_meta;
            sclk_prev <= input_sync[0];
            latch_prev <= input_sync[2];
        end
    end

    // Quarter-wave midpoint samples: 64 phase bins, 16 magnitudes.
    wire [3:0] sine_addr = phase[22] ? ~phase[21:18] : phase[21:18];
    reg [8:0] sine_mag;
    always @* begin
        case (sine_addr)
      4'd0: sine_mag = 9'd25;
      4'd1: sine_mag = 9'd75;
      4'd2: sine_mag = 9'd124;
      4'd3: sine_mag = 9'd172;
      4'd4: sine_mag = 9'd218;
      4'd5: sine_mag = 9'd263;
      4'd6: sine_mag = 9'd304;
      4'd7: sine_mag = 9'd343;
      4'd8: sine_mag = 9'd379;
      4'd9: sine_mag = 9'd410;
      4'd10: sine_mag = 9'd438;
      4'd11: sine_mag = 9'd462;
      4'd12: sine_mag = 9'd481;
      4'd13: sine_mag = 9'd496;
      4'd14: sine_mag = 9'd505;
      4'd15: sine_mag = 9'd510;
            default: sine_mag = 9'd0;
        endcase
    end
    wire [9:0] sine_wave = phase[23] ? (10'd511 - {1'b0, sine_mag})
                                           : (10'd512 + {1'b0, sine_mag});
    wire [9:0] triangle_wave = phase[23] ? ~phase[22:13] : phase[22:13];
    reg [9:0] wave_out;
    always @* begin
        case (input_sync[4:3])
            2'b00: wave_out = sine_wave;
            2'b01: wave_out = triangle_wave;
            2'b10: wave_out = phase[23:14];
            2'b11: wave_out = {10{phase[23]}};
            default: wave_out = 10'd0;
        endcase
    end

    always @(posedge clk) begin
        if (!rst_n) begin
            shift_reg <= 24'd0;
            ftw <= 24'd671;
            phase <= 24'd0;
            sigma_acc <= 11'd0;
        end else if (ena) begin
            if (shift_edge)
                shift_reg <= {shift_reg[22:0], input_sync[1]};
            // Latch copies the previously shifted word. Keep strobes separate.
            if (latch_edge)
                ftw <= shift_reg;
            phase <= phase + ftw;
            // Retain the residue; the carry is the next PDM output bit.
            sigma_acc <= {1'b0, sigma_acc[9:0]} + {1'b0, wave_out};
        end
    end

    // Sample output blanking on clk, matching the synchronous core controls.
    // Avoid a direct high-fanout reset/enable path from input to output pins.
    reg output_active;
    always @(posedge clk)
        output_active <= rst_n && ena;

    assign uo_out = output_active ? {wave_out[9:3], sigma_acc[10]} : 8'b0;
    // Independent serial popcount: no DDS state or signal feeds this core.
    wire pop_serial_out, pop_valid, pop_busy, pop_done;
    popcount128_serial popcount (
        .clk(clk), .rst_n(rst_n), .ena(ena),
        .serial_in(uio_in[0]), .start(uio_in[1]),
        .serial_out(pop_serial_out), .output_valid(pop_valid),
        .busy(pop_busy), .done(pop_done)
    );
    assign uio_out = output_active
                     ? {2'b00, pop_serial_out, pop_done, pop_busy, pop_valid, 2'b00}
                     : 8'b0;
    assign uio_oe = 8'h3c;  // uio[5:2] outputs; remaining pins are inputs.
    wire _unused = &{ui_in[7:5], uio_in[7:2], 1'b0};
endmodule
