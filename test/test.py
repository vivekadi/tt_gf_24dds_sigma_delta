"""Black-box tests, also run unchanged against the GF180 gate-level netlist."""
import json
import math
import random
from pathlib import Path

import cocotb
import numpy as np
from cocotb.triggers import Timer

MASK = (1 << 24) - 1


def wave(phase, mode):
    if mode == 0:
        # Independent mathematical definition of midpoint-sampled sine.
        angle = ((phase >> 18) + 0.5) * 2 * math.pi / 64
        return round(511 * math.sin(angle)) + (512 if phase < (1 << 23) else 511)
    if mode == 1:
        ramp = (phase >> 13) & 1023
        return 1023 - ramp if phase & (1 << 23) else ramp
    if mode == 2:
        return phase >> 14
    return 1023 if phase & (1 << 23) else 0


class Bench:
    def __init__(self, dut):
        self.dut = dut
        self.meta = self.sync = self.prev = 0
        self.shift = self.phase = self.sigma = 0
        self.ftw = 671
        self.ui = 0
        self.cycles = 0

    async def tick(self, ui=None, ena=1, reset=False):
        if ui is not None:
            self.ui = ui
        d = self.dut
        d.clk.value = 0
        d.ui_in.value = self.ui
        d.uio_in.value = (self.cycles * 17) & 255  # Must have no effect.
        d.ena.value = ena
        d.rst_n.value = not reset
        sample = wave(self.phase, self.sync >> 3)
        if reset:
            self.meta = self.sync = self.prev = 0
            self.shift = self.phase = self.sigma = 0
            self.ftw = 671
        else:
            if ena:
                old_shift = self.shift
                old_ftw = self.ftw
                if self.sync & 1 and not self.prev & 1:
                    self.shift = ((self.shift << 1) | ((self.sync >> 1) & 1)) & MASK
                if self.sync & 4 and not self.prev & 4:
                    self.ftw = old_shift
                self.phase = (self.phase + old_ftw) & MASK
                self.sigma = (self.sigma & 1023) + sample
            self.prev, self.sync, self.meta = self.sync, self.meta, self.ui & 31
        await Timer(20, unit="ns")
        d.clk.value = 1
        await Timer(20, unit="ns")
        expected = ((wave(self.phase, self.sync >> 3) >> 3) << 1) | (self.sigma >> 10)
        if reset or not ena:
            expected = 0
        actual = int(d.uo_out.value)
        assert actual == expected, f"cycle {self.cycles}: {actual:#x} != {expected:#x}"
        assert int(d.uio_out.value) == 0
        assert int(d.uio_oe.value) == 0
        self.cycles += 1
        return actual & 1, sample

    async def hold(self, ui, clocks=5, **kwargs):
        for _ in range(clocks):
            await self.tick(ui, **kwargs)

    async def load(self, ftw, mode=0, latch=True, clocks=5):
        base = mode << 3
        for bit in range(23, -1, -1):
            pins = base | (((ftw >> bit) & 1) << 1)
            await self.hold(pins, clocks)
            await self.hold(pins | 1, clocks)
        await self.hold(base, clocks)
        if latch:
            await self.hold(base | 4, clocks)
            await self.hold(base, clocks)


@cocotb.test()
async def interface_and_waveforms(dut):
    b = Bench(dut)
    await b.hold(0, reset=True)
    await b.hold(0, 100)
    rng = random.Random(24)
    # Streaming shifts do not alter the active frequency without a latch.
    await b.load(0xABCDEF, latch=False)
    assert b.ftw == 671
    for mode in range(4):
        for ftw in (0, 1, 671, 0x40000, 0x7FFFFF, 0xFFFFFF):
            await b.load(ftw, mode, clocks=rng.choice((4, 5, 7)))
            assert b.ftw == ftw
            await b.hold(mode << 3, 600)
    # Extra bits: last 24 bits win; a sustained latch only commits once.
    await b.load(0x123456)
    await b.load(0xFEDCBA, latch=False)
    await b.hold(4, 30)
    assert b.ftw == 0xFEDCBA
    await b.hold(0, 5)
    # Disabled core freezes. Serial edges during disable must not replay.
    saved = b.phase, b.ftw, b.shift, b.sigma
    for _ in range(100):
        await b.tick(rng.randrange(256), ena=0)
    await b.hold(0, 8, ena=0)
    assert saved == (b.phase, b.ftw, b.shift, b.sigma)
    await b.hold(0, 100)
    # Synchronous reset has priority even when ena=0, and resets partial loads.
    await b.hold(31, 5, reset=True, ena=0)
    await b.hold(0, 5, reset=True)
    await b.hold(0, 100)
    assert b.ftw == 671
    dut._log.info("Verified %d clock cycles against the reference model", b.cycles)


@cocotb.test()
async def pdm_density_and_spectrum(dut):
    b = Bench(dut)
    await b.hold(0, reset=True)
    # Freeze phase with FTW=0 at several values, then check DC density exactly.
    density = []
    for mode in range(4):
        for ftw in (0x10000, 0x654321, 0xE00000):
            await b.load(ftw, mode)
            await b.hold(mode << 3, 53)
            await b.load(0, mode)
            target = wave(b.phase, mode)
            ones = sum([(await b.tick(mode << 3))[0] for _ in range(4096)])
            assert ones == 4 * target, (mode, target, ones)
            density.append({"mode": mode, "sample": target, "ones_in_4096": ones})
    # 16 coherent periods: 25 MHz * 4096 / 2**24 = 6103.515625 Hz.
    await b.load(4096, 0)
    await b.hold(0, 32)
    bits, samples = [], []
    for _ in range(65536):
        bit, sample = await b.tick(0)
        bits.append(bit)
        samples.append(sample)
    # First-order error feedback bounds integrated quantization error by 1 LSB.
    assert abs(sum(bits) * 1024 - sum(samples)) < 1024
    raw = np.asarray(bits, dtype=float)
    # 128-clock moving average then decimate, emulating digital reconstruction.
    filtered = raw.reshape(-1, 128).mean(axis=1)
    spectrum = np.abs(np.fft.rfft(filtered - filtered.mean()))
    peak = int(np.argmax(spectrum[1:]) + 1)
    assert peak == 16, peak
    fundamental = spectrum[16]
    harmonic_power = sum(spectrum[16 * h] ** 2 for h in range(2, 6))
    thd_db = float(10 * np.log10(max(harmonic_power, 1e-30) / fundamental**2))
    residual_power = float(np.sum(spectrum[1:] ** 2) - fundamental**2)
    sinad_db = float(10 * np.log10(fundamental**2 / max(residual_power, 1e-30)))
    assert thd_db < -25, thd_db
    assert sinad_db > 20, sinad_db
    report = {"clock_hz": 25000000, "ftw": 4096, "samples": len(bits),
              "measured_frequency_hz": peak * 25000000 / len(bits),
              "thd_2_to_5_db": thd_db, "sinad_after_boxcar_db": sinad_db,
              "dc_density_checks": density}
    Path("output").mkdir(exist_ok=True)
    Path("output/metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    dut._log.info("PDM reconstruction: %s", report)


@cocotb.test()
async def synchronous_output_blanking(dut):
    b = Bench(dut)
    await b.hold(0, reset=True)
    await b.hold(0, 8)
    held = int(dut.uo_out.value)
    assert held != 0
    dut.ena.value = 0
    await Timer(5, unit="ns")
    assert int(dut.uo_out.value) == held
    await b.tick(ena=0)
    dut.ena.value = 1
    await Timer(5, unit="ns")
    assert int(dut.uo_out.value) == 0
    await b.tick()
    held = int(dut.uo_out.value)
    dut.rst_n.value = 0
    await Timer(5, unit="ns")
    assert int(dut.uo_out.value) == held
    await b.tick(reset=True)
    dut.rst_n.value = 1
    await Timer(5, unit="ns")
    assert int(dut.uo_out.value) == 0
    await b.tick()
