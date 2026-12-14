"""
Punto de entrada principal del Compilador de C.
  - Modo gráfico (por defecto): python main.py
  - Modo consola (CLI):         python main.py --cli <archivo.c> [--run] [--export reporte.html]
"""

import argparse
import sys
from compiler.exporter import export_report_html, export_report_markdown
from compiler.frontend.ast_nodes import format_ast_text
from compiler.pipeline import CompilerPipeline


def run_cli(filepath: str, execute_vm: bool = False, export_path: str = "") -> int:
    with open(filepath, "r", encoding="utf-8") as f:
        source = f.read()

    pipeline = CompilerPipeline()
    state = pipeline.compile_all(source)

    print("=" * 60)
    print(f"COMPILANDO: {filepath}")
    print("=" * 60)
    print(f"[1. Léxico]     Tokens: {len(state.tokens)}")
    if state.ast:
        print(f"[2. Sintáctico] AST:\n{format_ast_text(state.ast)}")
    if state.symbol_table:
        print(f"[3. Semántico]  Símbolos: {len(state.symbol_table.all_symbols)}")
    print(f"[4. TAC Raw]    Instrucciones: {len(state.tac_raw)}")
    print(f"[5. TAC Opt]    Instrucciones: {len(state.tac_optimized)}")
    for log in state.opt_logs:
        print(f"    {log}")
    print(f"[6. MIPS32]     Líneas ensamblador: {len(state.assembly_code.splitlines())}")

    if state.diagnostics:
        print("\n--- Diagnósticos ---")
        for d in state.diagnostics:
            print(f"  {d}")

    if execute_vm and not state.has_errors():
        pipeline.run_vm()
        print("\n--- Salida VM ---")
        print(state.vm_output, end="")
        print(f"[VM Exit Code]: {state.vm_exit_code}")

    if export_path:
        if export_path.lower().endswith(".md"):
            svg = export_report_markdown(state, export_path)
            print(f"\n[Exportado] Reporte Markdown: {export_path} (AST SVG: {svg})")
        else:
            export_report_html(state, export_path)
            print(f"\n[Exportado] Reporte HTML con AST Gráfico: {export_path}")

    return 1 if state.has_errors() else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Compilador Modular de Lenguaje C en Python")
    parser.add_argument("--cli", metavar="ARCHIVO_C", help="Ejecutar en modo consola sobre un archivo .c")
    parser.add_argument("--run", action="store_true", help="Ejecutar el código compilado en la Máquina Virtual TAC")
    parser.add_argument("--export", metavar="REPORTE", default="", help="Guardar reporte paso a paso (.html o .md)")
    args = parser.parse_args()

    if args.cli:
        sys.exit(run_cli(args.cli, execute_vm=args.run, export_path=args.export))
    else:
        from gui.app import launch_gui
        launch_gui()


if __name__ == "__main__":
    main()
