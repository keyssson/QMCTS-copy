import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero, which is given by \(x \neq -1\). We then proceed to solve the equation by isolating \(x\).
  1. Start with the equation \(\frac{x-9}{x+1}=2\).
  2. Multiply both sides by \(x+1\) to eliminate the fraction, yielding \(x-9 = 2(x+1)\).
  3. Expand and simplify the equation: \(x-9 = 2x + 2\).
  4. Rearrange the equation to isolate \(x\): \(x - 2x = 2 + 9\).
  5. Simplify further: \(-x = 11\).
  6. Multiply both sides by \(-1\) to solve for \(x\): \(x = -11\).
  Thus, the solution to the equation is \(x = -11\).
  -/
  have x_ne_minus_one : x ≠ -1 := h₀
  -- We know that x + 1 is not zero because it is in the denominator and we are given that x ≠ -1.
  have x_plus_one_ne_zero : (x + 1) ≠ 0 := by
    intro con
    apply x_ne_minus_one
    linarith
  -- Simplify the equation by eliminating the fraction using the fact that x + 1 ≠ 0.
  field_simp at h₁
  -- Solve the resulting linear equation using basic algebraic manipulations.
  linarith