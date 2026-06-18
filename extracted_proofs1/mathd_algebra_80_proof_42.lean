import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation by multiplying both sides by \(x+1\), leading to \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x-9 = 2x + 2\), which simplifies to \(x = -11\).
  -/
  -- Ensure that x + 1 is not zero to avoid division by zero.
  have x_plus_1_not_zero : x + 1 ≠ 0 := by
    intro h
    apply h₀
    linarith
  -- Rewrite the equation by multiplying both sides by x + 1.
  rw [div_eq_iff x_plus_1_not_zero] at h₁
  -- Expand and simplify the equation.
  linarith