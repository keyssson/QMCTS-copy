import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then manipulate the equation to isolate \(x\). First, we multiply both sides by \(x+1\) to clear the fraction. This gives us \(x-9 = 2(x+1)\). Expanding and simplifying this equation, we get \(x-9 = 2x + 2\). Rearranging the terms to isolate \(x\), we find \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Therefore, \(x = -11\).
  -/
  have : x = -11 := by
    have h₂ := h₁
    -- Ensure that x + 1 ≠ 0 to avoid division by zero
    have h₃ : x + 1 ≠ 0 := by
      intro h₄
      have h₅ : x = -1 := by linarith
      contradiction
    -- Clear the fraction by multiplying both sides by x + 1
    field_simp at h₂
    -- Solve the resulting linear equation
    linarith
  exact this