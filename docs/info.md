# How it works

A 24-bit direct digital synthesizer (DDS) generates sine, triangle, sawtooth,
or square samples. A first-order 10-bit sigma-delta DAC converts each unsigned
sample to a one-bit pulse-density stream on `uo_out[0]`. Analog reconstruction
is external; this design contains no ADC, comparator, or analog macro. An independent 128-bit serial population counter occupies
uio[0:5] and runs concurrently with the DDS. The blocks share only clk, rst_n,
and ena; the popcount never reads DDS data or alters the tuning registers.

The phase accumulator advances once per enabled system clock. Its frequency is
`FTW * f_clk / 16777216`. At 25 MHz, resolution is 1.490116119 Hz. Reset loads
FTW 671 (`0x00029f`), giving 999.867916 Hz. For ordinary baseband operation use
FTW below `0x800000`; higher values alias. The 24-bit FTW sets frequency
resolution, not waveform amplitude resolution or spectral purity.

The sine uses a mirrored 16-entry quarter-wave LUT, producing 64 midpoint
samples per period, with a 10-bit unsigned output. Positive and negative
halves sum to 1023. The triangle uses 11 phase bits (10 magnitude bits),
the sawtooth uses the top 10 phase bits, and the square uses the phase MSB.
Wave selection is synchronized through two registers. `uo_out[7:1]` exposes
the current sample's top seven bits; the PDM bit corresponds to the sample
consumed at the preceding active clock edge, so these are not aligned samples.

The DAC retains a 10-bit residue and emits the carry from adding the next
sample. Its mean output is `sample / 1024`. Thus code 1023 has density
1023/1024, rather than continuous high. A constant sample produces exactly
`4 * sample` high bits over any 4096 enabled clocks.

## Interface

| Pin | Meaning |
| --- | --- |
| clk | 25 MHz target system clock; all registers use this clock |
| rst_n | Synchronous active-low reset, priority over ena |
| ena | High runs both cores; low freezes their state and blanks data/status outputs |
| ui_in[0] | Serial SCLK, sampled input (not a clock tree) |
| ui_in[1] | Serial MOSI, MSB first |
| ui_in[2] | Rising edge commits shift register to active FTW |
| ui_in[4:3] | 00 sine, 01 triangle, 10 sawtooth, 11 square |
| ui_in[7:5] | Unused; tie low |
| uo_out[0] | PDM output |
| uo_out[7:1] | wave_out[9:3] |
| uio[0] | Popcount serial input, synchronous to clk |
| uio[1] | Popcount START, sampled high restarts transaction |
| uio[2] | Popcount OUTPUT_VALID |
| uio[3] | Popcount BUSY |
| uio[4] | Popcount DONE |
| uio[5] | Popcount serial output, LSB first |
| uio[7:6] | Unused inputs; tie low |
| uio_oe | 0x3c: uio[5:2] are outputs, uio[1:0] and uio[7:6] are inputs |

Outputs are masked to zero on a rising system-clock edge that samples reset
asserted or ena low. Blanking is synchronous; allow a clock edge after changing
these controls.
Input synchronizers and edge history continue running while disabled;
strobes observed while disabled are discarded. Keep serial pins low for at
least four system clocks before re-enabling to drain any pending edges.
Changing ena does not restart phase. Reset restarts phase and the DAC residue.
FTW changes preserve phase continuity and take effect in the phase increment
on the clock after the commit. Waveform changes are live and may be discontinuous.

## Independent serial popcount

1. Hold START (uio[1]) high for one rising clk edge with ena high. BUSY rises;
   that edge clears the previous count and does not consume a data bit.
2. Lower START and supply 128 bits on uio[0], one per enabled rising clk edge.
   Meet input setup/hold relative to clk. There is no asynchronous serial-clock
   input or input synchronizer on this full-rate serial interface.
3. Starting on the next rising edge after bit 128, uio[5] presents the eight-bit
   count, LSB first, for eight enabled clock cycles. OUTPUT_VALID is high for
   each of those cycles, including zero-valued bits. Possible results are 0–128.
4. DONE is high for the eighth valid output bit, when BUSY falls. VALID and DONE
   fall on the next enabled clock. Serial output retains its last bit until
   START/reset or the next output bit. Always qualify it with OUTPUT_VALID.

The transaction requires 137 enabled edges including START: 1 start + 128
receive + 8 transmit. At 25 MHz this is 5.48 us without pauses. START is level
sensitive, not edge detected: holding it high repeatedly restarts the core.
START may abort and restart either input or output phase without disturbing
DDS operation. Shared synchronous reset aborts both cores. With ena low the
popcount state freezes and data/status outputs are blanked after a clock edge;
on resuming, the transaction continues. A synchronous host must pause its bit
stream while ena is low. Do not drive the chip's uio[5:2] output pins externally.

The core is adapted from Pramod B N's Apache-2.0 source in the supplied
`ripple_carry_adder-main.zip`, member `ripple_carry_adder-main/src/project.v`
(SHA-256 `7edabe269bad8e3be2c909210b9b5223c66c6bb81d808ac248ff2ceec7445833`).
The adaptation separates core ports, uses synchronous reset like the DDS, adds
ena pause support and remaps IO; it retains the original count/serialization
algorithm, level-sensitive restart and author copyright. Both use the existing
Apache-2.0 license. The original 100 kHz project setting is replaced by the
combined tile's 25 MHz target.

# How to test

1. Select the tile, hold ena high, keep serial controls low, and apply at least
   four system clocks with rst_n low. Release reset with the clock running.
2. Observe the default approximately 1 kHz sine samples on uo_out[7:1].
3. To program FTW, hold latch low and send exactly 24 bits, bit 23 first.
   Set MOSI while SCLK is low, at least four system clocks before raising SCLK.
   Hold SCLK high for at least four clocks, then low for at least four clocks.
   Maximum recommended SCLK is f_clk/8 (3.125 MHz at 25 MHz); slower is fine.
4. After the final SCLK falling edge, wait at least four system clocks. Pulse
   latch high for at least four system clocks and then low for four clocks.
   FTW changes only on the synchronized rising latch edge. The shift register
   is not cleared by latch; after extra bits, only the last 24 bits are used.
   Do not assert SCLK and latch together: latch copies the pre-shift value.
5. Set ui_in[4:3] to select a waveform; allow four system clocks to settle.

SCLK, MOSI, latch and waveform controls have two-stage input synchronization.
This is a timing-constrained sampled serial protocol, not a conventional SPI
slave supporting arbitrary SCLK speed or data timing. Independent synchronizers
do not make a multi-bit asynchronous bus atomic; obey the stability windows.
Keep wave selection stable while collecting measurements.

Local verification:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r test/requirements.txt
make lint
make test
make synth
```

`make test` checks the public pins against a cycle-accurate mathematical model,
including concurrent popcount transactions, all four modes, extreme FTWs, partial/no-latch updates, disabled
strobes, reset, exact DC density and reconstructed PDM spectrum. It produces
`test/output/metrics.json` and `test/tb.fst`. The tests also support the official
GF180 gate-level flow (`make -C test GATES=yes` with PDK_ROOT and netlist).

The coherent sine test uses FTW 4096 and 65536 system-clock samples, averages
blocks of 128 PDM bits, then performs an FFT. THD reports harmonics 2 through 5;
SINAD includes all other non-DC bins after that averaging/decimation. These
figures depend on this filter, tone, and sample window, and do not specify
analog performance or the intrinsic SNR of the physical chip.

# External hardware

For a first bench demonstration, connect uo_out[0] through a 1 kohm resistor
to the analog observation node, with 10 nF from that node to ground. This
single-pole filter has approximately 15.9 kHz cutoff. Its attenuation of PDM
noise is limited; use a stronger external filter for clean audio measurements.
The output is unipolar and has a DC offset. Use a high-impedance oscilloscope
input and the actual board IO supply when predicting voltage levels.
