# Verification and submission status

Local checks performed 2026-12-11, targeting a 25 MHz clock (40 ns):

| Check | Result |
| --- | --- |
| Verilator `--lint-only --Wall` | Pass, no warnings |
| Icarus + cocotb RTL | 2 tests pass, 143969 system-clock cycles |
| Yosys generic synthesis and `check -assert` | Pass, zero structural problems |
| Generic netlist simulation | Pass, both public-pin tests (143969 clocks) |
| info.yaml local consistency | 24 pin entries, source list, module, clock and schema version checked |
| GF180 mapped timing / area | Pending hosted GDS build |
| 1x1 tile routing fit | Pending hosted GDS build |
| DRC, LVS and Tiny Tapeout precheck | Pending hosted build and precheck |
| GF180 standard-cell gate-level tests | Pending hosted gl_test job |
| GitHub publication | Initial commit 9ac5a75 pushed; subsequent timing fix under validation |
| Shuttle registration/order/submission | Not performed by repository upload |

Generic synthesis produces 448 primitive cells including 95 flip-flops:
76 reset-to-zero enabled, 7 reset-to-one enabled, and 12 reset-to-zero ordinary
flip-flops. Generic primitives are not GF180 library cells: enables and
synchronous reset may add muxes during mapping. This count is not a physical
area estimate or a guarantee of one-tile fit. The original plan's 500–800-cell
budget and congestion estimates must be confirmed with actual hardening.

The sine test uses FTW 4096 and a coherent 65536-clock record. After averaging
and decimating by 128, the measured peak is 6103.515625 Hz, THD (harmonics 2–5)
is -55.486 dB and SINAD is 39.482 dB. Twelve DC tests confirm exact PDM density
for fixed samples across all modes, including zero and full-scale square.
These metrics describe simulated digital reconstruction, not an analog RC
filter measurement. The 64-phase-bin sine LUT limits spectral performance.

## Reproduce

Run `make check` after installing `test/requirements.txt` in a virtual
environment and installing Make, Icarus, Verilator and Yosys. Individual
commands are `make lint`, `make test`, `make synth`, and `make synth-test`.
The last command reruns both tests on Yosys's generic netlist, without a PDK.
GF180 gate-level simulation is a separate hosted job with actual cell models.

The existing workstation provides Nix-linked EDA binaries but lacks Make
on PATH and a standard Python pip/venv setup. Local verification used a
throwaway `/tmp/tt-dds-venv` and the existing Nix Make binary. The Nix Icarus
process also needed host libexpat and Nix libffi on its library path to load
system Python 3.12. These host-specific paths are not required by the Ubuntu
GitHub runner and are deliberately not embedded in the project build files.

## Remaining work within the 12-hour window

1. Authenticate GitHub, push the reviewed commit, and confirm Actions start.
2. Inspect the first GDS build early. If 1x1 is congested or timing fails,
   optimize the RTL using the actual area and critical-path reports.
3. Require passing GDS, precheck, and GF180 gate-level jobs; inspect setup and
   hold slack at 40 ns and the flow's DRC/LVS results. Resolve every failure.
4. Confirm the actual shuttle/flow version and author/contact details, enable
   GitHub Pages for the viewer, and use the repository in the submission portal.
5. Retain time for one hardening iteration and pinout/bring-up review before
   the user's deadline. No physical-readiness claim is made until those jobs pass.

## First hosted hardening run

Commit `9ac5a75` passed docs, RTL/generic-netlist tests, GDS generation, and
GF180 gate-level tests. The physical reports show zero routed and Magic DRC
errors, zero LVS differences, and 41.2495% standard-cell utilization. However,
the worst setup slack is -1.4914 ns on a reset-input-to-output combinational
path, despite +7.9194 ns register-to-register setup slack and +0.3844 ns hold
slack. A green GDS job alone does not establish timing closure.

Output blanking has been changed to sample reset/enable on the system clock,
removing that combinational input-to-output path. All headline local counts
above describe the initial implementation; the revised physical results must
be checked on the next hosted run. GitHub Pages publication is a separate
repository setting, and its absence caused the initial viewer job to fail.

## Electrical closure configuration

The 40 ns clock and 1x1 tile are preserved. Post-global-route design repair
and timing repair are enabled so resizing and buffering use routed parasitics.
Electrical repair uses a 30% slew margin and a 20% capacitance margin. CTS uses 60 um buffer
spacing and characterizes to 0.15 pF / 2 ns, below the unchanged 0.2 pF / 3 ns
signoff limits. These are optimization targets, not relaxed timing constraints.

The baseline clock root drove sixteen clkbuf_8 cells; its 0.235 pF load exceeded
0.2 pF and its fanout exceeded ten. Shorter CTS segments are intended to build
additional buffered branches. The prior slow-corner slew violations also
require the routed repair passes rather than relying on placement estimates.

Setup, max-slew and max-capacitance checks now cover all STA corners. The
additional `scripts/check_physical.py` CI gate requires the aggregate and all
nine corner counts for setup, hold, slew, capacitance and fanout to be zero,
plus nonnegative setup/hold slack, zero physical errors and the unchanged 1x1
die area. It rejects missing corner metrics instead of treating them as a pass.
Its regression tests include a failing corner hidden by a clean aggregate.

Inspect the latest [GDS workflow](https://github.com/vivekadi/tt_gf_24dds_sigma_delta/actions/workflows/gds.yaml)
and its GDS_logs artifact for the measured result of each configuration. Viewer
publication depends on the separate GitHub Pages setting and does not establish
physical signoff. A successful build must also pass precheck and gate-level tests.

## Combined DDS and popcount revision

The independent serial popcount core uses the previously unused bidirectional
pins; DDS dedicated inputs/outputs and its programming protocol are unchanged.
The combined target remains one GF180 tile at a 40 ns clock period. The source
and license provenance and complete new pinout are documented in docs/info.md.

The public-pin testbench now checks both blocks on every clock with independent
DDS and transaction-level population-count oracles. It covers 0/128 extremes,
single bits at both ends, alternating and 75-bit patterns, and 26 seeded random
128-bit words. Legal DDS serial programming overlaps popcount input reception.
Further cases pause reception/transmission, hold START high, restart either
phase, and reset either phase while ena is low. The same tests run on RTL,
Yosys's generic netlist, and the hardened GF180 cell netlist. The all-corner
physical signoff gate and the 1x1 footprint check are retained for this revision.
Earlier measured physical results in this file describe the DDS-only baseline;
use the combined revision's CI artifacts to assess its actual area and timing.
