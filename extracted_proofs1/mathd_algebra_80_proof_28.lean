import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation by subtracting 2 from both sides, resulting in \(\frac{x-9}{x+1} - 2 = 0\). Simplifying this expression using algebraic manipulations, we find that \(x = -11\).
  -/
  have : x = -11 := by
    -- We know that x + 1 is not zero because x ≠ -1.
    have : x + 1 ≠ 0 := by
      intro h
      apply h₀
      linarith
    -- Rewrite the equation by subtracting 2 from both sides.
    rw [← sub_eq_zero] at h₁
    -- Simplify the equation by clearing the fraction.
    field_simp [this] at h₁
    -- Solve for x using linear arithmetic.
    linarith
  -- Conclude that x = -11.
  simpa