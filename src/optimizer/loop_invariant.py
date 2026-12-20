
"""Loop-Invariant Code Motion."""

from dataclasses import replace

from src.ir.tac_generator import TACInstruction, TACOperand, TACOp, OperandKind
from src.optimizer.cfg import build_cfg
from src.optimizer.pass_manager import OptimizationPass
from src.optimizer.rewriter import InstructionEditor, jump_target


SAFE_OPS = {
    TACOp.ASSIGN, TACOp.ADD, TACOp.SUB, TACOp.MUL,
    TACOp.EQ, TACOp.NE, TACOp.LT, TACOp.LE,
    TACOp.GT, TACOp.GE, TACOp.AND, TACOp.OR,
    TACOp.NEG, TACOp.NOT,
}


def name(operand):
    if operand and operand.kind in (OperandKind.VAR, OperandKind.TEMP):
        return operand.kind, str(operand.value)
    return None


class LoopInvariantCodeMotionPass(OptimizationPass):
    name = "loop_invariant_code_motion"

    def run(self, instructions):
        instructions = list(instructions)

        while True:
            cfg = build_cfg(instructions)
            reachable = {b.id for b in cfg.reachable_blocks()}
            dom = {b: ({b} if b in cfg.entries else set(reachable))
                   for b in reachable}

            changed = True
            while changed:
                changed = False
                for b in reachable - set(cfg.entries):
                    preds = [p for p in cfg.blocks[b].predecessors
                             if p in reachable]
                    common = set.intersection(*(dom[p] for p in preds)) if preds else set()
                    updated = common | {b}
                    if updated != dom[b]:
                        dom[b] = updated
                        changed = True

            loops = {}
            for tail in cfg.reachable_blocks():
                for header in tail.successors:
                    if header not in dom[tail.id]:
                        continue
                    body = loops.setdefault(header, {header})
                    stack = [tail.id]
                    body.add(tail.id)
                    while stack:
                        current = stack.pop()
                        for pred in cfg.blocks[current].predecessors:
                            if pred not in body:
                                body.add(pred)
                                if pred != header:
                                    stack.append(pred)

            moved = False
            for header_id, body in sorted(loops.items(), key=lambda x: len(x[1])):
                header = cfg.blocks[header_id]
                outside = [p for p in header.predecessors if p not in body]

                if not header.label or not outside:
                    continue

                definitions, uses = {}, {}
                for block in cfg.blocks:
                    for offset, instr in enumerate(block.instructions):
                        index = block.start + offset
                        result = name(instr.result)
                        if result:
                            definitions.setdefault(result, []).append(index)
                        for operand in (instr.arg1, instr.arg2):
                            key = name(operand)
                            if key:
                                uses.setdefault(key, []).append(index)

                loop_instructions = [
                    (block.start + offset, instr)
                    for bid in body
                    for block in [cfg.blocks[bid]]
                    for offset, instr in enumerate(block.instructions)
                ]

                # Calls and memory writes can change values indirectly.
                if any(i.op in (TACOp.CALL, TACOp.STORE_INDEX,
                                TACOp.STORE_MEMBER)
                       for _, i in loop_instructions):
                    continue

                modified = {
                    name(i.result)
                    for _, i in loop_instructions
                    if name(i.result) and name(i.result)[0] == OperandKind.VAR
                }

                def dominates_instruction(definition, use):
                    db = cfg.block_containing(definition)
                    ub = cfg.block_containing(use)
                    return (db is not None and ub is not None and
                            ((db.id == ub.id and definition < use) or
                             db.id in dom.get(ub.id, set())))

                candidates = []
                for index, instr in loop_instructions:
                    result = name(instr.result)
                    if (instr.op not in SAFE_OPS or not result or
                            result[0] != OperandKind.TEMP or
                            definitions.get(result) != [index]):
                        continue

                    result_uses = uses.get(result, [])
                    if not result_uses or any(
                        cfg.block_containing(u) is None or
                        cfg.block_containing(u).id not in body or
                        not dominates_instruction(index, u)
                        for u in result_uses
                    ):
                        continue

                    candidates.append((index, instr, result))

                invariant = set()
                selected = []

                progress = True
                while progress:
                    progress = False
                    for index, instr, result in candidates:
                        if result in invariant:
                            continue

                        safe = True
                        for operand in (instr.arg1, instr.arg2):
                            key = name(operand)
                            if key is None:
                                if operand is not None and operand.kind != OperandKind.CONST:
                                    safe = False
                                continue

                            if key in modified:
                                safe = False
                                break

                            if key in invariant:
                                continue

                            defs = definitions.get(key, [])
                            if key[0] == OperandKind.TEMP and not defs:
                                safe = False
                                break

                            if any(cfg.block_containing(d).id in body
                                   for d in defs):
                                safe = False
                                break

                            if defs and not any(
                                cfg.block_containing(d).id in dom.get(header_id, set())
                                for d in defs
                            ):
                                safe = False
                                break

                        if safe:
                            invariant.add(result)
                            selected.append(index)
                            progress = True

                if not selected:
                    continue

                labels = {
                    str(i.result.value) for i in instructions
                    if i.op == TACOp.LABEL and i.result
                }
                number = 0
                while f"LICM_PREHEADER_{number}" in labels:
                    number += 1

                preheader = TACOperand(
                    OperandKind.LABEL, f"LICM_PREHEADER_{number}"
                )
                target = TACOperand(OperandKind.LABEL, header.label)

                editor = InstructionEditor(instructions)
                editor.insert_before(header.start, [
                    TACInstruction(TACOp.LABEL, result=preheader),
                    *(instructions[i] for i in selected),
                    TACInstruction(TACOp.GOTO, result=target),
                ])

                for pred in outside:
                    block = cfg.blocks[pred]
                    last_index = block.end - 1
                    if jump_target(instructions[last_index]) == header.label:
                        editor.rewrite(
                            last_index,
                            replace(instructions[last_index], result=preheader),
                        )

                editor.remove(*selected)
                instructions = editor.apply()
                moved = True
                break

            if not moved:
                return instructions


LoopInvariantPass = LoopInvariantCodeMotionPass
