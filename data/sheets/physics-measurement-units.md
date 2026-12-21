# Measurement & Units — Mastery Notes
*JAMB's "definitions & units" block: base units, dimensions, instruments, errors. Free marks if you know the tables.*

## A. SI base units (the seven — memorise)
| Quantity | Unit | Symbol |
|---|---|---|
| Length | metre | m |
| Mass | kilogram | kg |
| Time | second | s |
| Electric current | ampere | A |
| Temperature | kelvin | K |
| Amount of substance | mole | mol |
| Luminous intensity | candela | cd |
**Common derived units:** force = newton (N = kg·m/s²) · energy/work = joule (J = N·m) · power = watt (W = J/s) · pressure = pascal (Pa = N/m²) · frequency = hertz (Hz = s⁻¹) · charge = coulomb (C = A·s) · potential = volt (V = J/C) · resistance = ohm (Ω = V/A) · capacitance = farad (F = C/V) · magnetic flux = weber (Wb) · flux density = tesla (T = Wb/m²) · activity = becquerel (Bq).

## B. Dimensions (the method)
Write each quantity in [M], [L], [T], [A]...
- Velocity = [LT⁻¹] · acceleration = [LT⁻²] · force = [MLT⁻²] · energy = [ML²T⁻²] · pressure = [ML⁻¹T⁻²] · power = [ML²T⁻³] · density = [ML⁻³] · momentum = [MLT⁻¹] · surface tension = [MT⁻²] · viscosity = [ML⁻¹T⁻¹].
- **Dimensionless:** strain, angle (rad), refractive index, relative density, coefficient of friction.
- **Check:** only quantities with the SAME dimensions can be added or equated. "v = u + at": all [LT⁻¹], dimensionally consistent.

## C. Measurement instruments (know the least counts)
| Instrument | Use | Least count / precision |
|---|---|---|
| Metre rule | length (~1 m) | 1 mm (0.1 cm) |
| Vernier calliper | length/diameter | 0.02 mm typical (0.01 cm) |
| Micrometer screw gauge | thickness/diameter | 0.01 mm (0.001 cm) |
| Stopwatch | time | 0.1–0.2 s (reaction error!) |
| Beam balance / weighing scale | mass | 0.01 g typical |
| Thermometer | temperature | 0.5–1 °C |
| Ammeter | current | in series |
| Voltmeter | voltage | in parallel |
**Vernier calliper:** main scale reading + (vernier coincidence × least count). **Micrometer:** sleeve + (thimble × 0.01 mm); check zero error (positive or negative) and ADD/SUBTRACT accordingly.

## D. Errors & uncertainties
- **Systematic error:** consistent bias (zero error, wrong calibration) — shifts ALL readings; fixed by calibration/zero correction.
- **Random error:** unpredictable scatter (reaction time, parallax) — reduced by averaging repeats.
- **Accuracy** = closeness to true value. **Precision** = closeness of repeated readings to each other. (Precise ≠ accurate: a biased micrometer is precise but inaccurate.)
- **Parallax error:** read the scale straight-on (eye directly above).
- **Zero error:** positive zero error → subtract from reading; negative → add.
- **Percentage error** = {{error}/{measured}} × 100. Errors combine: adding quantities → absolute errors add; multiplying → percentage errors add.

## E. Scalars & vectors
- **Scalars:** magnitude only (distance, speed, energy, mass, time, work, power, temperature).
- **Vectors:** magnitude + direction (displacement, velocity, acceleration, force, momentum, weight, field).
- **Resultant:** same direction → add; opposite → subtract; perpendicular → Pythagoras (√(a² + b²)); at angle → resolve into components (x = R cos θ, y = R sin θ) then recombine.
- **Worked:** 3 N and 4 N at right angles → resultant = 5 N, at tan⁻¹({{4}/{3}}) ≈ 53.1° from the 3 N force.

## F. Unit conversions (learn these cold)
- 1 km = 1000 m · 1 cm = 10 mm · 1 inch = 2.54 cm · 1 m = 3.28 ft
- 1 km/h = {{5}/{18}} m/s (so 72 km/h = 20 m/s)
- 1 g/cm³ = 1000 kg/m³ (density of water!)
- 1 bar = 10⁵ Pa · 1 atm = 101,325 Pa ≈ 10⁵ Pa · 1 mmHg ≈ 133.3 Pa
- 1 eV = 1.6 × 10⁻¹⁹ J · 1 year ≈ 3.15 × 10⁷ s

## G. The traps JAMB sets
- "Weight" is a FORCE (N), "mass" is kg. Weight = mg.
- Density of water: 1000 kg/m³ = 1 g/cm³. Mixing units is the #1 calculation killer.
- Least count = value of one main-scale division / number of vernier divisions.
- Dimensional analysis CANNOT find dimensionless constants (the ½ in ½mv²).
- Time intervals vs clock readings; reaction time ~0.2 s — say why repeated timing reduces its effect.
- "Precision of a metre rule" = 1 mm, NOT 1 cm (even if you estimate to 0.5 mm).

## Self-test (answers at the bottom)
1. The SI unit of force is: (a) joule (b) newton (c) watt (d) pascal)
2. Dimensions of momentum: (a) [MLT⁻¹] (b) [ML²T⁻²] (c) [MLT⁻²] (d) [M⁰LT⁻¹])
3. A micrometer reads 2.5 mm sleeve + 12 × 0.01 thimble: reading = (a) 2.512 mm (b) 2.62 mm (c) 3.7 mm (d) 2.12 mm)
4. 90 km/h in m/s = (a) 9 (b) 16.2 (c) 25 (d) 32.4)
5. Which is dimensionless: (a) force (b) strain (c) power (d) velocity)
6. Parallax error is an example of: (a) systematic (b) random (c) zero (d) gross)
7. 3 N and 4 N perpendicular: resultant = (a) 7 N (b) 1 N (c) 5 N (d) 12 N)
8. Density of water in kg/m³: (a) 1 (b) 100 (c) 1000 (d) 1000000)

**Answers:** 1 b · 2 a · 3 a (2.5 + 0.12) · 4 c (90 × {{5}/{18}}) · 5 b · 6 b · 7 c · 8 c
