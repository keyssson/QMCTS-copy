import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then clear the fraction by multiplying both sides by \(x+1\), resulting in the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x-9 = 2x + 2\). Rearranging the terms to isolate \(x\), we obtain \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Thus, \(x = -11\).
  -/
  have h₂ : x + 1 ≠ 0 := by
    -- Ensure that x + 1 is not zero to avoid division by zero.
    intro h
    apply h₀
    linarith
  -- Clear the fraction by multiplying both sides by x + 1.
  field_simp at h₁
  -- Expand and simplify the resulting equation.
  ring_nf at h₁
  -- Solve the linear equation for x.
  linarith