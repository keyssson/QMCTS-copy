import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then clear the fraction by multiplying both sides by \(x+1\), resulting in the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\). Rearranging terms to isolate \(x\), we obtain \(x - 2x = 9 + 2\), which simplifies to \(-x = 11\). Finally, solving for \(x\), we find \(x = -11\).
  -/
  -- Ensure x ≠ -1 to avoid division by zero
  have h₂ : x ≠ -1 := by
    intro h
    rw [h] at h₀
    exact h₀ rfl
  -- Clear the fraction by multiplying both sides by (x + 1)
  field_simp [h₀, h₂, sub_eq_zero, add_eq_zero_iff_eq_neg] at h₁
  -- Simplify the resulting equation using linear arithmetic
  linarith