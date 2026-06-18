import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero. We then proceed to solve the equation by isolating \(x\). Multiplying both sides by \(x+1\) to eliminate the fraction, we get \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we obtain \(x-9 = 2x + 2\). Rearranging terms to isolate \(x\), we find \(x = -11\).
  -/
  -- Ensure that the denominator is not zero.
  have : x + 1 ≠ 0 := by
    intro con
    apply h₀
    linarith
  -- Eliminate the fraction by multiplying both sides by x + 1.
  field_simp [this] at h₁
  -- Expand and simplify the equation.
  ring_nf at h₁
  -- Solve for x by rearranging terms.
  linarith