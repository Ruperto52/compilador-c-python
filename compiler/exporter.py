"""
Exportador de Reportes de Compilación.
Permite guardar en un documento estructurado (HTML con AST gráfico SVG embebido,
o Markdown con SVG adjunto) todos los pasos realizados por el compilador:
  - Código fuente original
  - Paso 1: Análisis Léxico (Tabla de Tokens)
  - Paso 2: Análisis Sintáctico (AST Gráfico + Textual)
  - Paso 3: Análisis Semántico (Tabla de Símbolos + Bitácora)
  - Paso 4: Código Intermedio (TAC)
  - Paso 5: Optimización (TAC Optimizado + Transformaciones)
  - Paso 6: Código Objeto (MIPS32) y Ejecución en VM
"""

import os
from datetime import datetime
from html import escape
from compiler.frontend.ast_nodes import format_ast_text
from compiler.frontend.ast_visualizer import render_ast_svg
from compiler.pipeline import CompilationState


def export_report_html(state: CompilationState, filepath: str) -> None:
    """Genera un documento HTML autocontenido con todas las etapas y el AST gráfico."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    svg_ast = render_ast_svg(state.ast) if state.ast is not None else "<p><em>AST no generado.</em></p>"
    ast_txt = format_ast_text(state.ast) if state.ast is not None else "No generado."

    # Tokens
    tok_rows = "\n".join(
        f"<tr><td>{i}</td><td><code>{escape(t.type.name)}</code></td>"
        f"<td><code>{escape(t.lexeme)}</code></td><td>{t.line}</td><td>{t.column}</td></tr>"
        for i, t in enumerate(state.tokens, start=1)
    )

    # Símbolos
    sym_rows = ""
    if state.symbol_table is not None:
        sym_rows = "\n".join(
            f"<tr><td><code>{escape(s.name)}</code></td><td>{escape(s.sym_type)}</td>"
            f"<td>{escape(s.category)}</td><td>{escape(s.scope_name)}</td><td>{s.line}</td>"
            f"<td>{escape(', '.join(s.params) if s.params else ('const' if s.is_const else '-'))}</td></tr>"
            for s in state.symbol_table.all_symbols
        )

    # TAC Original y Optimizado
    tac_raw_rows = "\n".join(
        f"<tr><td>{i}</td><td><code>{escape(ins.op)}</code></td><td>{escape(ins.arg1 or '')}</td>"
        f"<td>{escape(ins.arg2 or '')}</td><td>{escape(ins.result or '')}</td>"
        f"<td><code>{escape(ins.format().strip())}</code></td></tr>"
        for i, ins in enumerate(state.tac_raw)
    )
    tac_opt_txt = "\n".join(f"{i:02d}: {ins.format()}" for i, ins in enumerate(state.tac_optimized))
    opt_logs_txt = "\n".join(state.opt_logs) if state.opt_logs else "Sin optimizaciones."
    sem_logs_txt = "\n".join(state.semantic_logs) if state.semantic_logs else "Sin registros."
    diag_txt = "\n".join(str(d) for d in state.diagnostics) if state.diagnostics else "Sin errores ni advertencias."

    vm_section = "No ejecutado."
    if state.vm_exit_code is not None:
        vm_section = f"{state.vm_output}\n[Código de retorno]: {state.vm_exit_code}\n[Variables]: {state.vm_env}"

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Reporte de Compilación C — Frontend y Backend</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 28px; color: #1e293b; background: #f8fafc; line-height: 1.5; }}
  h1 {{ color: #0f172a; border-bottom: 3px solid #2563eb; padding-bottom: 8px; }}
  h2 {{ color: #1e40af; margin-top: 28px; border-left: 4px solid #2563eb; padding-left: 10px; }}
  .meta {{ color: #475569; font-size: 0.92em; margin-bottom: 20px; }}
  pre {{ background: #0f172a; color: #e2e8f0; padding: 14px; border-radius: 6px; overflow-x: auto; font-size: 0.9em; }}
  table {{ border-collapse: collapse; width: 100%; margin: 12px 0; background: #ffffff; font-size: 0.9em; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 7px 10px; text-align: left; }}
  th {{ background: #1e293b; color: #f8fafc; }}
  tr:nth-child(even) {{ background: #f1f5f9; }}
  .ast-box {{ overflow-x: auto; border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px; background: #181825; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  @media print {{ body {{ margin: 12px; background: #fff; }} }}
</style>
</head>
<body>
  <h1>Reporte Paso a Paso del Compilador de Lenguaje C</h1>
  <div class="meta">Generado el {now} | Etapas completadas: {state.current_stage} / 6</div>

  <h2>0. Código Fuente Original</h2>
  <pre>{escape(state.source_code)}</pre>

  <h2>Diagnósticos</h2>
  <pre>{escape(diag_txt)}</pre>

  <h2>1. [Frontend] Análisis Léxico ({len(state.tokens)} tokens)</h2>
  <table>
    <thead><tr><th>#</th><th>Tipo</th><th>Lexema</th><th>Línea</th><th>Columna</th></tr></thead>
    <tbody>{tok_rows}</tbody>
  </table>

  <h2>2. [Frontend] Análisis Sintáctico — Árbol de Sintaxis Abstracta (AST Gráfico)</h2>
  <div class="ast-box">{svg_ast}</div>
  <h3>Representación Textual del AST</h3>
  <pre>{escape(ast_txt)}</pre>

  <h2>3. [Frontend] Análisis Semántico — Tabla de Símbolos</h2>
  <table>
    <thead><tr><th>Identificador</th><th>Tipo</th><th>Categoría</th><th>Ámbito</th><th>Línea</th><th>Detalles</th></tr></thead>
    <tbody>{sym_rows}</tbody>
  </table>
  <pre>{escape(sem_logs_txt)}</pre>

  <h2>4. [Backend] Código Intermedio (TAC - Cuádruplos)</h2>
  <table>
    <thead><tr><th>#</th><th>Op</th><th>Arg1</th><th>Arg2</th><th>Resultado</th><th>TAC</th></tr></thead>
    <tbody>{tac_raw_rows}</tbody>
  </table>

  <h2>5. [Backend] Optimización de Código Intermedio</h2>
  <div class="grid-2">
    <div><h3>TAC Optimizado ({len(state.tac_optimized)} instr.)</h3><pre>{escape(tac_opt_txt)}</pre></div>
    <div><h3>Registro de Optimizaciones</h3><pre>{escape(opt_logs_txt)}</pre></div>
  </div>

  <h2>6. [Backend] Código Objeto (Ensamblador MIPS32) y Ejecución VM</h2>
  <pre>{escape(state.assembly_code or 'No generado.')}</pre>
  <h3>Salida de la Máquina Virtual</h3>
  <pre>{escape(vm_section)}</pre>
</body>
</html>
"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)


def export_report_markdown(state: CompilationState, filepath: str) -> str:
    """
    Genera un documento Markdown con todas las etapas y guarda el AST gráfico
    como archivo SVG adjunto junto al documento. Retorna la ruta del SVG creado.
    """
    base, _ = os.path.splitext(filepath)
    svg_path = f"{base}_ast.svg"
    svg_name = os.path.basename(svg_path)

    if state.ast is not None:
        with open(svg_path, "w", encoding="utf-8") as sf:
            sf.write(render_ast_svg(state.ast))

    lines = [
        "# Reporte Paso a Paso del Compilador de Lenguaje C",
        "",
        f"- **Fecha:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **Etapas completadas:** {state.current_stage} / 6",
        "",
        "## 0. Código Fuente Original",
        "```c",
        state.source_code.rstrip(),
        "```",
        "",
        "## 1. [Frontend] Análisis Léxico",
        "| # | Tipo de Token | Lexema | Línea | Columna |",
        "|---|---|---|---|---|",
    ]
    for i, t in enumerate(state.tokens, start=1):
        lines.append(f"| {i} | `{t.type.name}` | `{t.lexeme}` | {t.line} | {t.column} |")

    lines.extend([
        "",
        "## 2. [Frontend] Análisis Sintáctico (AST Gráfico)",
        f"![AST Gráfico]({svg_name})" if state.ast else "_AST no generado._",
        "",
        "```text",
        format_ast_text(state.ast) if state.ast else "No generado.",
        "```",
        "",
        "## 3. [Frontend] Análisis Semántico (Tabla de Símbolos)",
        "| Identificador | Tipo | Categoría | Ámbito | Línea |",
        "|---|---|---|---|---|",
    ])
    if state.symbol_table:
        for s in state.symbol_table.all_symbols:
            lines.append(f"| `{s.name}` | {s.sym_type} | {s.category} | {s.scope_name} | {s.line} |")

    lines.extend([
        "",
        "## 4. [Backend] Código Intermedio (TAC Original)",
        "```text",
        "\n".join(f"{i:02d}: {ins.format()}" for i, ins in enumerate(state.tac_raw)) or "No generado.",
        "```",
        "",
        "## 5. [Backend] Optimización de Código Intermedio",
        "### TAC Optimizado",
        "```text",
        "\n".join(f"{i:02d}: {ins.format()}" for i, ins in enumerate(state.tac_optimized)) or "No generado.",
        "```",
        "### Registro de Transformaciones",
        "```text",
        "\n".join(state.opt_logs) or "Sin transformaciones.",
        "```",
        "",
        "## 6. [Backend] Código Objeto (MIPS32)",
        "```asm",
        state.assembly_code or "# No generado.",
        "```",
    ])

    if state.vm_exit_code is not None:
        lines.extend([
            "",
            "### Salida de Máquina Virtual",
            "```text",
            f"{state.vm_output}\nExit code: {state.vm_exit_code}",
            "```",
        ])

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return svg_path
