import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero, which is given by \(x \neq -1\). We then proceed to clear the fraction by multiplying both sides by \(x+1\). This yields the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\). By rearranging the terms, we obtain \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Finally, solving for \(x\), we find \(x = -11\).
  -/
  -- Ensure that the denominator is not zero, which is given by x ≠ -1.
  have h₀ : x + 1 ≠ 0 := by
    intro h₁
    have : x = -1 := by linarith
    -- Contradiction arises as x cannot be both -1 and not -1.
    contradiction
  -- Clear the fraction by multiplying both sides by x+1.
  field_simp at h₁
  -- Expand and simplify the equation.
  ring_nf at h₁
  -- Solve for x using linear arithmetic.
  linarith