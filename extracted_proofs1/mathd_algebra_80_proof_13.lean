import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). By rearranging the terms, we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Solving for \(x\), we get \(x = -11\).
  -/
  -- Eliminate the fraction by cross-multiplying to get a linear equation.
  have h₁ : x - 9 = 2 * (x + 1) := by
    field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg] at h₁
    linarith
  /- Cross-multiplying gives:
     x - 9 = 2 * (x + 1)
  -/
  -- Expand and simplify the equation.
  linarith