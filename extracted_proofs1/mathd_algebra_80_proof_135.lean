import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x-9=2(x+1)\). Expanding and simplifying this equation, we obtain \(x-9=2x+2\). By rearranging the terms, we find \(x-2x=2+9\), which simplifies to \(-x=11\). Solving for \(x\), we get \(x=-11\).
  -/
  have x_eq_neg11 : x = -11 := by
    apply Eq.symm
    -- Eliminate the fraction by cross-multiplying and simplifying
    field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg] at h₁
    -- The equation simplifies to x - 9 = 2(x + 1)
    -- Expand and simplify: x - 9 = 2x + 2
    -- Rearrange terms: x - 2x = 2 + 9
    -- Simplify further: -x = 11
    -- Solve for x: x = -11
    linarith
  -- The final result is x = -11
  exact x_eq_neg11