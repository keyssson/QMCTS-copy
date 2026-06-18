import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero, i.e., \(x \neq -1\). We then clear the fraction by multiplying both sides by \(x+1\), resulting in the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x-9 = 2x + 2\). By isolating \(x\), we find \(x = -11\).
  -/
  -- Ensure that the denominator is not zero
  have h₂ : x + 1 ≠ 0 := by
    intro h₃
    rw [h₃] at h₁
    norm_num at h₁
  -- Clear the fraction by multiplying both sides by x + 1
  field_simp at h₁
  -- Expand and simplify the equation
  ring_nf at h₁
  -- Solve for x using linear arithmetic
  linarith