import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation as an equality of the form \(2 = \frac{x-9}{x+1}\). By cross-multiplying, we obtain a linear equation in \(x\). Solving this equation step-by-step, we find that \(x = -11\).
  -/
  -- Ensure that x + 1 ≠ 0 to avoid division by zero
  have h : x + 1 ≠ 0 := by
    intro h_1
    -- If x + 1 = 0, then the equation becomes undefined
    rw [h_1] at h₁
    simp at h₁
  -- Rewrite the equation as an equality of the form 2 = (x - 9) / (x + 1)
  rw [eq_comm] at h₁
  -- Clear the fraction by multiplying both sides by (x + 1)
  field_simp at h₁
  -- Solve the resulting linear equation using linarith
  linarith