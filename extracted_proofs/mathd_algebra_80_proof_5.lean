import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then rewrite the equation in a form that allows us to eliminate the fraction by multiplying both sides by \(x + 1\). This step simplifies the equation to \(x - 9 = 2(x + 1)\). Expanding and simplifying the right-hand side, we get \(x - 9 = 2x + 2\). By isolating \(x\), we find that \(x = -11\).
  -/
  -- Ensure that x + 1 ≠ 0 to avoid division by zero.
  have h₀' : x + 1 ≠ 0 := by
    intro con
    apply h₀
    linarith
  -- Eliminate the fraction by multiplying both sides by x + 1.
  field_simp at h₁
  -- Simplify the equation to isolate x.
  linarith