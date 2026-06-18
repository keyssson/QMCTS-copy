import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). By rearranging the terms, we find that \(x = -11\).
  -/
  -- We know that x + 1 is not zero because x ≠ -1.
  have h : (x + 1) ≠ 0 := by
    intro hc
    apply h₀
    -- If x + 1 = 0, then x = -1, which contradicts h₀.
    linarith
  -- Eliminate the fraction by multiplying both sides by x + 1.
  field_simp at h₁
  -- Simplify the resulting equation using linear arithmetic.
  linarith