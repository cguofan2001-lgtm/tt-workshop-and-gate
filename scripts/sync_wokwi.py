"""Generate the Wokwi scalar adapter around the exact manufacturing RTL.

Run from any directory. Commit the generated files with RTL changes and
copy timer16.chip.v and timer16.chip.json into the hosted Wokwi project.
--check fails if the repository's generated model is stale.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = """// Scalar Wokwi adapter. Core below is copied verbatim from src/project.v.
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

"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    pins = ["CLK", "RST_N", "WR"]
    pins += [f"A{i}" for i in range(4)]
    pins += [f"D{i}" for i in range(8)]
    pins += [f"R{i}" for i in range(8)] + ["PWM", "IRQ", "RUN"]
    outputs = {
        "timer16.chip.v": WRAPPER + (ROOT / "src/project.v").read_text(),
        "timer16.chip.json": json.dumps({"name": "timer16",
            "author": "Chen Guofan", "pins": pins, "controls": []}, indent=2) + "\n",
    }
    dest = ROOT / "wokwi"
    if not args.check:
        dest.mkdir(exist_ok=True)
    for name, content in outputs.items():
        target = dest / name
        if args.check:
            assert target.exists() and target.read_text() == content, f"Stale Wokwi model: {name}"
        else:
            target.write_text(content, newline="\n")
    print("Wokwi model matches manufacturing RTL")


if __name__ == "__main__":
    main()
