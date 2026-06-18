import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation to isolate the fraction on one side. Multiplying both sides by \(x+1\) to clear the fraction, we get \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). Rearranging terms to isolate \(x\), we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Finally, solving for \(x\), we get \(x = -11\).
  -/
  -- Ensure x ≠ -1 to avoid division by zero
  have x_ne_minus_one : x ≠ -1 := by
    intro h
    apply h₀
    linarith
  -- Rewrite the equation to isolate the fraction on one side
  rw [eq_comm] at h₁
  -- Clear the fraction by multiplying both sides by x + 1
  field_simp [x_ne_minus_one, sub_eq_zero, add_eq_zero_iff_eq_neg] at h₁
  -- Simplify the equation to solve for x
  linarith