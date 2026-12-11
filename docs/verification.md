# Verification

Target: `gf180mcuD`, `gf180mcu_fd_sc_mcu7t5v0`, 1×1 tile, 25 MHz clock (40 ns).

## Physical measurements

Measured on hardware revision `7981817`:
[reference CI reports](https://github.com/vivekadi/tt_gf_24dds_sigma_delta/actions/runs/48852857551).
The RTL and numerical physical configuration are unchanged by the documentation
and sponsorship revision.

| Metric | Result |
| --- | --- |
| Tile dimensions | 346.64 × 160.72 µm |
| Standard-cell utilization | 52.0297% |
| Worst setup slack | +10.2514 ns |
| Worst hold slack | +0.3679 ns |
| Setup / hold violations | 0 / 0 |
| Slew / capacitance / fanout violations | 0 / 0 / 0 |
| Routed / Magic DRC errors | 0 / 0 |
| LVS errors | 0 |
| Antenna violations | 0 |

Timing and electrical checks cover all nine combinations of nominal/minimum/
maximum interconnect and TT 25 °C 3.30 V, SS 125 °C 3.00 V, and FF −40 °C 3.60 V.
The limits remain 3 ns transition, 0.2 pF capacitance, and fanout ten. The
physical metric checker requires all corner counts, nonnegative setup/hold
slack, zero electrical/physical violations, and the fixed 1×1 die area.

Routed electrical repair uses a 40% slew margin and 20% capacitance margin.
CTS buffer spacing is 60 µm, with characterization targets of 0.15 pF and 2 ns.
These optimization targets are below the electrical limits.

## Functional coverage

Four public-pin tests pass on RTL, the generic synthesized netlist and the
GF180 cell netlist:

- DDS serial loading, FTW extremes, four waveform modes, reset and enable.
- Exact PDM density, coherent sine frequency and reconstructed spectrum.
- Synchronous output blanking between clock edges.
- Independent popcount operation during DDS programming: zero/full counts,
  first/last single bits, alternating and 75-bit patterns, 26 seeded random
  words, pause/resume, held START, restart and reset in both phases.

Verilator reports no lint warnings. Yosys reports no structural errors.

## Digital spectral measurements

| Parameter | Result |
| --- | --- |
| Clock | 25 MHz |
| FTW | 4096 |
| Record length | 65536 clocks |
| Reconstructed peak frequency | 6103.515625 Hz |
| THD, harmonics 2–5 | −55.486 dB |
| SINAD after averaging/decimation | 39.482 dB |

Reconstruction averages non-overlapping blocks of 128 PDM bits before the FFT.
SINAD includes the remaining non-DC spectral bins. Twelve DC checks confirm
exact PDM density across all four modes. These are digital simulation results;
analog performance depends on the external reconstruction filter and load.

The technical checks and measurements are available in the
[CI reports](https://github.com/vivekadi/tt_gf_24dds_sigma_delta/actions).
