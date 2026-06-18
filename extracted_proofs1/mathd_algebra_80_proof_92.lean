import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then clear the fraction by multiplying both sides by \(x+1\), leading to the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\), which simplifies further to \(-9 - 2 = x - 2x\), or \(-11 = -x\). Thus, \(x = -11\).
  -/
  have : x = -11 := by
    have : x ≠ -1 := h₀
    -- Ensure x ≠ -1 to avoid division by zero
    field_simp [this, sub_eq_zero, add_eq_zero_iff_eq_neg, or_false] at h₁
    -- Clear the fraction by multiplying both sides by x+1
    linarith
  -- Simplify the equation x - 9 = 2(x + 1) to x = -11
  simp_all