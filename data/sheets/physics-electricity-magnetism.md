# Electricity & Magnetism — Mastery Notes
*Ohm, circuits, resistivity, capacitance, Faraday. The formulas JAMB assumes you know cold.*

## A. Current electricity fundamentals
- **Ohm's law:** V = IR (at constant temperature).
- **Resistivity:** R = {{ρL}/{A}} → **ρ = {{RA}/{L}}**. Resistance of a wire: doubles with length, halves with doubled area.
- **Conductivity** σ = {{1}/{ρ}}. **Conductance** G = {{1}/{R}} (siemens).
- **Series:** R_{total} = R₁ + R₂ + ... (current same, voltage splits).
- **Parallel:** {{1}/{R}} = {{1}/{R₁}} + {{1}/{R₂}} (voltage same, current splits). Two equal resistors R in parallel = {{R}/{2}}.
- **Worked:** 6Ω and 3Ω in parallel → {{1}/{R}} = {{1}/{6}} + {{1}/{3}} = {{1}/{2}} → R = 2Ω. Add 4Ω in series → total 6Ω.

## B. Energy & power
- W = VIt = I²Rt = {{V²t}/{R}}. Power P = VI = I²R = {{V²}/{R}}. Energy unit: joule (J); **1 kWh = 3.6 × 10⁶ J**.
- **Worked:** 2 kW heater on 250 V for 3 hours: I = {{P}/{V}} = {{2000}/{250}} = 8 A. Energy = 2 kW × 3 h = 6 kWh = **2.16 × 10⁷ J**.

## C. Cells: internal resistance & maximum power
- **V = E − Ir** (terminal voltage = EMF − internal drop). Short circuit current I = E/r.
- **Worked:** E = 12 V, r = 0.5Ω, external R = 2.5Ω → I = {{12}/{3}} = 4 A → V = 12 − 2 = **10 V**.
- Maximum power transferred when **R = r**: P_{max} = {{E²}/{(4r)}}.

## D. Capacitance
- C = {{Q}/{V}} (farad). **Parallel:** C = C₁ + C₂. **Series:** {{1}/{C}} = {{1}/{C₁}} + {{1}/{C₂}}.
- Energy stored: W = ½CV² = ½QV = {{Q²}/{2C}}.
- A parallel-plate capacitor C = εA/d: C ∝ area, ∝ permittivity, **inversely ∝ separation** (moving plates closer INCREASES capacitance).
- Dielectric inserted → capacitance increases (K×).

## E. Electrolysis (Faraday's laws)
- **m = ZIt = ({{M}/{F}})Q** where Z = electrochemical equivalent, F = **96,500 C/mol** (Faraday constant), Q = It.
- 1st law: mass deposited ∝ charge passed. 2nd law: masses ∝ chemical equivalents.
- **Worked:** deposit silver (M = 108 g/mol, 1 electron) from Ag⁺ with 0.5 A for 10 min: Q = 300 C → m = ({{108}/{96500)(300}}) = **0.336 g**. Cu²⁺ (2 electrons) from CuSO₄: m = ({{M}/{(2F)}})Q.
- Brine electrolysis (chlor-alkali): products NaOH, Cl₂ (anode), H₂ (cathode).

## F. Magnetism
- Force on moving charge: **F = qvB sinθ**. Force on current-carrying wire: **F = BIL sinθ** (θ between wire and field).
- Direction rules: **Fleming's LEFT hand** = motor (Force, Field, Current); **RIGHT hand** = generator (induced current).
- **Electromagnetic induction:** Faraday's law ε = −N dΦ/dt (EMF ∝ rate of change of flux); **Lenz's law** — induced current opposes the change that caused it.
- **Transformer:** {{Vp}/{Vs}} = {{Np}/{Ns}} = Is/Ip (ideal: power in = power out). Step-up: more secondary turns.
- Eddy currents, hysteresis → energy losses (thin laminated cores reduce eddy losses).

## G. The traps JAMB sets
- "kWh" is ENERGY, not power.
- Internal resistance: the terminal voltage is LESS than the EMF when current flows; equals EMF only at zero current.
- In parallel branches, voltage is the SAME — don't add voltages.
- Resistivity is a property of the MATERIAL (constant for the wire), resistance depends on dimensions.
- Capacitors in SERIES give LESS total capacitance (like parallel resistors!); parallel capacitors ADD (like series resistors). The inverse pattern traps everyone.
- Faraday's constant usage: monovalent (Ag⁺, H⁺) n = 1; divalent (Cu²⁺, Zn²⁺) n = 2 — m = ({{M}/{nF}})Q.
- Transformer works on AC only (needs changing flux).

## Self-test (answers at the bottom)
1. 4Ω and 12Ω in parallel: (a) 16 (b) 8 (c) 3 (d) 1.33)
2. E = 9 V, r = 1Ω, R = 2Ω: current = (a) 9 A (b) 4.5 A (c) 3 A (d) 1.5 A)
3. 1 kWh = (a) 1000 J (b) 3600 J (c) 3.6 × 10⁶ J (d) 60 J)
4. Capacitors 2μF and 2μF in series: total = (a) 4 μF (b) 1 μF (c) 2 μF (d) 0.5 μF)
5. A wire's resistance doubles when: (a) length doubles (b) area doubles (c) material changes (d) current rises)
6. Maximum power from a cell occurs when: (a) R = 0 (b) R = r (c) R = 2r (d) R → ∞)
7. Force on a 2 C charge moving at 3 m/s ⊥ to a 4 T field: (a) 6 N (b) 12 N (c) 24 N (d) 0.5 N)
8. Transformer with Np = 100, Ns = 400, Vp = 60 V: Vs = (a) 15 V (b) 240 V (c) 120 V (d) 60 V)

**Answers:** 1 c ({{48}/{16}}) · 2 c ({{9}/{3}}) · 3 c · 4 b ({{1}/{C}} = {{1}/{2+1}}/2 → 1μF) · 5 a · 6 b · 7 c (qvB = 2×3×4) · 8 b (×4)
