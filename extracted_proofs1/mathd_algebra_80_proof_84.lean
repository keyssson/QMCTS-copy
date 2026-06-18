import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation to isolate the fraction on one side. By cross-multiplying, we obtain a linear equation in \(x\). Solving this equation step-by-step, we find that \(x = -11\).
  -/
  -- Ensure x ≠ -1 to avoid division by zero.
  have h₂ : x ≠ -1 := by
    intro contra
    -- If x = -1, the original equation would be undefined.
    rw [contra] at h₀
    contradiction
  -- Rewrite the equation to isolate the fraction on one side.
  rw [eq_comm] at h₁
  -- Clear the fraction by multiplying both sides by (x + 1).
  field_simp [h₂, sub_eq_zero, add_eq_zero_iff_eq_neg] at h₁
  -- Solve the resulting linear equation.
  linarith