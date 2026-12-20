# Optimization Pipeline (Week 8)

The optimizer takes the unoptimised three-address code from Week 7 and returns a shorter or faster
list of instructions with the same behaviour. It is built from three shared pieces plus the passes.

| Piece | File | Purpose |
|---|---|---|
| Instruction editor | `src/optimizer/rewriter.py` | The only way passes change code: rewrite, remove and insert instructions |
| Control flow graph | `src/optimizer/cfg.py` | Splits TAC into basic blocks and links them with control-flow edges |
| Pass manager | `src/optimizer/pass_manager.py` | Runs the passes in order, repeats until nothing changes, checks every result |

## Pass order

```
unoptimised TAC
      |
      v
1. constant_folding             (Barongo)  fold constants, propagate, apply algebraic identities
2. dead_code_elimination        (ykw)      remove assignments whose result is never read
3. loop_invariant_code_motion   (Angel)    hoist loop-invariant instructions into a pre-header
      |
      v   repeat 1-3 until a full round changes nothing (at most 10 rounds)
optimised TAC
```

Why this order:

1. **Constant folding first.** It turns `t0 = 2 * 3` into `t0 = 6` and propagates the value, which exposes
   instructions that are now dead and expressions that are now loop-invariant.
2. **Dead code elimination before loop motion.** Removing dead instructions first means loop motion never
   hoists code that was going to be deleted anyway.
3. **Loop-invariant code motion last.** It runs on the cleanest code, and its pre-header instructions can
   then be folded or cleaned up by the next round.
4. **Repeat to a fixed point.** Each pass can create work for the others (a hoisted constant can be folded,
   a folded branch can leave dead code). The loop ends when a whole round changes nothing, or after 10 rounds.

`PassManager.with_default_order(passes)` sorts any list of passes into this order by their `name`
(`constant_folding`, `dead_code_elimination`, `loop_invariant_code_motion`). Passes with another name run last.

## Writing a pass

```python
from src.optimizer.pass_manager import OptimizationPass
from src.optimizer.rewriter import InstructionEditor

class MyPass(OptimizationPass):
    name = "my_pass"

    def run(self, instructions):
        editor = InstructionEditor(instructions)
        editor.rewrite(3, new_instruction)
        editor.remove(5)
        editor.insert_before(7, [extra_instruction])
        return editor.apply()
```

Rules every pass follows:

- A pass receives a list and **returns a new list**. The manager passes in a copy, so the caller's code is never changed.
- All edits go through `InstructionEditor` (or the helpers `rewrite_instruction`, `remove_instructions`,
  `insert_instructions`). Edit indices always refer to the **original** list, so one edit never shifts another.
- `apply()` checks the result: no duplicate labels, and every `goto`, `ifTrue` and `ifFalse` has its label.
  Removing a label that a jump still uses is rejected. Remove the jump and the label in the same edit.
- Instructions with side effects (`call`, `param`, `return`, stores to arrays and members, `new`) are never
  removed by dead code elimination even when their result looks unused.

## Control flow graph

`build_cfg(instructions)` returns a `ControlFlowGraph`.

- A **basic block** is a run of instructions with one way in and one way out. A new block starts at the first
  instruction, at every label, at every `func_begin`, and after every `goto`, `ifTrue`, `ifFalse`, `return` and `func_end`.
- **Edges:** `goto L` goes to the block of `L`. `ifTrue` and `ifFalse` go to both the target and the next block.
  A `return` goes to the block holding its function's `func_end`. Other blocks fall through to the next block.
  Control never falls from one function into the next, so each function has its own entry block (`cfg.entries`).
- Useful methods: `successors_of`, `predecessors_of`, `block_for_label`, `block_containing`, `reachable_blocks`,
  `unreachable_blocks`, `to_instructions` (flatten back to a list) and `format` (readable dump of blocks and edges).

## Pass manager

`PassManager(passes, max_iterations=10).run(instructions)` returns an `OptimizationResult` with the final
`instructions`, one `PassRecord` per pass per round (instruction count before and after, and whether it changed),
and the number of rounds. `result.summary()` prints the records for the before/after report.
If a pass returns invalid TAC, the manager raises `OptimizerError` naming that pass.

## Liveness and use-def analysis

`build_liveness(instructions)` (or `analyze_liveness(instructions)`) runs liveness fixed-point
analysis on the CFG. It reports variables live into and out of every basic block, plus live sets
before and after every instruction. `LivenessAnalysis` also accepts a CFG directly.

`build_use_def_chains(instructions)` (or `analyze_use_def(instructions)`) computes reaching
definitions across the CFG. The result provides `definitions` and `uses` by variable name,
`use_def` from a use instruction index to its reaching definition indices, `def_use` from a
definition index to instructions that use it, and block-entry/exit reaching-definition sets.

## Dead-code elimination

`DeadCodeEliminationPass` removes assignments whose result is not live after the instruction.
This includes unused temporaries and variables, plus assignments overwritten before their value
is read. Removal repeats until a fixed point so that an unused result in a now-deleted
expression chain is also eliminated.

Call instructions, parameters, returns, jumps and labels, memory stores, array allocation,
`new`, and other side-effecting operations are retained. Assignments to variables that remain
live after the instruction are also retained.
`find_dead_assignment_indices(instructions)` and
`find_dead_assignments(instructions)` report dead assignments without modifying the TAC.