import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1} = 2\) for \(x\), we start by ensuring that the denominator is not zero, i.e., \(x + 1 \neq 0\). This is given by \(h₀ : x ≠ -1\). We then rewrite the equation using the equality of fractions, leading to the equation \(x - 9 = 2(x + 1)\). Solving this linear equation step-by-step, we find that \(x = -11\).
  -/
  -- Rewrite the equation using the equality of fractions.
  rw [div_eq_iff (show (x + 1 : ℝ) ≠ 0 by intro h; apply h₀; linarith)] at h₁
  -- This gives us the equation x - 9 = 2(x + 1).
  -- Solving this equation:
  -- x - 9 = 2x + 2
  -- -9 - 2 = x
  -- -11 = x
  linarith