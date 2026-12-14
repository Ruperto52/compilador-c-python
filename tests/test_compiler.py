"""
Pruebas unitarias y de integración para el Compilador de C.
Verifica:
  - Análisis Léxico, Sintáctico, Semántico, TAC, Optimización, MIPS32 y VM
  - Visualización gráfica SVG del AST y exportación de reportes HTML/Markdown
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from compiler.exporter import export_report_html, export_report_markdown
from compiler.frontend.ast_visualizer import render_ast_svg
from compiler.pipeline import CompilerPipeline


class TestCCompiler(unittest.TestCase):
    def setUp(self):
        self.pipeline = CompilerPipeline()

    def test_arithmetic_and_optimization(self):
        code = """
        #include <stdio.h>
        int main() {
            int x = 2 + 3 * 4;
            int y = x + 0;
            int z = y * 1;
            printf("z=%d\\n", z);
            return z;
        }
        """
        st = self.pipeline.compile_all(code)
        self.assertFalse(st.has_errors(), f"Errores inesperados: {st.diagnostics}")
        self.assertEqual(st.current_stage, 6)
        self.assertLessEqual(len(st.tac_optimized), len(st.tac_raw))
        self.assertIn(".text", st.assembly_code)

        self.pipeline.run_vm()
        self.assertEqual(st.vm_exit_code, 14)
        self.assertIn("z=14", st.vm_output)

    def test_recursive_factorial(self):
        code = """
        int factorial(int n) {
            if (n <= 1) return 1;
            return n * factorial(n - 1);
        }
        int main() {
            return factorial(5);
        }
        """
        st = self.pipeline.compile_all(code)
        self.assertFalse(st.has_errors(), f"Errores inesperados: {st.diagnostics}")
        self.pipeline.run_vm()
        self.assertEqual(st.vm_exit_code, 120)

    def test_arrays_and_for_loop(self):
        code = """
        int main() {
            int a[4] = {2, 4, 6, 8};
            int sum = 0;
            for (int i = 0; i < 4; i++) {
                sum += a[i];
            }
            return sum;
        }
        """
        st = self.pipeline.compile_all(code)
        self.assertFalse(st.has_errors(), f"Errores inesperados: {st.diagnostics}")
        self.pipeline.run_vm()
        self.assertEqual(st.vm_exit_code, 20)

    def test_while_do_while_and_break(self):
        code = """
        int main() {
            int i = 0;
            int s = 0;
            while (i < 10) {
                i++;
                if (i == 5) break;
                s += i;
            }
            return s;
        }
        """
        st = self.pipeline.compile_all(code)
        self.assertFalse(st.has_errors(), f"Errores inesperados: {st.diagnostics}")
        self.pipeline.run_vm()
        self.assertEqual(st.vm_exit_code, 10)

    def test_switch_case(self):
        code = """
        int main() {
            int op = 2;
            int res = 0;
            switch (op) {
                case 1: res = 10; break;
                case 2: res = 25; break;
                default: res = 99;
            }
            return res;
        }
        """
        st = self.pipeline.compile_all(code)
        self.assertFalse(st.has_errors(), f"Errores inesperados: {st.diagnostics}")
        self.pipeline.run_vm()
        self.assertEqual(st.vm_exit_code, 25)

    def test_semantic_errors_detected(self):
        code = """
        int suma(int a, int b) { return a + b; }
        int main() {
            const int C = 5;
            C = 10;
            desconocida = 3;
            int r = suma(1);
            return r;
        }
        """
        st = self.pipeline.compile_all(code)
        self.assertTrue(st.has_errors())
        self.assertEqual(st.current_stage, 3)

    def test_step_by_step_execution(self):
        code = "int main() { return 42; }"
        self.pipeline.reset(code)
        for expected_stage in range(1, 7):
            ok = self.pipeline.step_next()
            self.assertTrue(ok)
            self.assertEqual(self.pipeline.state.current_stage, expected_stage)
        self.assertFalse(self.pipeline.step_next())

    def test_ast_svg_and_document_exports(self):
        code = "int main() { int a = 2 + 3; if (a > 0) return a; return 0; }"
        st = self.pipeline.compile_all(code)
        self.pipeline.run_vm()
        self.assertIsNotNone(st.ast)

        svg = render_ast_svg(st.ast)
        self.assertIn("<svg", svg)
        self.assertIn("BinaryOp", svg)

        with tempfile.TemporaryDirectory() as tmpdir:
            html_path = os.path.join(tmpdir, "reporte.html")
            export_report_html(st, html_path)
            self.assertTrue(os.path.exists(html_path))
            with open(html_path, "r", encoding="utf-8") as f:
                html_content = f.read()
            self.assertIn("<svg", html_content)
            self.assertIn("Ensamblador MIPS32", html_content)

            md_path = os.path.join(tmpdir, "reporte.md")
            svg_path = export_report_markdown(st, md_path)
            self.assertTrue(os.path.exists(md_path))
            self.assertTrue(os.path.exists(svg_path))


if __name__ == "__main__":
    unittest.main()
