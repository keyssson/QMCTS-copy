import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero. Given \(x \neq -1\), we can safely manipulate the equation. We rewrite the equation by multiplying both sides by \(x+1\) to eliminate the fraction. This yields \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\). Rearranging the terms to isolate \(x\), we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Thus, solving for \(x\), we get \(x = -11\).
  -/
  -- Ensure the denominator is not zero by asserting x ≠ -1
  have h : x + 1 ≠ 0 := by
    intro H
    apply h₀
    linarith
  -- Eliminate the fraction by multiplying both sides by x + 1
  field_simp at h₁
  -- Expand and simplify the equation
  ring_nf at h₁
  -- Solve the resulting linear equation
  linarith