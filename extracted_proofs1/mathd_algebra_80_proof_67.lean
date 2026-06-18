import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). By isolating \(x\), we find that \(x = -11\).
  -/
  -- Cross-multiply to eliminate the fraction, resulting in the equation (x - 9) = 2 * (x + 1)
  have h : (x - 9) = 2 * (x + 1) := by
    field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg, eq_self_iff_true, not_true, false_or] at h₁
    linarith
  -- Expand and simplify the equation to isolate x
  linarith