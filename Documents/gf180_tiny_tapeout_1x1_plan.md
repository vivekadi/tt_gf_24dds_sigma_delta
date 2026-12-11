# One-Day GF180MCU Tiny Tapeout (1x1 Tile) — Pure RTL-to-GDS Implementation Plan

## 1. Executive Summary & Design Constraints
* **Target Process:** GlobalFoundries 180nm MCU (`gf180mcu_fd_sc_mcu7t5v0` — 7-track, 5V standard cell library)
* **Tile Footprint:** `1x1` Tiny Tapeout tile (~500–800 standard cells maximum before routing congestion risks DRC failures)
* **Flow Methodology:** 100% Pure RTL-to-GDS (hands-off OpenLane / LibreLane synthesis, placement, and routing; zero manual cell placement, custom routing, or `dont_touch` delay-chain workarounds)
* **Target Clock Frequency:** 25 MHz (`CLOCK_PERIOD = 40` ns) to minimize buffer tree insertion and avoid hold/setup congestion
* **Recommended Architecture:** **24-Bit Direct Digital Synthesis (DDS) + 1st-Order 10-Bit Sigma-Delta ($\Delta\Sigma$) DAC**

---

## 2. System Architecture: Purely Digital 24-Bit DDS + $\Delta\Sigma$ DAC

This design is 100% synchronous digital RTL. Analog reconstruction happens entirely off-chip using a passive RC low-pass filter on `uo_out[0]`.

### Block Diagram
```text
             +-----------------------+
ui_in[0] --->| 24-Bit Serial Shift   |
ui_in[1] --->| Register (FTW Loader) |
ui_in[2] --->|                       |
             +-----------+-----------+
                         | ftw[23:0]
                         v
             +-----------------------+
             | 24-Bit Phase          |
             | Accumulator           |
             | phase <= phase + ftw  |
             +-----------+-----------+
                         | phase[23:18] (Top 6 bits: 2 quadrant + 4 addr)
                         v
             +-----------------------+
             | Quarter-Wave Sine LUT |
             | (Combinational Logic) |
             +-----------+-----------+
                         | wave_out[9:0]
                         +------------------------> uo_out[7:1] (7-bit Debug Bus)
                         v
             +-----------------------+
             | 10-Bit 1st-Order      |
             | Sigma-Delta Modulator |
             +-----------+-----------+
                         | sigma_acc[10] (1-bit PDM stream)
                         v
                     uo_out[0] ---> [External 1kΩ + 10nF RC Filter] ---> Analog Sine Wave
```

### Resource & Area Budget (`gf180mcu_fd_sc_mcu7t5v0`)
| Sub-Block | Sequential Elements (DFFs) | Combinational Logic | Est. Cell Count |
| :--- | :--- | :--- | :--- |
| **Serial FTW Shift Register** | 24 DFFs (shift) + 24 DFFs (shadow latch) | Edge detector & latch enable | ~95 cells |
| **24-Bit Phase Accumulator** | 24 DFFs | 24-bit ripple-carry adder | ~110 cells |
| **Quarter-Wave Sine LUT** | 0 DFFs (pure combinational) | 16-entry ROM + quadrant mirror/invert | ~100 cells |
| **1st-Order $\Delta\Sigma$ Modulator** | 11 DFFs (`sigma_acc[10:0]`) | 10-bit unsigned adder | ~55 cells |
| **Control & Pin Muxing** | ~5 DFFs | Waveform select (Sine / Triangle / Saw) | ~40 cells |
| **Total Estimated Footprint** | **~88 DFFs** | **Pure standard logic** | **~400–450 cells (~50–55% util)** |

---

## 3. Pinout Specification (`tt_um_dds_sigmadelta`)

| Tiny Tapeout Pin | Signal Name | Direction | Description |
| :--- | :--- | :--- | :--- |
| `clk` | `clk` | Input | System clock (target 25 MHz / 40 ns period) |
| `rst_n` | `rst_n` | Input | Synchronous active-low reset |
| `ena` | `ena` | Input | Tile enable signal |
| `ui_in[0]` | `spi_sclk` | Input | Serial shift clock for loading 24-bit `FTW` |
| `ui_in[1]` | `spi_mosi` | Input | Serial data input (`FTW` MSB first) |
| `ui_in[2]` | `spi_latch` | Input | Active-high strobe to update active `FTW` register |
| `ui_in[4:3]` | `wave_sel[1:0]` | Input | `00`: Sine, `01`: Triangle, `10`: Sawtooth, `11`: Square |
| `ui_in[7:5]` | `reserved` | Input | Unused (tie low in testbench) |
| `uo_out[0]` | `pdm_out` | Output | 1-bit high-speed Pulse-Density Modulated ($\Delta\Sigma$) output |
| `uo_out[7:1]` | `dac_debug[6:0]` | Output | Top 7 bits of `wave_out[9:3]` for logic analyzer / R-2R debugging |
| `uio_in[7:0]` | `unused` | Input | Unused bidirectional inputs |
| `uio_out[7:0]` | `0x00` | Output | Driven low (`8'b0`) |
| `uio_oe[7:0]` | `0x00` | Output | Configured as inputs (`8'b0`) |

---

## 4. Key RTL Implementation Details

### 4.1 1st-Order Sigma-Delta Modulator Core
```verilog
reg [10:0] sigma_acc;

always @(posedge clk) begin
    if (!rst_n)
        sigma_acc <= 11'd0;
    else
        sigma_acc <= {1'b0, sigma_acc[9:0]} + {1'b0, wave_out};
end

assign uo_out[0] = sigma_acc[10];
```

### 4.2 Frequency Tuning Equation
For a system clock $f_{	ext{clk}}$ and 24-bit phase accumulator:
$$f_{	ext{out}} = rac{	ext{FTW} 	imes f_{	ext{clk}}}{2^{24}}$$
* At $f_{	ext{clk}} = 25	ext{ MHz}$, frequency resolution is $\Delta f = rac{25,000,000}{16,777,216} pprox 1.49	ext{ Hz}$.
* For a $1	ext{ kHz}$ test tone: $	ext{FTW} = 	ext{round}\left(rac{1000 	imes 2^{24}}{25 	imes 10^6}ight) = 671$ (`24'h00029F`).

### 4.3 GF180 1x1 Guardrails
1. **Keep DFF Count Under ~220 Flip-Flops:** DFFs (`dffrnq_1`) are ~4× larger than basic logic gates in `gf180mcu_fd_sc_mcu7t5v0`. Keeping state under ~100 DFFs guarantees low routing congestion.
2. **Serial Configuration Interface:** Using a 3-pin serial loader (`sclk`, `mosi`, `latch`) instead of parallel `ui_in` multiplexing eliminates large input mux trees.
3. **Single Clock Domain:** Synchronize `spi_sclk` and `spi_latch` into `clk` using 2-FF synchronizers + rising-edge detection so OpenLane analyzes only a single clock tree (`clk`).

---

## 5. One-Day Execution Schedule

* **Hours 1–2: RTL Implementation**
  * Fork the Tiny Tapeout GF180 template repository.
  * Implement `tt_um_dds_sigmadelta.v` (2-FF input synchronizers, 24-bit shift/shadow register, 24-bit phase accumulator, quarter-wave sine LUT, waveform mux, and 10-bit $\Delta\Sigma$ modulator).
  * Configure `info.yaml` (`tiles: "1x1"`, pin descriptions, module name).
* **Hours 3–4: Verification (`cocotb`)**
  * Write `test.py` in `cocotb` to shift in multiple `FTW` values across all 4 waveform modes.
  * Apply a Python SciPy/NumPy low-pass filter (or moving average) to `uo_out[0]` in the testbench and verify FFT peak frequency and THD/SNR.
* **Hours 5–6: Hardening & Gate-Level Simulation (GDS)**
  * Push to GitHub to trigger the automated OpenLane / LibreLane GDS build.
  * Inspect the summary metrics: confirm `0` DRC/LVS violations, positive setup/hold slack at `40 ns`, and cell utilization around `50–60%`.
  * Run the automated Gate-Level Simulation (`GLS`) workflow to verify post-synthesis timing behavior.

---

## 6. Off-Chip Bring-Up & Hardware Validation
* **Audio / Low-Frequency Reconstruction:** Connect a **$1	ext{ k}\Omega$ series resistor** to `uo_out[0]` and a **$10	ext{ nF}$ capacitor** to GND ($f_c pprox 15.9	ext{ kHz}$). Probe across the capacitor with an oscilloscope to observe the clean analog waveform.
* **Digital Verification:** Connect a logic analyzer to `uo_out[7:1]` to verify the raw 7-bit digital samples directly without filtering.
