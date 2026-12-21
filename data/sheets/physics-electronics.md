# Electronics — Mastery Notes
*Semiconductors, the P–N junction diode, rectification, logic gates. The 2026 paper asked the diode and the inductor directly.*

## A. Semiconductors
- **Conductors** (metals): many free electrons. **Insulators** (rubber, glass): almost none. **Semiconductors** (Si, Ge): conductivity between — controlled by temperature, light, and impurities.
- **Intrinsic:** pure semiconductor (equal electrons and holes). **Extrinsic:** doped.
- **n-type:** doped with pentavalent impurity (P, As) → extra FREE ELECTRONS (majority carriers = electrons).
- **p-type:** doped with trivalent impurity (B, Ga, In) → extra HOLES (majority carriers = holes).
- Doping INCREASES conductivity enormously.

## B. The P–N junction diode
- Formed by joining p-type and n-type. At the junction: a **depletion layer** (fixed ions, no free carriers) with a barrier potential (~0.7 V for silicon, 0.3 V for germanium).
- **Forward bias:** p-side to positive, n-side to negative → depletion layer narrows → current flows (low resistance).
- **Reverse bias:** opposite connection → depletion layer widens → almost no current (very high resistance). Breakdown at high reverse voltage (Zener region).
- **The diode conducts in ONE direction only** — its symbol is the arrow of current flow.

## C. Rectification (AC → DC)
- **Half-wave:** one diode — passes only half of each AC cycle (bumpy DC).
- **Full-wave:** four diodes (bridge) or two + centre-tap — passes both halves (smoother DC).
- **Smoothing:** a capacitor across the output fills the gaps (reduces ripple). Smoothing capacitor charges at the peaks, discharges through the load.

## D. The transistor (basics)
- Three terminals: emitter, base, collector (NPN or PNP). The base current CONTROLS the larger collector current → amplification/switching.
- Used in amplifiers, switches, logic gates, oscillators.

## E. Logic gates (learn the truth tables)
| Gate | Symbol rule | Output = 1 when... |
|---|---|---|
| AND | A·B | BOTH inputs 1 |
| OR | A+B | at least one input 1 |
| NAND | NOT(AND) | NOT both 1 |
| NOR | NOT(OR) | neither is 1 |
| NOT (inverter) | Ā | input is 0 |
| XOR | A⊕B | inputs DIFFER |
- A = 1, B = 0: AND = 0, OR = 1, NAND = 1, NOR = 0, XOR = 1.

## F. Other components (the definitions)
- **Inductor (coil):** stores energy in a MAGNETIC field (opposes change in current — "choke"). Energy = ½LI².
- **Capacitor:** stores energy in an ELECTRIC field (blocks DC, passes AC in effect; E = ½CV²).
- **Resistor:** limits current (V = IR).
- **Thermistor:** resistance changes with temperature (NTC: resistance FALLS as temperature rises) — temperature sensors.
- **LDR (light-dependent resistor):** resistance FALLS with more light — street lights, alarms.

## G. The traps JAMB sets
- Diode in reverse bias: current ≈ 0 (not "equal and opposite").
- n-type has electrons as MAJORITY carriers — it is still overall neutral (doping adds equal protons).
- The inductor stores energy in a MAGNETIC field; the capacitor in an ELECTRIC field (2026 asked this!).
- Logic gate: NAND = inverted AND — don't confuse with NOR.
- The depletion layer WIDENS in reverse bias (option says "narrower" = trap).
- Rectifier output is DC but PULSATING — smoothing (capacitor) makes it steady.

## Self-test (answers at the bottom)
1. A diode conducts when: (a) forward biased (b) reverse biased (c) unbiased (d) at any bias)
2. n-type semiconductor has majority carriers: (a) holes (b) electrons (c) protons (d) neutrons)
3. The depletion layer in reverse bias: (a) narrows (b) widens (c) vanishes (d) stays fixed)
4. An inductor stores energy in: (a) an electric field (b) a magnetic field (c) heat (d) light)
5. AND gate with inputs 1, 0: output = (a) 0 (b) 1 (c) undefined (d) toggles)
6. Which gate outputs 1 only when inputs differ: (a) AND (b) OR (c) XOR (d) NAND)
7. The component whose resistance falls with light: (a) thermistor (b) LDR (c) resistor (d) diode)
8. Full-wave rectification uses: (a) one diode (b) two or four diodes (c) a transistor (d) an inductor)

**Answers:** 1 a · 2 b · 3 b · 4 b · 5 a · 6 c · 7 b · 8 b
