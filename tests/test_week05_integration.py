import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
MAIN_PY = ROOT_DIR / "src" / "main.py"


def run_compiler(sample_rel_path: str, *extra_args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(MAIN_PY), str(ROOT_DIR / sample_rel_path), *extra_args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestWeek05SemanticIntegration(unittest.TestCase):
    def test_direct_cli_runs_full_pipeline_and_prints_requested_outputs(self):
        with tempfile.TemporaryDirectory() as output_dir:
            asm_path = Path(output_dir) / "program.asm"
            result = run_compiler(
                "samples/valid/week05_semantic_core.zara",
                "--tokens",
                "--print-assembly",
                "--output-asm",
                str(asm_path),
            )
            self.assertTrue(asm_path.is_file())
            asm_text = asm_path.read_text(encoding="utf-8")
            self.assertIn("add:", asm_text)
            self.assertIn("jal add", asm_text)

        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertIn("TOKEN TYPE", result.stdout)
        self.assertIn("Syntax analysis (AST):", result.stdout)
        self.assertIn("Three-Address Code (Unoptimized TAC):", result.stdout)
        self.assertIn("Three-Address Code (Optimized TAC):", result.stdout)
        self.assertIn("Generated Assembly:", result.stdout)
        self.assertIn("Compilation succeeded: 0 error(s).", result.stdout)

    def test_valid_semantic_core_has_zero_errors(self):
        result = run_compiler("samples/valid/week05_semantic_core.zara")
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertIn("Semantic analysis completed (0 errors).", result.stdout)
        self.assertIn("Syntax-directed translation:", result.stdout)
        self.assertIn("t1 = a - b", result.stdout)
        self.assertIn("Syntax-directed translation completed.", result.stdout)

    def test_valid_semantic_collections_oop_has_zero_errors(self):
        result = run_compiler(
            "samples/valid/week05_semantic_collections_oop.zara", "--no-codegen"
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertIn("Semantic analysis completed (0 errors).", result.stdout)
        self.assertIn("Compilation succeeded: 0 error(s).", result.stdout)

    def test_unsupported_codegen_reports_clean_error_summary(self):
        result = run_compiler("samples/valid/week05_semantic_collections_oop.zara")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Code generation error:", result.stdout)
        self.assertIn("Compilation failed: 1 error(s).", result.stdout)
        self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_translation_trace_reports_nested_loop_attributes(self):
        result = run_compiler(
            "samples/valid/nested_loops.zara", "--translation-trace"
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertIn("Translation trace (post-order synthesized attributes):", result.stdout)
        self.assertIn("ForStmt: place=None, code=", result.stdout)
        self.assertIn("DoWhileStmt: place=None, code=", result.stdout)
        self.assertIn("Syntax-directed translation completed.", result.stdout)

    def test_invalid_samples_report_expected_semantic_errors(self):
        cases = [
            (
                "samples/invalid/week05_type_mismatch.zara",
                "semantic error [TypeMismatchError] at line 2, column 13: "
                "Type mismatch in initializer for 'x': expected integer, got string",
            ),
            (
                "samples/invalid/week05_undeclared_variable.zara",
                "semantic error [UndeclaredSymbolError] at line 2, column 13: "
                "Undeclared symbol 'missingVar'",
            ),
            (
                "samples/invalid/week05_duplicate_declaration.zara",
                "semantic error [RedeclarationError] at line 3, column 9: "
                "Redeclaration of symbol 'x' (previously declared at line 2)",
            ),
            (
                "samples/invalid/week05_wrong_arg_count.zara",
                "semantic error [FunctionValidationError] at line 6, column 16: "
                "Function 'add' expects 2 argument(s), got 1",
            ),
            (
                "samples/invalid/week05_wrong_arg_type.zara",
                "semantic error [TypeMismatchError] at line 6, column 16: "
                "Type mismatch in argument 2 to 'add': expected integer, got string",
            ),
            (
                "samples/invalid/week05_invalid_array_index.zara",
                "semantic error [TypeMismatchError] at line 3, column 12: "
                "Type mismatch in index: expected integer, got string",
            ),
            (
                "samples/invalid/week05_stack_violation.zara",
                "semantic error [TypeMismatchError] at line 3, column 18: "
                "Type mismatch in indexing: expected array, got stack",
            ),
        ]

        for sample_path, expected_error in cases:
            with self.subTest(sample=sample_path):
                result = run_compiler(sample_path)
                self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
                self.assertIn("Semantic errors:", result.stdout)
                self.assertIn(expected_error, result.stdout)
                self.assertIn("Compilation failed:", result.stdout)
                self.assertNotIn("Syntax-directed translation:", result.stdout)


if __name__ == "__main__":
    unittest.main()
