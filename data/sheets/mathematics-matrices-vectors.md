# Matrices & Vectors — Mastery Notes
*2×2 matrix operations, determinants/inverses, vector algebra. Small topic, clean marks — learn the exact steps.*

## A. Matrices — the basics
- A matrix is a rectangular array. **2×2 = 2 rows, 2 columns.** Order (dimensions) = rows × columns.
- **Addition/subtraction:** element by element (same order only!).
  [1 2; 3 4] + [5 6; 7 8] = [6 8; 10 12].
- **Scalar multiplication:** multiply every element by the number.
- **Matrix multiplication:** (AB)_{ij} = row i of A · column j of B. **AB ≠ BA** in general (non-commutative!).
  [1 2; 3 4][5 6; 7 8] = [1×5+2×7  1×6+2×8; 3×5+4×7  3×6+4×8] = [19 22; 43 50].
- **Identity matrix I:** [1 0; 0 1] — AI = IA = A.

## B. Determinant & inverse (2×2)
- For A = [a b; c d]: **det A = ad − bc**. Singular if det = 0 (no inverse).
- **Inverse: A⁻¹ = ({{1}/{det}}) [d −b; −c a]** (swap a and d; negate b and c; divide by det).
- **Worked:** A = [3 1; 4 2]: det = 6 − 4 = 2. A⁻¹ = ½[2 −1; −4 3] = [1 −0.5; −2 1.5].
- **Solving AX = B:** X = A⁻¹B (multiply the inverse of the coefficient matrix by the constant column).
- **Worked:** 3x + y = 9; 4x + 2y = 14 → A = [3 1; 4 2], B = [9; 14] → X = A⁻¹B = [1 −0.5; −2 1.5][9; 14] = [2; 3] → **x = 2, y = 3**.

## C. Transformation matrices (the two JAMB uses)
- Reflection in the x-axis: [1 0; 0 −1]. y-axis: [−1 0; 0 1]. Line y = x: [0 1; 1 0].
- Rotation 90° anticlockwise about origin: [0 −1; 1 0]. Enlargement scale k: [k 0; 0 k].
- A point (x, y) transforms as [x'; y'] = M[x; y].

## D. Vectors — representation
- A vector has magnitude AND direction: **a** = [3; 4] (column) or →AB. |a| = √(3² + 4²) = 5.
- **Unit vector** = vector ÷ its magnitude. **i, j** = unit vectors along x, y axes.

## E. Vector operations
- **Add/subtract:** component-wise. 2a + 3b for a = [1; 2], b = [3; −1] → [2+9; 4−3] = [11; 1].
- **Magnitude:** |v| = √(x² + y²). **Direction:** θ = tan⁻¹(y/x) from the x-axis.
- **Parallel vectors:** one is a scalar multiple of the other (b = ka). **Equal vectors:** same magnitude AND direction.
- **Position vector** of P(x, y) = [x; y] from the origin. Vector AB = OB − OA = B − A.
- **Dot product:** a·b = |a||b|cos θ = x₁x₂ + y₁y₂. Perpendicular ⇔ a·b = 0.
- **Worked:** a = [2; 1], b = [1; −2]: a·b = 2 − 2 = 0 → **perpendicular**.

## F. The traps JAMB sets
- Matrix multiplication order matters: AB ≠ BA (check which is asked).
- det = 0 → no inverse ("singular matrix").
- Inverse formula: swap the diagonal, negate the off-diagonal — the sign flip is the classic error.
- Vectors: direction matters — [3; 4] ≠ [4; 3]. Negative components = opposite direction.
- Magnitude is always positive (the square root).
- To solve a linear system with matrices, multiply A⁻¹B in THAT order (not BA⁻¹).

## Self-test (answers at the bottom)
1. det[2 3; 1 4] = (a) 5 (b) 11 (c) −5 (d) 8)
2. [1 2; 0 3] + [2 1; 1 0] = (a) [3 3; 1 3] (b) [2 2; 0 0] (c) [3 1; 1 3] (d) [1 1; 1 3])
3. The inverse of [1 0; 0 1] is: (a) [0 1; 1 0] (b) [1 0; 0 1] (c) [−1 0; 0 −1] (d) none)
4. AB for A = [2 0; 1 3], B = [1 2; 0 1]: (a) [2 4; 1 5] (b) [2 1; 4 5] (c) [2 4; 0 3] (d) [2 2; 1 4])
5. |v| for v = [3; 4]: (a) 7 (b) 1 (c) 5 (d) 12)
6. Two vectors are perpendicular when their dot product is: (a) 1 (b) 0 (c) −1 (d) maximum)
7. det must be ... for the inverse to exist: (a) 0 (b) 1 (c) non-zero (d) negative)
8. AB = BA is: (a) always true (b) never true (c) true for some matrices (d) true for vectors)

**Answers:** 1 b (8−3) · 2 a · 3 b · 4 a ([2 0; 1 3][1 2; 0 1] = [2×1+0×0 2×2+0×1; 1×1+3×0 1×2+3×1] = [2 4; 1 5]) · 5 c · 6 b · 7 c · 8 c
