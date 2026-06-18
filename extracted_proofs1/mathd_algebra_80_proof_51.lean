import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then manipulate the equation to isolate \(x\). First, we clear the fraction by multiplying both sides by \(x+1\), resulting in \(x-9 = 2(x+1)\). Next, we expand and simplify the equation: \(x - 9 = 2x + 2\). Rearranging terms to isolate \(x\), we get \(x - 2x = 2 + 9\), which simplifies to \(-x = 11\). Finally, we solve for \(x\) by multiplying both sides by \(-1\), yielding \(x = -11\).
  -/
  -- Ensure x + 1 ≠ 0 to avoid division by zero
  have : x + 1 ≠ 0 := by
    intro h₂
    -- If x + 1 = 0, then h₀ would be contradicted, leading to a contradiction
    apply h₀
    linarith
  -- Clear the fraction by multiplying both sides by x + 1
  field_simp [this] at h₁
  -- Simplify the resulting equation
  ring_nf at h₁
  -- Solve the linear equation for x
  linarith