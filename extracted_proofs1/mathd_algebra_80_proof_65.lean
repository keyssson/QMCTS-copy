import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then manipulate the equation to isolate \(x\). First, we multiply both sides by \(x+1\) to clear the fraction. This gives us the equation \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x - 9 = 2x + 2\). Rearranging terms to isolate \(x\), we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Therefore, \(x = -11\).
  -/
  have h₂ : x = -11 := by
    -- Ensure x ≠ -1 to avoid division by zero
    have h₃ : x + 1 ≠ 0 := by
      intro h₄
      -- If x + 1 = 0, then x = -1, which contradicts h₀
      apply h₀
      linarith
    -- Clear the fraction by multiplying both sides by x + 1
    field_simp at h₁
    -- Solve the resulting linear equation
    linarith
  -- The solution x = -11 is already derived, so we use it directly
  exact h₂