import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). By rearranging the terms, we find that \(x = -11\).
  -/
  -- Start by eliminating the fraction through cross-multiplication.
  have h : (x - 9) / (x + 1) = 2 := h₁
  field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg, neg_neg, neg_add_eq_sub] at h
  /- After cross-multiplication, we have:
     x - 9 = 2 * (x + 1)
  -/
  -- Expand and simplify the equation.
  linarith
  /- Simplifying the equation x - 9 = 2x + 2, we get x = -11.
     This is the final result.
  -/