import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). By rearranging the terms, we find that \(x = -11\).
  -/
  have x_eq : x = -11 := by
    -- Eliminate the fraction by cross-multiplying
    field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg, eq_self_iff_true, not_true] at h₁
    -- Expand and simplify the resulting equation
    linarith
  -- Conclude the proof by stating the final result
  exact x_eq