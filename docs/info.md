## How it works

A single-channel 16-bit up-counter with an 8-bit clock prescaler, PWM
comparator and sticky terminal-count flag. All state uses the dedicated
`clk`. `rst_n` is synchronous and active low: hold it low for at least four
clock cycles. No input is used as a secondary clock.

The prescaler divides by `DIV+1`. The counter visits 0 through `TOP`, so
the PWM frequency is `f_clk / ((DIV+1)*(TOP+1))`. With PWM enabled, it is
high while `COUNT < DUTY`. The comparison is registered to avoid carry
propagation glitches at the output. DUTY=0 gives 0%; DUTY>TOP gives 100%.
CTRL.FULL gives 100% even when TOP=65535. PWM is forced low when stopped
or deselected. A terminal count sets PENDING; the IRQ mask controls its
output, not the stored flag. A new terminal event wins over IRQ clear.

### Pin interface

| Pins | Direction | Meaning |
|---|---|---|
| ui[7:0] | Input | Write data |
| uo[7:0] | Output | Register read data |
| uio[3:0] | Input | Register address |
| uio[4] | Input | WR rising-edge request |
| uio[5] | Output | PWM |
| uio[6] | Output | IRQ |
| uio[7] | Output | RUNNING |

### Host protocol

Address, data and WR pass through input synchronizers. Set address and
data with WR=0, wait at least four clock cycles, set WR=1 for at least
four cycles, then return WR=0 for at least four cycles. Keep address/data
unchanged throughout this transaction. One sustained high level creates
one write. This bundled-data protocol is required: separate synchronizers
alone do not guarantee coherent asynchronous multi-bit transfers.

Reads are combinational from the synchronized address. Keep WR low,
select the address, wait four clocks, then sample uo[7:0]. Use SNAPSHOT for
a coherent 16-bit reading; live bytes can change between reads. Keep WR
low around reset and selection changes. When ena=0 timer state freezes;
PWM/IRQ/RUNNING outputs go low. Host transactions are supported only
while the design is selected.

### Register map

| Hex | Register | Access | Reset / description |
|---|---|---|---|
| 0 | CTRL | R/W | 0; bit0 RUN, bit1 PWM_EN, bit2 IRQ_EN, bit3 FULL |
| 1 | DIV shadow | R/W | 0; divisor minus one |
| 2,3 | TOP shadow low, high | R/W | 255; terminal count inclusive |
| 4,5 | DUTY shadow low, high | R/W | 128; PWM high-count threshold |
| 6 | COMMAND | W | bit0 APPLY, bit1 CLEAR, bit2 SNAPSHOT, bit3 ACK_IRQ |
| 7 | STATUS | R | bit0 PENDING, bit1 RUN |
| 8,9 | SNAPSHOT low, high | R | 0 |
| A,B | Live COUNT low, high | R | 0; not coherent across two reads |
| C | Active DIV | R | 0 |
| D,E | Active TOP low, high | R | 255 |
| F | VERSION | R | 0x10 |

APPLY copies all shadow parameters atomically into active registers and
clears count, prescaler and PENDING. It restarts the waveform immediately;
it does not promise a glitch-free cycle-boundary update. CLEAR resets the
phase and flag without changing active parameters. SNAPSHOT captures the
pre-update count at the command edge and holds it until the next snapshot.
RUN=0 holds count, clears the prescaler and mutes PWM. Resume begins a new
prescaler interval. Reserved CTRL bits read zero. Writes to read-only
registers are ignored. Combined APPLY/CLEAR takes priority over counting.

## How to test

1. Select the design and hold reset low for four clocks, then release.
2. Set CTRL=0. Write DIV=9, TOP=99 and DUTY=25 using low/high bytes.
3. Write COMMAND=1 to apply. Write CTRL=7 to start with PWM and IRQ enabled.
4. At a 1 MHz clock, expect PWM at 1 kHz with 25% duty cycle.
5. Write CTRL=6 to pause; PWM goes low and count holds. Resume with CTRL=7.
6. Write COMMAND=4; read addresses 8 and 9 for a coherent saved count.
7. After a period, IRQ is high. Pause, then write COMMAND=8 to acknowledge.
8. Test DUTY=0, DUTY>TOP, TOP=0, DIV=255 and reset during operation.

Automated RTL and gate-level tests use the same external pin interface.
The nominal host clock is 1 MHz (1000 ns). GDS precheck validates layout
rules and does not replace functional or timing verification.

## External hardware

The Tiny Tapeout demo board supplies clock/reset and can drive the bus.
A logic analyzer or oscilloscope can measure PWM and IRQ. Use the
appropriate board I/O voltage; these outputs are logic signals, not
power drivers for motors or other loads.
