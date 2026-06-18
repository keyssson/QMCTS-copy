import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero. Given \(x \neq -1\), we can proceed with the algebraic manipulation. We clear the fraction by multiplying both sides by \(x+1\), leading to the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\). Rearranging terms to isolate \(x\), we obtain \(-9 - 2 = x - 2x\), which simplifies to \(-11 = -x\). Multiplying both sides by \(-1\), we find \(x = -11\).
  -/
  have h : x + 1 ≠ 0 := by
    -- Ensure that the denominator is not zero.
    intro h_1
    apply h₀
    linarith
  -- Clear the fraction by multiplying both sides by (x + 1).
  field_simp at h₁
  -- Expand and simplify the resulting equation.
  linarith