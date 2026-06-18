import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation to have the fraction on the right-hand side. Multiplying both sides by \(x+1\) to clear the fraction, we get \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). Rearranging the terms to isolate \(x\), we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Therefore, \(x = -11\).
  -/
  -- Ensure that x + 1 is not zero to avoid division by zero.
  have : x + 1 ≠ 0 := by
    intro h₂
    rw [h₂] at h₁
    simp at h₁
  -- Rewrite the equation to have the fraction on the right-hand side.
  rw [eq_comm] at h₁
  -- Clear the fraction by multiplying both sides by x + 1.
  field_simp [this] at h₁
  -- Expand and simplify the equation.
  linarith