import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation using the definition of division and simplify the resulting expression. By isolating \(x\), we find that \(x = -11\).
  -/
  -- Ensure that x + 1 is not zero to avoid division by zero.
  have x_ne_minus_one : x + 1 ≠ 0 := by
    intro contradiction
    apply h₀
    linarith
  -- Rewrite the equation using the definition of division.
  rw [div_eq_iff x_ne_minus_one] at h₁
  -- Simplify the equation to isolate x.
  linarith