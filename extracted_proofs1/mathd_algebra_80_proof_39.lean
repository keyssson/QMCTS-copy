import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1} = 2\) for \(x\), we start by eliminating the fraction through cross-multiplication. This gives us the equation \(x - 9 = 2(x + 1)\). Expanding and simplifying this equation, we obtain \(x - 9 = 2x + 2\). By rearranging the terms, we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Multiplying both sides by \(-1\), we get \(x = -11\).
  -/
  -- Cross-multiply to eliminate the fraction, resulting in the equation (x - 9) = 2(x + 1)
  have h₂ : x - 9 = 2 * (x + 1) := by
    field_simp [h₀, sub_eq_zero, add_eq_zero_iff_eq_neg, eq_self_iff_true,
      or_false_iff] at h₁ ⊢
    linarith
  -- Expand and simplify the equation to get x - 9 = 2x + 2
  have h₃ : x - 9 = 2 * x + 2 := by linarith
  -- Rearrange the terms to isolate x on one side of the equation
  have h₄ : x - 2 * x = 2 + 9 := by linarith
  -- Simplify the equation to get -x = 11
  have h₅ : -x = 11 := by linarith
  -- Multiply both sides by -1 to solve for x
  have h₆ : x = -11 := by linarith
  -- Conclude the proof
  exact h₆