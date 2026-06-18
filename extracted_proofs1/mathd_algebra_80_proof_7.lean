import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then manipulate the equation to isolate \(x\). First, we clear the fraction by multiplying both sides by \(x+1\), resulting in \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\). Rearranging terms to isolate \(x\), we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Finally, solving for \(x\), we obtain \(x = -11\).
  -/
  -- Ensure x + 1 ≠ 0 to avoid division by zero
  have x_not_minus_1 : x + 1 ≠ 0 := by
    intro con
    apply h₀
    linarith
  -- Clear the fraction by multiplying both sides by x + 1
  field_simp at h₁
  -- Simplify the resulting equation using linear arithmetic
  linarith