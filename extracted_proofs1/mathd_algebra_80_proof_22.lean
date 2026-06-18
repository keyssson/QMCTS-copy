import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero, which is given by \(x \neq -1\). We then proceed to solve the equation by isolating \(x\). Multiplying both sides by \(x+1\) to eliminate the fraction, we get:
  \[ x - 9 = 2(x + 1) \]
  Expanding the right-hand side, we have:
  \[ x - 9 = 2x + 2 \]
  Next, we rearrange the equation to isolate \(x\):
  \[ x - 2x = 2 + 9 \]
  \[ -x = 11 \]
  Multiplying both sides by \(-1\) to solve for \(x\), we obtain:
  \[ x = -11 \]
  -/
  have h₁' : x - 9 = 2 * (x + 1) := by
    field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg, eq_self_iff_true,
      or_true] at h₁
    linarith
  -- Simplify the equation to isolate x
  linarith