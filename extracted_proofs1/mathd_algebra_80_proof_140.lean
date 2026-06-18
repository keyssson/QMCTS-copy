import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation to isolate the fraction on one side. By cross-multiplying, we obtain a linear equation which simplifies to \(x - 9 = 2(x + 1)\). Solving this equation step-by-step, we find that \(x = -11\).
  -/
  -- Ensure x ≠ -1 to avoid division by zero
  have : x ≠ -1 := by
    intro hx
    rw [hx] at h₀
    -- If x = -1, then h₀ becomes -1 ≠ -1, which is a contradiction
    simp at h₀
  -- Rewrite the equation to isolate the fraction on one side
  rw [eq_comm] at h₁
  -- Clear the fraction by multiplying both sides by (x + 1)
  field_simp [*, sub_eq_zero, add_eq_zero_iff_eq_neg] at h₁
  -- Simplify the resulting equation using linear arithmetic
  linarith