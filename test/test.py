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


class PopModel:
    """Transaction-level oracle: collect 128 bits, then emit their Python sum."""
    def __init__(self):
        self.inputs = None
        self.outputs = []
        self.serial = self.valid = self.busy = self.done = 0

    def tick(self, pins, ena, reset):
        if reset:
            self.__init__()
        elif ena:
            self.valid = self.done = 0
            if pins & 2:
                self.inputs = []
                self.outputs = []
                self.serial = 0
                self.busy = 1
            elif self.inputs is not None:
                self.inputs.append(pins & 1)
                if len(self.inputs) == 128:
                    total = sum(self.inputs)
                    self.outputs = [(total >> i) & 1 for i in range(8)]
                    self.inputs = None
            elif self.outputs:
                self.serial = self.outputs.pop(0)
                self.valid = 1
                if not self.outputs:
                    self.busy = 0
                    self.done = 1
        return ((self.serial << 5) | (self.done << 4) |
                (self.busy << 3) | (self.valid << 2)) if ena and not reset else 0


class Bench:
    def __init__(self, dut):
        self.dut = dut
        self.meta = self.sync = self.prev = 0
        self.shift = self.phase = self.sigma = 0
        self.ftw = 671
        self.ui = 0
        self.cycles = 0
        self.pop = PopModel()

    async def tick(self, ui=None, ena=1, reset=False, uio=None):
        if ui is not None:
            self.ui = ui
        d = self.dut
        d.clk.value = 0
        d.ui_in.value = self.ui
        # Background popcount activity must not change DDS behavior.
        pins = (self.cycles * 17) & 255 if uio is None else uio
        d.uio_in.value = pins
        expected_pop = self.pop.tick(pins, ena, reset)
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
        assert int(d.uio_out.value) == expected_pop, (
            f"popcount cycle {self.cycles}: {int(d.uio_out.value):#x} != {expected_pop:#x}")
        assert int(d.uio_oe.value) == 0x3C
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


@cocotb.test()
async def independent_popcount_transactions(dut):
    b = Bench(dut)
    await b.hold(0, reset=True, uio=0)
    rng = random.Random(128)
    patterns = [0, (1 << 128) - 1, 1, 1 << 127,
                int("10" * 64, 2), (1 << 75) - 1]
    patterns += [rng.getrandbits(128) for _ in range(26)]
    for index, pattern in enumerate(patterns):
        mode, ftw = index % 4, rng.randrange(1 << 24)
        # Legal DDS programming overlaps the popcount receive window.
        program = []
        for bit in range(23, -1, -1):
            pins = (mode << 3) | (((ftw >> bit) & 1) << 1)
            program += [pins] * 4 + [pins | 1] * 4
        program += [mode << 3] * 4 + [(mode << 3) | 4] * 4 + [mode << 3] * 4
        for ui in program[:96]:
            await b.tick(ui, uio=0)
        pending = iter(program[96:])

        async def step(pins, **kwargs):
            await b.tick(next(pending, mode << 3), uio=pins, **kwargs)

        await step(2)
        assert int(dut.uio_out.value) == 8  # Busy, no valid output yet.
        for bit in range(128):
            if index == 6 and bit == 53:
                # No bits consumed while disabled; inputs may toggle freely.
                for _ in range(17):
                    await b.tick(mode << 3, uio=rng.randrange(256), ena=0)
            await step((pattern >> bit) & 1)
            assert int(dut.uio_out.value) & 0x1C == 8
        result = 0
        for bit in range(8):
            if index == 7 and bit == 3:
                for _ in range(11):
                    await b.tick(mode << 3, uio=0, ena=0)
            await step(0)
            out = int(dut.uio_out.value)
            assert out & 4
            assert bool(out & 16) == (bit == 7)
            assert bool(out & 8) == (bit != 7)
            result |= ((out >> 5) & 1) << bit
        assert result == pattern.bit_count(), (index, result, pattern.bit_count())
        await step(0)
        assert int(dut.uio_out.value) & 0x1C == 0
        if index != 6:  # Disabling DDS while programming discards serial edges.
            assert b.ftw == ftw

    # START is level-sensitive: held high restarts, rather than consuming data.
    for _ in range(20):
        await b.tick(0, uio=3)
    for _ in range(128):
        await b.tick(0, uio=1)
    result = 0
    for bit in range(8):
        await b.tick(0, uio=0)
        result |= ((int(dut.uio_out.value) >> 5) & 1) << bit
    assert result == 128

    # START aborts both receive and transmit phases; shared reset aborts too.
    for received in (23, 130):
        await b.tick(0, uio=2)
        for _ in range(received):
            await b.tick(0, uio=1)
        await b.tick(0, uio=2)
        for _ in range(128):
            await b.tick(0, uio=0)
        for _ in range(8):
            await b.tick(0, uio=0)
            assert int(dut.uio_out.value) & 32 == 0
    for received in (63, 132):
        await b.tick(0, uio=2)
        for _ in range(received):
            await b.tick(0, uio=1)
        await b.tick(0, uio=0, reset=True, ena=0)
        for _ in range(140):
            await b.tick(0, uio=0)
            assert int(dut.uio_out.value) == 0
