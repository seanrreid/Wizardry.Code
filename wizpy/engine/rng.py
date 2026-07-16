"""Faithful port of RANDOM.TEXT (Wiz1D) — the 6502 random number generator.

Source: Wiz1D.DSK/RANDOM.TEXT.txt (WC053 version by Qkumba).

The original keeps 4 bytes of state ($BFF0-$BFF3, here b[0]..b[3]) and on
each call shifts the 32-bit register left 7 times.  After each shift the
low bit of b[0] is set when bit 7 of the shifted b[3] differs from bit 7
of the shifted b[0] (a Fibonacci-style LFSR feedback).  The return value
is ((b[0] >> 1) << 8) | b[2], i.e. 0..32767.

The original seeds the state from keyboard-timing noise (MVCURSOR(80,..)
spins the register while waiting for a key).  We reproduce that with
`churn()`, called by the input layer while idle, and seed from os.urandom.
"""

from __future__ import annotations

import os


class WizRandom:
    def __init__(self, seed: bytes | None = None) -> None:
        if seed is None:
            seed = os.urandom(4)
        self.b = [seed[0], seed[1], seed[2], seed[3]]
        if self.b == [0, 0, 0, 0]:  # all-zero state is a fixed point
            self.b = [0x5A, 0xA5, 0x3C, 0xC3]

    def _shift(self) -> None:
        b = self.b
        carry = (b[0] >> 7) & 1          # ASL $BFF0
        b[0] = (b[0] << 1) & 0xFF
        for i in (1, 2, 3):              # ROL $BFF1..$BFF3
            new_carry = (b[i] >> 7) & 1
            b[i] = ((b[i] << 1) | carry) & 0xFF
            carry = new_carry
        # INC $BFF0 iff bit7(b[3]) XOR bit7(b[0]) after the shift
        if ((b[3] >> 7) ^ (b[0] >> 7)) & 1:
            b[0] = (b[0] + 1) & 0xFF

    def random(self) -> int:
        """RANDOM — return 0..32767, exactly as the 6502 routine."""
        for _ in range(7):
            self._shift()
        return ((self.b[0] >> 1) << 8) | self.b[2]

    def churn(self) -> None:
        """Emulates MVCURSOR(80, x): stir the state while waiting for input."""
        self._shift()


# Module-level instance, matching the single global RNG of the original.
_rng = WizRandom()


def random() -> int:
    """FUNCTION RANDOM : INTEGER — 0..32767."""
    return _rng.random()


def churn() -> None:
    _rng.churn()


def reseed(seed: bytes | None = None) -> None:
    global _rng
    _rng = WizRandom(seed)
