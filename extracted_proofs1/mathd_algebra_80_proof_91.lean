import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1}=2\) for \(x\), we start by ensuring that the denominator is not zero, which is given by \(x \neq -1\). We then proceed to solve the equation by isolating \(x\).
  1. Start with the given equation:
     \[
     \frac{x-9}{x+1} = 2
     \]
  2. Multiply both sides by \(x+1\) to eliminate the fraction:
     \[
     x - 9 = 2(x + 1)
     \]
  3. Distribute the 2 on the right-hand side:
     \[
     x - 9 = 2x + 2
     \]
  4. Rearrange the equation to isolate \(x\):
     \[
     x - 2x = 2 + 9
     \]
     \[
     -x = 11
     \]
  5. Multiply both sides by -1 to solve for \(x\):
     \[
     x = -11
     \]
  -/
  -- Start with the given equation \(\frac{x-9}{x+1} = 2\)
  have h : (x - 9) / (x + 1) = 2 := h₁
  -- Ensure that the denominator is not zero, which is given by \(x \neq -1\)
  have h₁ : x + 1 ≠ 0 := by
    intro h₂
    -- If \(x + 1 = 0\), then \(x = -1\), which contradicts \(h₀\)
    apply h₀
    linarith
  -- Eliminate the fraction by multiplying both sides by \(x + 1\)
  field_simp at h
  -- Solve the resulting linear equation
  linarith