# DDS, sigma-delta DAC and serial popcount — Tiny Tapeout GF180

Sponsored by Vensa.

Digital-only Verilog for `tt_um_dds_sigmadelta`, occupying one GF180 tile at
25 MHz. A 24-bit DDS produces sine, triangle, sawtooth, or square samples for
a 10-bit first-order sigma-delta DAC. Reset selects an approximately 1 kHz sine.
An independent 128-bit serial population counter runs concurrently on `uio[0:5]`.

| Parameter | Value |
| --- | --- |
| Clock | 25 MHz / 40 ns |
| Tile | 1×1 |
| DDS frequency resolution | 1.490116119 Hz at 25 MHz |
| DDS output | PDM on `uo_out[0]`, sample bits [9:3] on `uo_out[7:1]` |
| Popcount | 128 input bits; eight-bit result, LSB first |
| Popcount latency | 137 enabled clock edges including START |
| Reset | Synchronous, active low |
| Enable | Pauses both cores and synchronously blanks data/status outputs |

[Pinout and protocols](docs/info.md) · [Architecture](Documents/gf180_tiny_tapeout_1x1_plan.md) ·
[Verification results](docs/verification.md) ·
[Chip viewer](https://vivekadi.github.io/tt_gf_24dds_sigma_delta/)

RTL copyright: Vivek Adi; Pramod B N (popcount). [Apache-2.0](LICENSE).
