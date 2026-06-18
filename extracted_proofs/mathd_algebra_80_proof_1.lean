import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then simplify the equation by multiplying both sides by \(x+1\) to eliminate the fraction. This results in the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x-9 = 2x + 2\). Rearranging terms to isolate \(x\), we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Thus, \(x = -11\).
  -/
  -- Ensure that x + 1 ≠ 0 to avoid division by zero
  have h : x + 1 ≠ 0 := by
    intro hc
    apply h₀
    linarith
  -- Simplify the equation by eliminating the fraction
  field_simp at h₁
  -- Expand and simplify the equation
  ring_nf at h₁
  -- Solve for x using linear arithmetic
  linarith