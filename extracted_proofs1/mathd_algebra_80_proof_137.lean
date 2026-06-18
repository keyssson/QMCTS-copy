import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero, which is given by \(x \neq -1\). We then proceed to clear the fraction by multiplying both sides by \(x+1\), resulting in the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x-9 = 2x + 2\). By isolating \(x\), we find \(x = -11\), which satisfies the original equation.
  -/
  have h : x + 1 ≠ 0 := by
    intro hx
    -- Assume the denominator is zero and derive a contradiction.
    rw [hx] at h₁
    simp at h₁
  -- Clear the fraction by multiplying both sides by (x + 1).
  field_simp [h] at h₁
  -- Solve the resulting linear equation.
  linarith