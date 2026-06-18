import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation using the fact that \(2\) can be expressed as \(\frac{2(x+1)}{x+1}\). By equating the two expressions and simplifying, we find that \(x = -11\).
  -/
  -- Ensure that x + 1 ≠ 0 to avoid division by zero
  have : x + 1 ≠ 0 := by
    intro h
    apply h₀
    linarith
  -- Rewrite the equation using the fact that 2 can be expressed as 2(x+1)/(x+1)
  rw [eq_comm] at h₁
  field_simp [this] at h₁
  -- Simplify the equation to solve for x
  linarith