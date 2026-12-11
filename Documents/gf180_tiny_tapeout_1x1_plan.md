# Digital architecture

Sponsored by Vensa.

Two independent synchronous cores share `clk`, `rst_n`, and `ena` in one GF180
1×1 tile. The clock target is 25 MHz. Reset is synchronous and active low.

| Core | Inputs | Outputs |
| --- | --- | --- |
| DDS and PDM DAC | `ui_in[4:0]` | `uo_out[7:0]` |
| Serial popcount | `uio[0]` data, `uio[1]` START | `uio[2]` VALID, `uio[3]` BUSY, `uio[4]` DONE, `uio[5]` data |

## DDS datapath

The serial receiver shifts a 24-bit frequency word MSB first. A separate latch
strobe copies the shift register into the active FTW. Two-stage synchronizers
and rising-edge detection sample the serial controls in the system clock domain.
The phase accumulator advances by FTW on each enabled clock.

`f_out = FTW × f_clk / 2^24`

At 25 MHz the frequency step is 1.490116119 Hz. Reset FTW 671 produces
999.867916 Hz. FTW changes preserve phase continuity.

The sine uses sixteen nine-bit quarter-wave magnitudes, mirrored over 64 phase
bins to form ten-bit unsigned samples. Triangle, sawtooth and square modes
use the phase accumulator directly. The DAC adds each sample to its ten-bit
residue and emits the carry as a one-bit PDM stream. Its average is sample/1024.
The seven-bit debug bus presents sample bits [9:3].

## Popcount datapath

START clears the count and begins a new transaction. The eight-bit accumulator
adds one for each high input bit over 128 enabled clocks. The final count is
shifted out over eight clocks, LSB first. VALID qualifies every output bit;
DONE coincides with the last valid bit and BUSY deassertion. START has priority
and restarts either phase. No DDS signal feeds the popcount core.

The transaction takes 137 enabled edges including START, or 5.48 µs at 25 MHz.
Both cores pause while ena is low. Output blanking is sampled on the clock.
`uio_oe` is fixed at 0x3c; unused output bits are zero.

See [pinout and timing protocols](../docs/info.md) and
[measured verification results](../docs/verification.md).
