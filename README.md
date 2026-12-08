# 16-bit Programmable Timer and PWM

Single-clock GF180 Tiny Tapeout project by Chen Guofan. The manufacturing
source is `src/project.v`; the Wokwi custom chip uses that same module and
a scalar-pin adapter. The original four-bit Wokwi project is the starting
point, not the manufacturing source for this revision.

See [the register map and host protocol](docs/info.md).

Features: 16-bit period, 8-bit prescaler, programmable PWM (including 0%
and 100%), pause/resume, atomic parameter apply with phase restart,
sticky terminal-count flag with mask, and coherent count snapshot.

Tests exercise public pins only and run against both RTL and the generated
post-layout netlist. `test/test.py` covers reset, register readback, atomic
apply, WR edge detection, pause/enable, random PWM parameters, maximum
prescaler, interrupt behavior, and the full 16-bit rollover.

No source change itself updates the submitted fabrication revision.

## Run tests

Install Icarus Verilog and the packages in `test/requirements.txt`, then:

```
cd test
make
python -m cocotb_tools.check_results results.xml
```

## Wokwi demonstration

https://wokwi.com/projects/482812490247120897

Use the DATA switches, ADDR switches, and WRITE button. Configure while
paused, APPLY, then set CTRL=7 to enable counting, PWM and IRQ. The output
LEDs show register readback and the dedicated PWM/IRQ/RUNNING signals.
