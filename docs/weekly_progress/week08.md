
# Week 8: Loop-Invariant Code Motion

Implemented the LICM optimization pass in `src/optimizer/loop_invariant.py`.

### Work completed

1. **Natural loop detection**
   - Reused the existing CFG.
   - Calculated dominators.
   - Identified back edges and collected natural loop bodies.

2. **Invariant instruction detection**
   - Identified computations whose operands remain unchanged inside a loop.
   - Checked definitions and uses of temporary values.
   - Repeated the analysis to identify dependent invariant computations.

3. **Safety checks**
   - Restricted movement to safe, side-effect-free operations.
   - Excluded division, modulo, function calls and memory operations.
   - Prevented hoisting when a temporary could be undefined outside a loop that executes zero times.

4. **Pre-header creation**
   - Created a unique pre-header before the loop header.
   - Moved eligible invariant instructions into it.
   - Redirected incoming jumps and removed the original instructions.

The implementation reuses the existing CFG and `InstructionEditor` utilities.
