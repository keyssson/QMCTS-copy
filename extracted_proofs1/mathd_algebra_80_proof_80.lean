import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero, which is given by \(x \neq -1\). We then rewrite the equation to isolate the numerator and denominator. By multiplying both sides by \(x+1\), we obtain \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\). Rearranging terms to isolate \(x\), we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Thus, \(x = -11\).
  -/
  have h₂ : x = -11 := by
    -- Ensure that the denominator is not zero
    have h₂_1 : x + 1 ≠ 0 := by
      intro h₂_2
      apply h₀
      linarith
    -- Rewrite the equation to isolate the numerator and denominator
    rw [eq_comm] at h₁
    -- Clear the fraction by multiplying both sides by the denominator
    field_simp at h₁
    -- Expand and simplify the equation
    linarith
  -- The solution is x = -11
  exact h₂