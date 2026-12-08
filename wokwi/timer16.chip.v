// Scalar Wokwi adapter. Core below is copied verbatim from src/project.v.
module wokwi (input wire CLK, RST_N, WR, A0, A1, A2, A3,
    D0, D1, D2, D3, D4, D5, D6, D7,
    output wire R0, R1, R2, R3, R4, R5, R6, R7, PWM, IRQ, RUN);
wire [7:0] dout;
wire [7:0] unused_oe;
tt_um_cguofan_timer16 core (
    .clk(CLK), .rst_n(RST_N), .ena(1'b1),
    .ui_in({D7,D6,D5,D4,D3,D2,D1,D0}),
    .uio_in({3'b0,WR,A3,A2,A1,A0}),
    .uo_out({R7,R6,R5,R4,R3,R2,R1,R0}),
    .uio_out(dout), .uio_oe(unused_oe));
assign PWM=dout[5];
assign IRQ=dout[6];
assign RUN=dout[7];
endmodule

// Copyright (c) 2026 Chen Guofan
// SPDX-License-Identifier: Apache-2.0
`default_nettype none

// Single-clock timer. The host holds address/data stable around WR.
// Synchronizers reduce metastability risk; they do not make an arbitrary
// asynchronous bus atomic. See the documented host setup/hold protocol.
module tt_um_cguofan_timer16 (
    input wire [7:0] ui_in,
    output reg [7:0] uo_out,
    input wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input wire ena,
    input wire clk,
    input wire rst_n
);
    reg [7:0] data_meta, data_sync;
    reg [3:0] addr_meta, addr_sync;
    reg wr_meta, wr_sync, wr_prev;
    wire write_pulse = wr_sync & ~wr_prev;
    reg [3:0] control;
    reg [7:0] div_shadow, div_active, divider;
    reg [15:0] top_shadow, top_active;
    reg [15:0] duty_shadow, duty_active;
    reg [15:0] count, snapshot;
    reg pending, pwm_level;
    wire command = write_pulse && (addr_sync == 4'h6);
    wire apply_cmd = command && data_sync[0];
    wire clear_cmd = command && data_sync[1];
    wire clear_irq = command && data_sync[3];
    wire running = ena && control[0];
    // Register the comparator result so counter-bit carry propagation
    // cannot generate narrow PWM pulses on the physical output.
    wire [3:0] next_control = (write_pulse && addr_sync == 0) ?
                              data_sync[3:0] : control;
    wire [15:0] next_count = (apply_cmd || clear_cmd) ? 16'd0 :
        ((control[0] && divider == div_active) ?
        ((count == top_active) ? 16'd0 : count + 16'd1) : count);
    wire [15:0] next_duty = apply_cmd ? duty_shadow : duty_active;
    wire pwm = ena && pwm_level;
    assign uio_oe = 8'he0;
    assign uio_out = {running, (ena && control[2] && pending), pwm, 5'b0};
    wire _unused = &{1'b0, uio_in[7:5], data_sync[7:4]};

    // Reset is synchronous. Hold RST_N low for >= 4 clock cycles.
    always @(posedge clk) begin
        if (!rst_n) begin
            data_meta <= 0; data_sync <= 0;
            addr_meta <= 0; addr_sync <= 0;
            wr_meta <= 0; wr_sync <= 0; wr_prev <= 0;
        end else begin
            data_meta <= ui_in; data_sync <= data_meta;
            addr_meta <= uio_in[3:0]; addr_sync <= addr_meta;
            wr_meta <= uio_in[4]; wr_sync <= wr_meta;
            wr_prev <= wr_sync;
        end
    end

    always @(posedge clk) begin
        if (!rst_n) begin
            control <= 0;
            div_shadow <= 0; div_active <= 0; divider <= 0;
            top_shadow <= 16'd255; top_active <= 16'd255;
            duty_shadow <= 16'd128; duty_active <= 16'd128;
            count <= 0; snapshot <= 0; pending <= 0; pwm_level <= 0;
        end else if (ena) begin
            pwm_level <= next_control[0] && next_control[1] &&
                         (next_control[3] || (next_count < next_duty));
            if (write_pulse) begin
                case (addr_sync)
                    4'h0: control <= data_sync[3:0];
                    4'h1: div_shadow <= data_sync;
                    4'h2: top_shadow[7:0] <= data_sync;
                    4'h3: top_shadow[15:8] <= data_sync;
                    4'h4: duty_shadow[7:0] <= data_sync;
                    4'h5: duty_shadow[15:8] <= data_sync;
                    default: begin end
                endcase
            end
            // Snapshot captures the count before this edge's update.
            if (command && data_sync[2]) snapshot <= count;
            if (clear_irq) pending <= 0;
            if (apply_cmd) begin
                div_active <= div_shadow;
                top_active <= top_shadow;
                duty_active <= duty_shadow;
            end
            // APPLY restarts the phase and acknowledges the pending event.
            if (apply_cmd || clear_cmd) begin
                count <= 0; divider <= 0; pending <= 0;
            end else if (!control[0]) begin
                divider <= 0;
            end else if (divider == div_active) begin
                divider <= 0;
                if (count == top_active) begin
                    count <= 0;
                    // A new event wins over simultaneous clear_irq.
                    pending <= 1;
                end else count <= count + 16'd1;
            end else divider <= divider + 8'd1;
        end
    end

    always @* begin
        case (addr_sync)
            4'h0: uo_out = {4'b0, control};
            4'h1: uo_out = div_shadow;
            4'h2: uo_out = top_shadow[7:0];
            4'h3: uo_out = top_shadow[15:8];
            4'h4: uo_out = duty_shadow[7:0];
            4'h5: uo_out = duty_shadow[15:8];
            4'h6: uo_out = 0;
            4'h7: uo_out = {6'b0, control[0], pending};
            4'h8: uo_out = snapshot[7:0];
            4'h9: uo_out = snapshot[15:8];
            4'ha: uo_out = count[7:0];
            4'hb: uo_out = count[15:8];
            4'hc: uo_out = div_active;
            4'hd: uo_out = top_active[7:0];
            4'he: uo_out = top_active[15:8];
            4'hf: uo_out = 8'h10;
            default: uo_out = 0;
        endcase
    end
endmodule
`default_nettype wire
