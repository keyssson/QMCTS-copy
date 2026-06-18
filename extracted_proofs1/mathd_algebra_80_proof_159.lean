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
  -- We need to ensure that the denominator is not zero, which is given by h₀.
  field_simp [x_ne_minus_one, sub_eq_zero, add_eq_zero_iff_eq_neg, eq_self_iff_true,
    not_true, false_and] at h₁
  -- Simplify the equation by eliminating the fraction using field_simp.
  linarith
  -- Solve the resulting linear equation using linarith.