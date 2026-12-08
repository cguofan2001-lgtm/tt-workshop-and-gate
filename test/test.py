"""Public-pin tests shared between RTL and post-layout netlist simulation."""
import random
import cocotb
from cocotb.triggers import Timer


class Host:
    def __init__(self, d):
        self.d = d
        self.addr = 0
        self.wr = 0

    def bus(self, addr=None, data=None, wr=None):
        if addr is not None:
            self.addr = addr
        if wr is not None:
            self.wr = wr
        self.d.uio_in.value = self.addr | (self.wr << 4)
        if data is not None:
            self.d.ui_in.value = data

    async def step(self, n=1):
        for _ in range(n):
            self.d.clk.value = 0
            await Timer(500, unit="ns")
            self.d.clk.value = 1
            await Timer(500, unit="ns")

    async def reset(self):
        self.d.clk.value = 0
        self.d.ena.value = 1
        self.d.rst_n.value = 0
        self.bus(0, 0, 0)
        await self.step(5)
        self.d.rst_n.value = 1
        await self.step(5)

    async def write(self, addr, data):
        self.bus(addr, data, 0)
        await self.step(4)
        self.bus(wr=1)
        await self.step(5)
        self.bus(wr=0)
        await self.step(5)

    async def read(self, addr):
        self.bus(addr=addr)
        await self.step(4)
        return int(self.d.uo_out.value)

    def pins(self):
        return int(self.d.uio_out.value)

    async def configure(self, top, duty, div=0):
        await self.write(0, 0)
        for a, v in [(1, div), (2, top & 255), (3, top >> 8),
                     (4, duty & 255), (5, duty >> 8)]:
            await self.write(a, v)
        await self.write(6, 1)


@cocotb.test()
async def reset_and_registers(d):
    h = Host(d)
    await h.reset()
    assert int(d.uio_oe.value) == 0xE0
    assert h.pins() == 0
    for addr, expected in [(0, 0), (1, 0), (2, 255), (3, 0),
                            (4, 128), (5, 0), (7, 0), (8, 0),
                            (9, 0), (10, 0), (11, 0), (15, 0x10)]:
        assert await h.read(addr) == expected
    await h.write(1, 7)
    await h.write(2, 0x34)
    await h.write(3, 0x12)
    assert await h.read(12) == 0
    assert await h.read(13) == 255
    await h.write(6, 1)
    assert await h.read(12) == 7
    assert await h.read(13) == 0x34
    assert await h.read(14) == 0x12
    assert await h.read(10) == 0


@cocotb.test()
async def counter_pause_snapshot_and_enable(d):
    h = Host(d)
    await h.reset()
    await h.configure(500, 250)
    await h.write(0, 1)
    h.bus(addr=10)
    await h.step(4)
    previous = int(d.uo_out.value)
    for _ in range(30):
        await h.step()
        now = int(d.uo_out.value)
        assert now == (previous + 1) % 256
        previous = now
    await h.write(0, 0)
    paused = await h.read(10)
    await h.step(40)
    assert int(d.uo_out.value) == paused
    await h.write(6, 4)
    assert await h.read(8) == paused
    await h.write(0, 1)
    await h.step(40)
    assert await h.read(8) == paused
    d.ena.value = 0
    h.bus(addr=10)
    await h.step(4)
    frozen = int(d.uo_out.value)
    await h.step(20)
    assert int(d.uo_out.value) == frozen
    assert h.pins() == 0
    d.ena.value = 1
    await h.step()
    assert int(d.uo_out.value) == (frozen + 1) % 256
    await h.write(0, 0)
    await h.write(6, 2)
    assert await h.read(10) == 0
    assert await h.read(11) == 0


@cocotb.test()
async def pwm_prescaler_and_random_parameters(d):
    h = Host(d)
    await h.reset()
    rng = random.Random(7621)
    cases = [(7, 3, 0), (9, 0, 2), (9, 10, 1), (0, 1, 0),
             (0, 0, 3), (1, 1, 255)]
    cases += [(rng.randrange(2, 40), rng.randrange(0, 42), rng.randrange(0, 5))
              for _ in range(16)]
    for top, duty, div in cases:
        await h.configure(top, duty, div)
        await h.write(0, 3)
        period = (top + 1) * (div + 1)
        expected_high = min(duty, top + 1) * (div + 1)
        values = []
        for _ in range(2 * period):
            await h.step()
            assert h.pins() & 128
            values.append(bool(h.pins() & 32))
        assert sum(values[:period]) == expected_high, (top, duty, div)
        assert values[:period] == values[period:], (top, duty, div)
    # Explicit full-duty mode supports 100% even at TOP=65535.
    await h.configure(65535, 0)
    await h.write(0, 11)
    for _ in range(30):
        await h.step()
        assert h.pins() & 32


@cocotb.test()
async def shadow_atomic_update_and_write_edge(d):
    h = Host(d)
    await h.reset()
    await h.configure(31, 16)
    await h.write(0, 3)
    # Stage a different period while running; the old period must remain.
    await h.write(2, 7)
    assert await h.read(13) == 31
    vals = []
    for _ in range(64):
        await h.step()
        vals.append(bool(h.pins() & 32))
    assert vals[:32] == vals[32:]
    assert sum(vals[:32]) == 16
    await h.write(6, 1)
    assert await h.read(13) == 7
    # Hold WR high while changing data: only its rising edge may write.
    await h.write(0, 0)
    h.bus(1, 0x55, 0)
    await h.step(4)
    h.bus(wr=1)
    await h.step(6)
    h.bus(data=0xAA)
    await h.step(10)
    h.bus(wr=0)
    await h.step(5)
    assert await h.read(1) == 0x55


@cocotb.test()
async def irq_mask_clear_and_reset_running(d):
    h = Host(d)
    await h.reset()
    await h.configure(3, 2)
    await h.write(0, 3)
    await h.step(10)
    assert await h.read(7) == 3
    assert not h.pins() & 64
    await h.write(0, 7)
    assert h.pins() & 64
    # Stop, then acknowledge so another event cannot race the clear.
    await h.write(0, 6)
    assert h.pins() & 64
    await h.write(6, 8)
    assert not h.pins() & 64
    assert await h.read(7) == 0
    await h.write(0, 7)
    await h.step(10)
    assert h.pins() & 64
    await h.reset()
    assert h.pins() == 0
    assert await h.read(0) == 0
    assert await h.read(10) == 0


@cocotb.test()
async def full_16bit_wrap(d):
    h = Host(d)
    await h.reset()
    await h.configure(65535, 32768)
    await h.write(0, 1)
    # Read live low byte to align on a rollover; verify the high byte
    # crosses 0xFF and wraps, using only external readback pins.
    h.bus(addr=11)
    await h.step(4)
    highs = []
    for _ in range(65536):
        await h.step()
        highs.append(int(d.uo_out.value))
    assert set(highs) == set(range(256))
    transitions = [(a, b) for a, b in zip(highs, highs[1:]) if a != b]
    assert any(a == 255 and b == 0 for a, b in transitions)
    assert all(b == (a + 1) % 256 for a, b in transitions)
