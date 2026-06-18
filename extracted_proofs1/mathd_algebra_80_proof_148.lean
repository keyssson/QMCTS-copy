import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x-9=2(x+1)\). Expanding and simplifying this equation, we obtain \(x-9=2x+2\). By rearranging the terms, we find \(x-2x=2+9\), which simplifies to \(-x=11\). Solving for \(x\), we get \(x=-11\).
  -/
  have x_eq_neg11 : x = -11 := by
    apply Eq.symm
    field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg, or_self] at h₁
    -- Eliminate the fraction by cross-multiplying and simplifying.
    linarith
  -- The goal is already achieved, so we can simply use the assumption.
  assumption