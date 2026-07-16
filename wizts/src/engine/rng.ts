/**
 * Faithful port of RANDOM.TEXT (Wiz1D) — the 6502 random number generator.
 * Translated from wizpy/engine/rng.py (byte-exact 32-bit LFSR).
 *
 * State: 4 bytes b[0]..b[3] ($BFF0-$BFF3, WC053 locations). Each call
 * shifts the register left 7 times; after each shift the low bit of b[0]
 * is set when bit 7 of b[3] differs from bit 7 of b[0]. Returns
 * ((b[0] >> 1) << 8) | b[2], i.e. 0..32767.
 */

export class WizRandom {
  b: [number, number, number, number];

  constructor(seed?: [number, number, number, number]) {
    if (!seed) {
      seed = [
        Math.floor(Math.random() * 256), Math.floor(Math.random() * 256),
        Math.floor(Math.random() * 256), Math.floor(Math.random() * 256),
      ];
    }
    this.b = [...seed];
    if (this.b.every((v) => v === 0)) {
      this.b = [0x5a, 0xa5, 0x3c, 0xc3]; // all-zero state is a fixed point
    }
  }

  private shift(): void {
    const b = this.b;
    let carry = (b[0] >> 7) & 1; // ASL $BFF0
    b[0] = (b[0] << 1) & 0xff;
    for (const i of [1, 2, 3] as const) {
      const newCarry = (b[i] >> 7) & 1; // ROL $BFF1..$BFF3
      b[i] = ((b[i] << 1) | carry) & 0xff;
      carry = newCarry;
    }
    // INC $BFF0 iff bit7(b[3]) XOR bit7(b[0]) after the shift
    if ((((b[3] >> 7) ^ (b[0] >> 7)) & 1) !== 0) {
      b[0] = (b[0] + 1) & 0xff;
    }
  }

  /** RANDOM — return 0..32767, exactly as the 6502 routine. */
  random(): number {
    for (let i = 0; i < 7; i++) this.shift();
    return ((this.b[0] >> 1) << 8) | this.b[2];
  }

  /** Emulates MVCURSOR(80, x): stir the state while waiting for input. */
  churn(): void {
    this.shift();
  }
}

// Module-level instance, matching the single global RNG of the original.
let rng = new WizRandom();

/** FUNCTION RANDOM : INTEGER — 0..32767. */
export function random(): number {
  return rng.random();
}

export function churn(): void {
  rng.churn();
}

export function reseed(seed?: [number, number, number, number]): void {
  rng = new WizRandom(seed);
}
