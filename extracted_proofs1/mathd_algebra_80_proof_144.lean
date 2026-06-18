import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then manipulate the equation to isolate \(x\). Multiplying both sides by \(x+1\) to clear the fraction, we get \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). Rearranging terms to solve for \(x\), we find \(x = -11\).
  -/
  have h : x ≠ -1 := h₀
  -- Ensure that x ≠ -1 to avoid division by zero
  field_simp [h, sub_eq_zero, add_eq_zero_iff_eq_neg, or_imp, forall_and] at h₁
  -- Clear the fraction by multiplying both sides by x + 1
  ring_nf at h₁
  -- Simplify the equation to isolate x
  linarith
  -- Solve for x using linear arithmetic