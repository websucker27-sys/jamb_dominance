# Probability — Mastery Notes
*Counting, the addition/multiplication rules, tree diagrams, conditional basics. Clean marks if you count carefully.*

## A. The foundation
- **P(event) = favourable outcomes / total outcomes.** 0 ≤ P ≤ 1. P(sure) = 1, P(impossible) = 0.
- **P(not A) = 1 − P(A).** This one line solves "at least one" questions: P(at least one) = 1 − P(none).
- **Worked:** two dice: P(sum = 7) = {{6}/{36}} = {{1}/{6}} (pairs: 16, 25, 34, 43, 52, 61).

## B. The two rules (know which one applies)
1. **OR (addition):** P(A or B) = P(A) + P(B) − P(A and B). Mutually exclusive (cannot both happen) → P(A and B) = 0 → just add.
2. **AND (multiplication):** P(A and B) = P(A) × P(B) for INDEPENDENT events. Without replacement: P changes after the first draw (dependent).
- **Worked:** bag of 3 red, 2 blue. Two draws WITHOUT replacement: P(both red) = ({{3}/{5}})({{2}/{4}}) = {{3}/{10}}. WITH replacement: ({{3}/{5}})({{3}/{5}}) = {{9}/{25}}.

## C. Tree diagrams (the reliable method)
1. Draw every branch with its probability. 2. Along a path, MULTIPLY. 3. Between paths, ADD.
- **Worked:** factory: 90% pass machine A, 80% of those pass B → P(both) = 0.72. P(neither) = 0.1 × 0.2 = 0.02. P(exactly one) = 0.9×0.2 + 0.1×0.8 = 0.26.

## D. Venn diagrams & sets (probability flavour)
- P(A∪B) = P(A) + P(B) − P(A∩B). Draw and fill the intersection FIRST.
- **Worked:** P(A) = 0.5, P(B) = 0.4, P(A∩B) = 0.2 → P(A∪B) = 0.7. P(neither) = 1 − 0.7 = 0.3.

## E. Conditional probability (the intro JAMB needs)
- **P(A | B) = {{P(A and B)}/{P(B)}}** ("A given B happened").
- **Worked:** from the factory: of the items that passed A, P(pass B | passed A) = 0.8 (directly from the tree branch).

## F. Expected value & arrangements
- **Expected number** = n × p (n trials, probability p). Expected gain = Σ(value × probability).
- **Arrangements:** n! ways to order n distinct items. nPr = {{n!}/{(n − r)}}! (order matters), nCr = {{n!}/{r!(n − r)}}! (groups/selections).
- **Worked:** 5 books on a shelf: 5! = 120 arrangements. Choose 3 of 8: 8C_{3} = 56.

## G. The traps JAMB sets
- Dice: the sample space is 36, not 6. Cards: 52 (13 × 4), aces 4, face cards 12.
- "Or" includes overlap (subtract the intersection); "and" multiplies (check independence).
- Without replacement: the denominator DROPS on the second draw.
- "At least one" = 1 − P(none) — never count the cases individually (though you can).
- P of a complement + P of event = 1 exactly.
- nCr vs nPr: order matters = permutation (arrangements); order irrelevant = combination (committees).

## Self-test (answers at the bottom)
1. P(even number on a die) = (a) {{1}/{6}} (b) {{1}/{3}} (c) {{1}/{2}} (d) {{2}/{3}})
2. Two coins: P(two heads) = (a) {{1}/{2}} (b) {{1}/{3}} (c) {{1}/{4}} (d) {{2}/{3}})
3. P(A) = 0.7: P(not A) = (a) 0.7 (b) 0.3 (c) 1.7 (d) 0)
4. A bag: 4 white, 6 black; one draw: P(white) = (a) {{4}/{6}} (b) {{2}/{5}} (c) {{3}/{5}} (d) {{1}/{2}})
5. Two dice: P(sum = 8) = (a) {{5}/{36}} (b) {{6}/{36}} (c) {{4}/{36}} (d) {{1}/{6}})
6. 5C_{2} = (a) 10 (b) 20 (c) 25 (d) 120)
7. P(A∪B) with P(A) = 0.5, P(B) = 0.4, independent: (a) 0.9 (b) 0.7 (c) 0.2 (d) 0.8)
8. A coin tossed 3 times: P(at least one head) = (a) {{1}/{8}} (b) {{3}/{8}} (c) {{7}/{8}} (d) {{1}/{2}})

**Answers:** 1 c · 2 c · 3 b · 4 b ({{4}/{10}}) · 5 a (5: 26,35,44,53,62) · 6 a · 7 b (0.5+0.4−0.2) · 8 c (1 − {{1}/{8}})
