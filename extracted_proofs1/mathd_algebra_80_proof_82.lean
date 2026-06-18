import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). By rearranging the terms, we find that \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Therefore, \(x = -11\).
  -/
  -- Ensure x + 1 is not zero to avoid division by zero
  have h : (x + 1) ≠ 0 := by
    intro h_1
    rw [h_1] at h₁
    norm_num at h₁
  -- Eliminate the fraction by cross-multiplying
  field_simp at h₁
  -- Expand and simplify the equation
  ring_nf at h₁
  -- Solve the linear equation
  linarith