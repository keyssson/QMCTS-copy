import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1} = 2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). By isolating \(x\), we find that \(x = -11\).
  -/
  have h₀' : x + 1 ≠ 0 := by
    intro h
    apply h₀
    linarith
  -- Eliminate the fraction by cross-multiplying
  field_simp at h₁
  -- Expand and simplify the equation
  ring_nf at h₁
  -- Solve for x by isolating it
  linarith