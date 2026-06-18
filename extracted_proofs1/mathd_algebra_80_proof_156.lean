import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x-9=2(x+1)\). Expanding and simplifying this equation, we obtain \(x-9=2x+2\). By rearranging the terms, we find \(x-2x=2+9\), which simplifies to \(-x=11\). Solving for \(x\), we get \(x=-11\).
  -/
  have x_eq_neg11 : x = -11 := by
    apply Eq.symm
    -- Use the fact that 2 is not equal to 0 to eliminate the fraction
    field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg, neg_neg] at h₁
    -- Simplify the equation to solve for x
    linarith
  -- Substitute the value of x back into the original equation to verify
  rw [x_eq_neg11] at h₁
  linarith