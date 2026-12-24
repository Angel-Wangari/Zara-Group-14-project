"""Lightweight target-assembly verifier and instruction trace for Zara."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, List, Set

_LABEL_DEF_RE = re.compile(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*:")
_BRANCH_OPS = {"beq", "bne", "blt", "ble", "bgt", "bge", "beqz", "bnez", "j", "jal"}
_MEM_OPS = {"lw", "sw", "lb", "sb", "la", "li"}
_ARITH_OPS = {"add", "addi", "sub", "mul", "div", "slt", "seq", "sne", "sgt", "move"}


@dataclass
class VerificationResult:
    """Summary returned by :func:`verify_assembly`."""

    defined_labels: Set[str] = field(default_factory=set)
    referenced_labels: Set[str] = field(default_factory=set)
    undefined_labels: List[str] = field(default_factory=list)
    instruction_count: int = 0
    branch_count: int = 0
    call_count: int = 0
    memory_op_count: int = 0
    arithmetic_count: int = 0
    has_data_section: bool = False
    has_text_section: bool = False
    warnings: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.undefined_labels) == 0

    def format_report(self) -> str:
        status = "PASS" if self.ok else "FAIL"
        lines = [
            f"Assembly Verification : {status}",
            f"Sections              : .data={'yes' if self.has_data_section else 'no'}, "
            f".text={'yes' if self.has_text_section else 'no'}",
            f"Instructions          : {self.instruction_count} "
            f"(arith={self.arithmetic_count}, mem={self.memory_op_count}, "
            f"branch={self.branch_count}, calls={self.call_count})",
            f"Labels defined        : {len(self.defined_labels)}",
            f"Undefined labels      : {len(self.undefined_labels)}",
        ]
        if self.undefined_labels:
            lines.append("  Missing: " + ", ".join(self.undefined_labels))
        for warning in self.warnings:
            lines.append(f"  Warning: {warning}")
        return "\n".join(lines)


def _strip_comment(line: str) -> str:
    return line.split("#", 1)[0].strip()


def _extract_target_label(op: str, operands: List[str]) -> str | None:
    if not operands:
        return None
    if op in {"j", "jal"}:
        return operands[0].strip()
    if op in {"beq", "bne", "blt", "ble", "bgt", "bge"} and len(operands) >= 3:
        return operands[2].strip()
    if op in {"beqz", "bnez"} and len(operands) >= 2:
        return operands[1].strip()
    return None


def verify_assembly(asm_lines: str | Iterable[str]) -> VerificationResult:
    """Verify generated Zara assembly has no undefined labels and tally ops."""
    lines = asm_lines.splitlines() if isinstance(asm_lines, str) else list(asm_lines)
    result = VerificationResult()
    in_text = True

    for raw in lines:
        line = _strip_comment(raw)
        if not line:
            continue
        if line.startswith(".data"):
            result.has_data_section = True
            in_text = False
            continue
        if line.startswith(".text"):
            result.has_text_section = True
            in_text = True
            continue
        if line.startswith("."):
            continue

        label_match = _LABEL_DEF_RE.match(line)
        if label_match:
            label = label_match.group(1)
            if label in result.defined_labels:
                result.warnings.append(f"Duplicate label: {label}")
            result.defined_labels.add(label)
            remainder = line[label_match.end():].strip()
            if not remainder or remainder.startswith("."):
                continue
            line = remainder

        if not in_text:
            continue

        parts = line.split(None, 1)
        op = parts[0].lower()
        operands = [o.strip() for o in parts[1].split(",")] if len(parts) > 1 else []

        result.instruction_count += 1
        if op in _ARITH_OPS:
            result.arithmetic_count += 1
        if op in _MEM_OPS:
            result.memory_op_count += 1
        if op in _BRANCH_OPS:
            result.branch_count += 1
            if op == "jal":
                result.call_count += 1
            target = _extract_target_label(op, operands)
            if target and not target.startswith("$") and not target.lstrip("-").isdigit():
                result.referenced_labels.add(target)

    result.undefined_labels = sorted(result.referenced_labels - result.defined_labels)
    return result


def format_instruction_trace(asm_text: str, max_lines: int = 40) -> str:
    """Return a numbered trace of the emitted target instructions."""
    lines = [
        f"{idx:>4}: {raw}"
        for idx, raw in enumerate(asm_text.splitlines(), start=1)
        if raw.strip()
    ]
    if len(lines) > max_lines:
        shown = lines[:max_lines]
        shown.append(f" ... ({len(lines) - max_lines} more line(s))")
        return "\n".join(shown)
    return "\n".join(lines)
