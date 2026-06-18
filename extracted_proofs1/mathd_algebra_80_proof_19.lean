import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator \(x+1\) is not zero. Given \(x \neq -1\), we proceed to clear the fraction by multiplying both sides by \(x+1\). This yields the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x-9 = 2x + 2\), which simplifies further to \(-9 = x + 2\). Solving for \(x\), we find \(x = -11\).
  -/
  -- Ensure that the denominator x + 1 is not zero.
  have h₂ : x + 1 ≠ 0 := by
    intro h
    apply h₀
    linarith
  -- Clear the fraction by multiplying both sides by x + 1.
  field_simp at h₁
  -- Expand and simplify the resulting equation.
  ring_nf at h₁ ⊢
  -- Solve the simplified linear equation.
  linarith