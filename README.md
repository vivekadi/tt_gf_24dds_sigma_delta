# DDS, sigma-delta DAC and serial popcount — Tiny Tapeout GF180

Digital-only Verilog for `tt_um_dds_sigmadelta`, targeting one GF180 Tiny
Tapeout tile at 25 MHz. Implements a serial 24-bit frequency register, a
24-bit phase accumulator, sine/triangle/sawtooth/square waveforms, and a
10-bit first-order one-bit PDM DAC. Reset starts an approximately 1 kHz sine.
An independent 128-bit serial population counter uses `uio[0:5]`; both blocks
run concurrently. See [the combined pinout and protocols](docs/info.md).

See [design, pinout, programming protocol and bring-up](docs/info.md) and
[the original plan](Documents/gf180_tiny_tapeout_1x1_plan.md).

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r test/requirements.txt
make lint
make test
make synth
```

Requires Make, Python, Icarus Verilog, Verilator and Yosys. No PDK is required
for these RTL tests and generic synthesis. GF180 mapped area, 40 ns timing,
1x1 fit, DRC/LVS and physical readiness require the hosted GDS/precheck build.
See [verification evidence and remaining checks](docs/verification.md).

Submission configuration and workflows are based on the official
[TinyTapeout/ttgf-verilog-template](https://github.com/TinyTapeout/ttgf-verilog-template),
commit `e0d770f2c5683019858465324f6a4c36e94504db` (retrieved 2026-12-11).
The template uses `TinyTapeout/tt-gds-action@ttgf26c` and `gf180mcuD`.
Confirm the selected shuttle accepts that flow before final submission.
GitHub workflows run RTL tests, documentation, GDS, precheck and gate-level
simulation on push. Enable repository Actions and GitHub Pages (Actions
source) for the hosted viewer. Uploading the repository does not itself
reserve a shuttle slot or complete the Tiny Tapeout order/submission.

Apache-2.0 license.
