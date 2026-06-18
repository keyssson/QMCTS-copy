import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then proceed by clearing the fraction through multiplication by \(x+1\). This simplifies the equation to \(x-9 = 2(x+1)\). Expanding and simplifying further, we get \(x - 9 = 2x + 2\). By isolating \(x\), we find \(x = -11\).
  -/
  -- Ensure x + 1 is not zero to avoid division by zero.
  have : x + 1 ≠ 0 := by
    intro con
    apply h₀
    linarith
  -- Clear the fraction by multiplying both sides by x + 1.
  field_simp [this] at h₁
  -- Simplify the resulting equation using linear arithmetic.
  linarith