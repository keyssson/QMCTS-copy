import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero, which is given by \(x \neq -1\). We then rewrite the equation to eliminate the fraction by multiplying both sides by \(x+1\). This results in the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\). By isolating \(x\), we find \(x = -11\).
  -/
  -- Ensure that the denominator is not zero, which is given by x ≠ -1.
  have h₂ : x + 1 ≠ 0 := by
    intro h
    apply h₀
    -- If x + 1 = 0, then x = -1, which contradicts h₀.
    linarith
  -- Eliminate the fraction by multiplying both sides by x + 1.
  rw [div_eq_iff h₂] at h₁
  -- Expand and simplify the equation.
  linarith