import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1} = 2\) for \(x\), we start by ensuring that \(x + 1 \neq 0\) to avoid division by zero. We then rewrite the equation to isolate the fraction on one side. By simplifying and solving the resulting linear equation, we find that \(x = -11\).
  -/
  have h₂ : x + 1 ≠ 0 := by
    intro contra
    apply h₀
    linarith
  -- Rewrite the equation to isolate the fraction on one side.
  rw [eq_comm] at h₁
  -- Simplify the fraction by clearing the denominator.
  field_simp [h₂] at h₁
  -- Solve the resulting linear equation.
  linarith