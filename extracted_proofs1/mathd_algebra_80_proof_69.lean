import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1} = 2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then manipulate the equation to isolate \(x\). Multiplying both sides by \(x+1\) to clear the fraction, we get \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we obtain \(x-9 = 2x + 2\). Rearranging terms to isolate \(x\), we find \(x - 2x = 9 + 2\), which simplifies to \(-x = 11\). Thus, \(x = -11\).
  -/
  -- Ensure x + 1 is not zero to avoid division by zero
  have h₂ : x + 1 ≠ 0 := by
    intro h₃
    -- If x + 1 = 0, then substituting into the equation leads to a contradiction
    apply h₀
    linarith
  -- Clear the fraction by multiplying both sides by x + 1
  field_simp at h₁
  -- Expand and simplify the equation
  ring_nf at h₁
  -- Solve the linear equation for x
  linarith