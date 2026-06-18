import Mathlib
import Aesop

open BigOperators Real Nat Topology Rat

theorem mathd_algebra_80 (x : ℝ) (h₀ : x ≠ -1) (h₁ : (x - 9) / (x + 1) = 2) : x = -11 := by
  /-
  To solve the equation \(\frac{x-9}{x+1} = 2\) for \(x\), we start by ensuring that \(x \neq -1\) to avoid division by zero. We then proceed to solve the equation step by step:
  1. Multiply both sides of the equation by \(x + 1\) to eliminate the fraction:
     \[
     x - 9 = 2(x + 1)
     \]
  2. Distribute the 2 on the right-hand side:
     \[
     x - 9 = 2x + 2
     \]
  3. Rearrange the equation to isolate terms involving \(x\) on one side:
     \[
     x - 2x = 2 + 9
     \]
  4. Simplify the equation:
     \[
     -x = 11
     \]
  5. Multiply both sides by -1 to solve for \(x\):
     \[
     x = -11
     \]
  Thus, the solution to the equation \(\frac{x-9}{x+1} = 2\) is \(x = -11\).
  -/
  -- Ensure that x + 1 is not zero to avoid division by zero.
  have h : x + 1 ≠ 0 := by
    intro h'
    apply h₀
    -- If x + 1 = 0, then x = -1, which contradicts h₀.
    linarith
  -- Eliminate the fraction by multiplying both sides by x + 1.
  field_simp [h] at h₁
  -- Simplify the equation to solve for x.
  linarith