# Statistics — Mastery Notes
*Mean, median, mode, dispersion. The formulas are few — the arithmetic is where marks are lost.*

## A. Central tendency
**Ungrouped data:** Mean x̄ = {{Σx}/{n}}. Median = middle value (order the data first; if n even, average the two middle values). Mode = most frequent.
**Grouped data (frequency table):**
- Mean x̄ = {{Σfx}/{Σf}} (x = class mark/midpoint of each class!)
- Median: the class containing the ({{n}/{2}})th value, then median = L + [({{n}/{2}} − F)/fm] × c
  where L = lower boundary of median class, F = cumulative frequency BEFORE the class, fm = frequency of the class, c = class width.
- Mode: class with the highest frequency (or modal class).

| Class | f | x (mark) | fx | cf |
|---|---|---|---|---|
| 1–3 | 4 | 2 | 8 | 4 |
| 4–6 | 6 | 5 | 30 | 10 |
| 7–9 | 8 | 8 | 64 | 18 |
Mean = {{102}/{18}} ≈ **5.67**. Median class = 9th value → class 4–6... ({{n}/{2}} = 9 → cf reaches 9 inside 4–6? cf = 4 at end of class 1–3, 10 at end of 4–6 → 9th value is in 4–6).

## B. Dispersion
- **Range** = highest − lowest.
- **Variance** σ^{2} = {{Σf(x − x̄)^{2}}/{Σf}} (or Σ(x − x̄)² / n for ungrouped).
- **Standard deviation** σ = √variance. Shortcut: σ = √[{{Σfx^{2}}/{Σf}} − (x̄)^{2}].
- The SD measures spread about the mean: **low SD = consistent** (data clustered), **high SD = spread out**.

**Worked SD:** data 2, 4, 4, 4, 5, 5, 7, 9. Mean = {{40}/{8}} = 5. Deviations: −3,−1,−1,−1,0,0,2,4. Squares: 9,1,1,1,0,0,4,16 = 32. Variance = {{32}/{8}} = 4. **σ = 2.**

## C. Cumulative frequency & quartiles
- Cumulative frequency (cf) = running total. The **ogive** (cumulative frequency curve) plots cf against upper class boundaries.
- **Quartiles** from the ogive (or ordered data):
  - Q_{1} (lower quartile) at {{n}/{4}}, **median (Q_{2})** at {{n}/{2}}, Q_{3} (upper quartile) at {{3n}/{4}}.
  - **Interquartile range IQR = Q_{3} − Q_{1}** (spread of the middle half).
  - **Quartile deviation = (Q_{3} − Q_{1})/2.**
- Percentile: 90th percentile = value below which 90% of data falls.

## D. Probability (paired with stats in JAMB)
- P(event) = favourable / total outcomes, 0 ≤ P ≤ 1.
- P(A or B) = P(A) + P(B) − P(A and B). Mutually exclusive → P(A and B) = 0.
- P(A and B) = P(A) × P(B) for independent events.
- P(not A) = 1 − P(A).
- **Worked:** one die: P(even or >4) = P(even) + P(>4) − P(both) = {{3}/{6}} + {{2}/{6}} − {{1}/{6}} = {{4}/{6}} = **{{2}/{3}}** (6 counts in both).

## E. The traps JAMB sets
1. **Mean of grouped data needs class MARKS** (midpoints), not class boundaries.
2. Median of grouped data ≠ mean of the class limits; use the formula.
3. **SD uses squares** — never average the raw deviations (they cancel to 0!).
4. Frequency tables: Σf = n. If the table gives 'x and fx', recover x = fx/f.
5. Mode is a VALUE (or class), not the frequency itself.
6. In probability, "at least one" = 1 − P(none).
7. "OR" includes overlap; "AND" multiplies (independent). Read the exact word.
8. Adding a constant to every value: mean shifts by the constant, **SD unchanged**. Multiplying by k: both multiply by k.

## Self-test (answers at the bottom)
1. Mean of 3, 5, 7, 9, 11: (a) 6 (b) 7 (c) 8 (d) 9)
2. Median of 2, 8, 3, 7, 5: (a) 3 (b) 5 (c) 7 (d) 4)
3. Variance of 4, 4, 4, 4 is: (a) 4 (b) 2 (c) 1 (d) 0)
4. Q_{1} and Q_{3} of a set are 20 and 50; the IQR is: (a) 70 (b) 35 (c) 30 (d) 15)
5. A fair die: P(prime) = (a) {{1}/{2}} (b) {{1}/{3}} (c) {{2}/{3}} (d) {{1}/{6}}) (primes: 2,3,5)
6. Every value + 5: the SD (a) +5 (b) unchanged (c) ×5 (d) ÷5)
7. Grouped mean formula uses: (a) class limits (b) class marks (c) upper boundaries (d) frequencies)
8. P(A) = 0.3, P(B) = 0.4, independent: P(A and B) = (a) 0.7 (b) 0.12 (c) 0.1 (d) 0.35)

**Answers:** 1 b ({{35}/{5}}) · 2 b (ordered 2,3,5,7,8) · 3 d · 4 c · 5 a (2,3,5 = {{3}/{6}}) · 6 b · 7 b · 8 b
