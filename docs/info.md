## How it works

This is a 4-bit binary up-counter built from four D flip-flops. All flip-flops share the dedicated `CLK` input. On each rising edge, the count increases by one and wraps from 15 to 0. The dedicated active-low `RST_N` input clears the count to zero.

The next-state logic is `D0 = !Q0`, `D1 = Q1 XOR Q0`, `D2 = Q2 XOR (Q1 AND Q0)`, and `D3 = Q3 XOR (Q2 AND Q1 AND Q0)`. Outputs `uo[0:3]` are `Q0` through `Q3`, with `Q0` the least significant bit. Outputs `uo[4:7]` are held low. No general-purpose inputs or bidirectional pins are used.

## How to test

1. In Wokwi, start the simulation and press RESET to set the count to `0000`.
2. Select the Step clock source and press Step. Read `OUT3 OUT2 OUT1 OUT0` as a binary number: `0000, 0001, 0010`, and so on through `1111`, then back to `0000`.
3. Press RESET at any count. All four count outputs should return to zero.

The template seven-segment display has segments A-D connected to `OUT0-OUT3`. It indicates individual bits; it does not decode the count into a decimal digit.

## External hardware

No external hardware is required beyond the Tiny Tapeout demo board's clock, reset, and output indicators.
