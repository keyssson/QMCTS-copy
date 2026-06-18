import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero, which is given by \(x \neq -1\). We then clear the fraction by multiplying both sides by \(x+1\). This results in the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\). Rearranging the terms to isolate \(x\), we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Thus, \(x = -11\).
  -/
  -- Ensure that the denominator is not zero
  have h₀ : x ≠ -1 := h₀
  -- Clear the fraction by multiplying both sides by (x + 1)
  field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg, eq_self_iff_true, not_true_eq_false] at h₁
  -- Simplify the resulting equation using linear arithmetic
  linarith
  -- Handle any remaining assumptions
  <;> assumption
  <;> simp_all
  <;> linarith