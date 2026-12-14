"""
Interfaz Gráfica de Usuario (GUI) del Compilador de C en Python (Tkinter/ttk).
Muestra de manera visual, modular y paso a paso las etapas del:
  - Frontend: Análisis Léxico, Análisis Sintáctico (AST Gráfico) y Análisis Semántico.
  - Backend: Código Intermedio (TAC), Optimización, Código Objeto (MIPS32) y VM.
Permite ingresar código manualmente o desde archivo, visualizar el AST gráficamente
y exportar todos los pasos (incluido el AST gráfico) a un documento HTML o Markdown.
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List

from compiler.exporter import export_report_html, export_report_markdown
from compiler.frontend.ast_nodes import ASTNode, format_ast_text
from compiler.frontend.ast_visualizer import CATEGORY_COLORS, compute_ast_layout, render_ast_svg
from compiler.pipeline import CompilerPipeline, STAGES


EXAMPLE_PROGRAMS: Dict[str, str] = {
    "01_basico_aritmetica.c": """#include <stdio.h>
#define PI 3

int main() {
    int a = 10;
    int b = 5;
    int suma = a + b * 2;
    int constante = 4 + 6 * 2; // Oportunidad de optimización

    if (suma > 15) {
        printf("Suma mayor a 15: %d\\n", suma);
    } else {
        printf("Suma menor o igual a 15: %d\\n", suma);
    }

    printf("Constante plegada: %d, PI=%d\\n", constante, PI);
    return 0;
}
""",
    "02_factorial_recursivo.c": """#include <stdio.h>

int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

int main() {
    int num = 5;
    int res = factorial(num);
    printf("Factorial de %d = %d\\n", num, res);
    return res;
}
""",
    "03_arreglos_y_ciclos.c": """#include <stdio.h>

int main() {
    int nums[5] = {10, 20, 30, 40, 50};
    int total = 0;

    for (int i = 0; i < 5; i++) {
        total += nums[i];
    }

    int j = 0;
    while (j < 3) {
        printf("nums[%d] = %d\\n", j, nums[j]);
        j++;
    }

    printf("Total acumulado: %d\\n", total);
    return 0;
}
""",
    "04_optimizacion.c": """#include <stdio.h>

int main() {
    int x = 2 + 3 * 4;     // Constant Folding -> 14
    int y = x + 0;         // Simplificación algebraica -> x
    int z = y * 1;         // Simplificación algebraica -> y
    int muerto = 99 * 0;   // Eliminación de código muerto

    printf("Resultado optimizado z = %d\\n", z);
    return 0;
}
""",
    "05_errores_semanticos.c": """#include <stdio.h>

int sumar(int a, int b) {
    return a + b;
}

int main() {
    const int MAX = 100;
    MAX = 200;               // Error: modificar constante
    x = 10;                  // Error: variable no declarada
    int r = sumar(5);        // Error: aridad incorrecta
    return 0;
}
""",
}


class LineNumberCanvas(tk.Canvas):
    """Barra lateral de números de línea sincronizada con el editor."""

    def __init__(self, master, text_widget: tk.Text, font_size: int = 13, **kwargs):
        super().__init__(master, **kwargs)
        self.text_widget = text_widget
        self.font_size = font_size

    def redraw(self, *_args) -> None:
        self.delete("all")
        i = self.text_widget.index("@0,0")
        while True:
            dline = self.text_widget.dlineinfo(i)
            if dline is None:
                break
            y = dline[1]
            linenum = str(i).split(".")[0]
            self.create_text(40, y, anchor="ne", text=linenum, fill="#858585", font=("Consolas", max(9, self.font_size - 1)))
            i = self.text_widget.index(f"{i}+1line")


class CompilerGUI(tk.Tk):
    """Ventana principal del Compilador de C."""

    def __init__(self):
        super().__init__()
        self.title("Compilador de Lenguaje C — Frontend & Backend Paso a Paso")
        self.geometry("1400x880")
        self.minsize(1100, 700)
        self.configure(bg="#1e1e2e")

        self.pipeline = CompilerPipeline()
        self.stage_labels: List[tk.Label] = []
        self._ast_zoom: float = 1.0
        self._code_font_size: int = 13
        self._ui_font_delta: int = 0
        self._style = ttk.Style(self)

        self._configure_styles()
        self._build_toolbar()
        self._build_stepper()
        self._build_main_panes()
        self._build_console()

        self._load_example("01_basico_aritmetica.c")

    def _configure_styles(self) -> None:
        style = self._style
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("TFrame", background="#1e1e2e")
        style.configure("TNotebook", background="#1e1e2e", borderwidth=0)
        style.configure("TNotebook.Tab", background="#313244", foreground="#cdd6f4", padding=[10, 5], font=("Segoe UI", 9, "bold"))
        style.map("TNotebook.Tab", background=[("selected", "#45475a")], foreground=[("selected", "#89b4fa")])
        style.configure("Treeview", background="#181825", foreground="#cdd6f4", fieldbackground="#181825", rowheight=24, font=("Consolas", 9))
        style.configure("Treeview.Heading", background="#313244", foreground="#89b4fa", font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#45475a")])

    def _build_toolbar(self) -> None:
        bar = tk.Frame(self, bg="#181825", pady=6, padx=10)
        bar.pack(fill=tk.X)

        btn_cfg = {"bg": "#313244", "fg": "#cdd6f4", "relief": tk.FLAT, "padx": 9, "pady": 4, "font": ("Segoe UI", 9, "bold"), "cursor": "hand2"}

        tk.Button(bar, text="📝 Nuevo", command=self._new_empty, **btn_cfg).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="📂 Abrir .c", command=self._open_file, **btn_cfg).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="💾 Guardar .c", command=self._save_file, **btn_cfg).pack(side=tk.LEFT, padx=2)

        tk.Label(bar, text="Ejemplo:", bg="#181825", fg="#a6adc8", font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(10, 4))
        self.example_var = tk.StringVar(value="01_basico_aritmetica.c")
        ex_menu = ttk.OptionMenu(bar, self.example_var, "01_basico_aritmetica.c", *EXAMPLE_PROGRAMS.keys(), command=self._load_example)
        ex_menu.pack(side=tk.LEFT, padx=2)

        tk.Button(bar, text="▶ Compilar Todo", command=self._compile_all, bg="#a6e3a1", fg="#11111b", relief=tk.FLAT, padx=11, pady=4, font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side=tk.LEFT, padx=(14, 3))
        tk.Button(bar, text="⏭ Paso Siguiente", command=self._step_next, bg="#89b4fa", fg="#11111b", relief=tk.FLAT, padx=11, pady=4, font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side=tk.LEFT, padx=3)
        tk.Button(bar, text="↺ Reiniciar", command=self._reset_pipeline, **btn_cfg).pack(side=tk.LEFT, padx=3)

        tk.Button(bar, text="⚡ Ejecutar en VM", command=self._run_vm, bg="#f9e2af", fg="#11111b", relief=tk.FLAT, padx=11, pady=4, font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side=tk.RIGHT, padx=3)
        tk.Button(bar, text="📄 Guardar Reporte (Todos los Pasos)", command=self._save_report, bg="#cba6f7", fg="#11111b", relief=tk.FLAT, padx=11, pady=4, font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side=tk.RIGHT, padx=4)

        # Control independiente de tamaño de letra para el resto de la interfaz
        tk.Button(bar, text="A+", command=lambda: self._change_ui_font(1), **btn_cfg).pack(side=tk.RIGHT, padx=(2, 6))
        self.ui_font_lbl = tk.Label(bar, text="100%", bg="#181825", fg="#f9e2af", font=("Consolas", 9, "bold"))
        self.ui_font_lbl.pack(side=tk.RIGHT, padx=2)
        tk.Button(bar, text="A-", command=lambda: self._change_ui_font(-1), **btn_cfg).pack(side=tk.RIGHT, padx=2)
        tk.Label(bar, text="Interfaz:", bg="#181825", fg="#a6adc8", font=("Segoe UI", 9)).pack(side=tk.RIGHT, padx=(8, 2))

    def _build_stepper(self) -> None:
        stepper = tk.Frame(self, bg="#11111b", pady=6, padx=10)
        stepper.pack(fill=tk.X)

        fe_frame = tk.LabelFrame(stepper, text=" FRONTEND (Análisis) ", bg="#11111b", fg="#89b4fa", font=("Segoe UI", 8, "bold"), bd=1, relief=tk.GROOVE)
        fe_frame.pack(side=tk.LEFT, padx=(0, 12), fill=tk.X, expand=True)

        be_frame = tk.LabelFrame(stepper, text=" BACKEND (Síntesis) ", bg="#11111b", fg="#a6e3a1", font=("Segoe UI", 8, "bold"), bd=1, relief=tk.GROOVE)
        be_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.stage_labels = []
        short_names = [
            "1. Léxico",
            "2. Sintáctico (AST)",
            "3. Semántico",
            "4. Cód. Intermedio",
            "5. Optimización",
            "6. Cód. Objeto",
        ]
        for idx, name in enumerate(short_names):
            parent = fe_frame if idx < 3 else be_frame
            lbl = tk.Label(
                parent,
                text=name,
                bg="#313244",
                fg="#a6adc8",
                padx=10,
                pady=4,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
            )
            lbl.pack(side=tk.LEFT, padx=4, pady=4, expand=True, fill=tk.X)
            lbl.bind("<Button-1>", lambda _e, tab_idx=idx + 1: self.notebook.select(tab_idx))
            self.stage_labels.append(lbl)

    def _build_main_panes(self) -> None:
        paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, bg="#1e1e2e", sashwidth=5, bd=0)
        paned.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        # Panel Izquierdo: Editor de código C
        left = tk.Frame(paned, bg="#181825")
        paned.add(left, width=460)

        hdr = tk.Frame(left, bg="#181825")
        hdr.pack(fill=tk.X, padx=6, pady=4)
        self.editor_title_lbl = tk.Label(hdr, text="Código Fuente C", bg="#181825", fg="#89b4fa", font=("Segoe UI", 10, "bold"))
        self.editor_title_lbl.pack(side=tk.LEFT)

        code_btn_cfg = {"bg": "#313244", "fg": "#cdd6f4", "relief": tk.FLAT, "padx": 6, "pady": 1, "font": ("Segoe UI", 8, "bold"), "cursor": "hand2"}
        self.cursor_lbl = tk.Label(hdr, text="Línea 1, Col 1", bg="#181825", fg="#a6adc8", font=("Consolas", 9))
        self.cursor_lbl.pack(side=tk.RIGHT, padx=(8, 0))
        tk.Button(hdr, text="A+", command=lambda: self._change_code_font(1), **code_btn_cfg).pack(side=tk.RIGHT, padx=2)
        self.code_font_lbl = tk.Label(hdr, text=f"{self._code_font_size}pt", bg="#181825", fg="#a6e3a1", font=("Consolas", 9, "bold"))
        self.code_font_lbl.pack(side=tk.RIGHT, padx=2)
        tk.Button(hdr, text="A-", command=lambda: self._change_code_font(-1), **code_btn_cfg).pack(side=tk.RIGHT, padx=2)

        ed_frame = tk.Frame(left, bg="#181825")
        ed_frame.pack(fill=tk.BOTH, expand=True)

        self.editor = tk.Text(
            ed_frame,
            bg="#181825",
            fg="#cdd6f4",
            insertbackground="#f5e0dc",
            selectbackground="#45475a",
            font=("Consolas", self._code_font_size),
            undo=True,
            wrap=tk.NONE,
            bd=0,
            padx=6,
            pady=4,
        )
        self.linenumbers = LineNumberCanvas(ed_frame, self.editor, font_size=self._code_font_size, width=46, bg="#11111b", highlightthickness=0)
        yscroll = ttk.Scrollbar(ed_frame, orient=tk.VERTICAL, command=self._on_editor_scroll)
        xscroll = ttk.Scrollbar(left, orient=tk.HORIZONTAL, command=self.editor.xview)

        self.editor.configure(yscrollcommand=lambda *args: (yscroll.set(*args), self.linenumbers.redraw()), xscrollcommand=xscroll.set)

        self.linenumbers.pack(side=tk.LEFT, fill=tk.Y)
        self.editor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        xscroll.pack(fill=tk.X)

        self.editor.bind("<KeyRelease>", self._on_editor_change)
        self.editor.bind("<ButtonRelease-1>", self._on_editor_change)
        self.editor.bind("<Control-plus>", lambda _e: self._change_code_font(1))
        self.editor.bind("<Control-equal>", lambda _e: self._change_code_font(1))
        self.editor.bind("<Control-minus>", lambda _e: self._change_code_font(-1))

        # Panel Derecho: Pestañas de Etapas
        right = tk.Frame(paned, bg="#1e1e2e")
        paned.add(right, width=900)

        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self._build_tab_summary()
        self._build_tab_lexer()
        self._build_tab_parser()
        self._build_tab_semantic()
        self._build_tab_ir()
        self._build_tab_optimizer()
        self._build_tab_codegen()

    def _change_code_font(self, delta: int) -> str:
        """Escala únicamente el editor de código fuente C y sus números de línea."""
        self._code_font_size = max(9, min(30, self._code_font_size + delta))
        self.editor.configure(font=("Consolas", self._code_font_size))
        self.linenumbers.font_size = self._code_font_size
        self.linenumbers.configure(width=max(44, 34 + self._code_font_size))
        self.linenumbers.redraw()
        self.code_font_lbl.config(text=f"{self._code_font_size}pt")
        return "break"

    def _change_ui_font(self, delta: int) -> str:
        """Escala el resto de la interfaz gráfica sin modificar el editor de código C."""
        self._ui_font_delta = max(-2, min(12, self._ui_font_delta + delta))
        d = self._ui_font_delta

        txt_sz = 10 + d
        ui_sz = 9 + max(-1, d // 2)
        tree_sz = 9 + d

        self.editor_title_lbl.configure(font=("Segoe UI", 10 + max(-1, d // 2), "bold"))
        self.cursor_lbl.configure(font=("Consolas", ui_sz))

        for widget in (
            self.summary_text,
            self.sem_log_text,
            self.opt_before,
            self.opt_after,
            self.opt_log_text,
            self.asm_text,
            self.vm_text,
            self.console,
        ):
            widget.configure(font=("Consolas", txt_sz))

        self._style.configure("Treeview", font=("Consolas", tree_sz), rowheight=max(22, int(tree_sz * 2.4)))
        self._style.configure("Treeview.Heading", font=("Segoe UI", ui_sz, "bold"))
        self._style.configure("TNotebook.Tab", font=("Segoe UI", ui_sz, "bold"))

        for lbl in self.stage_labels:
            lbl.configure(font=("Segoe UI", ui_sz, "bold"))

        pct = int(round((10 + d) / 10 * 100))
        self.ui_font_lbl.config(text=f"{pct}%")
        return "break"

    def _on_editor_scroll(self, *args) -> None:
        self.editor.yview(*args)
        self.linenumbers.redraw()

    def _on_editor_change(self, _event=None) -> None:
        self.linenumbers.redraw()
        idx = self.editor.index(tk.INSERT).split(".")
        self.cursor_lbl.config(text=f"Línea {idx[0]}, Col {int(idx[1]) + 1}")

    def _build_tab_summary(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Resumen Pipeline")
        self.summary_text = tk.Text(tab, bg="#181825", fg="#cdd6f4", font=("Consolas", 10), bd=0, padx=14, pady=14, state=tk.DISABLED)
        self.summary_text.pack(fill=tk.BOTH, expand=True)

    def _build_tab_lexer(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="1. Léxico [FE]")

        cols = ("num", "type", "lexeme", "line", "col")
        self.lex_tree = ttk.Treeview(tab, columns=cols, show="headings")
        for c, title, w in [
            ("num", "#", 50),
            ("type", "Tipo de Token", 180),
            ("lexeme", "Lexema", 240),
            ("line", "Línea", 70),
            ("col", "Columna", 80),
        ]:
            self.lex_tree.heading(c, text=title)
            self.lex_tree.column(c, width=w, anchor=tk.W if c in ("type", "lexeme") else tk.CENTER)

        ys = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=self.lex_tree.yview)
        self.lex_tree.configure(yscrollcommand=ys.set)
        self.lex_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ys.pack(side=tk.RIGHT, fill=tk.Y)

    def _build_tab_parser(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="2. AST Gráfico [FE]")

        ctrl = tk.Frame(tab, bg="#181825", pady=4, padx=8)
        ctrl.pack(fill=tk.X)

        btn_cfg = {"bg": "#313244", "fg": "#cdd6f4", "relief": tk.FLAT, "padx": 8, "pady": 2, "font": ("Segoe UI", 8, "bold"), "cursor": "hand2"}
        tk.Button(ctrl, text="🔍+ Acercar", command=lambda: self._zoom_ast(1.18), **btn_cfg).pack(side=tk.LEFT, padx=2)
        tk.Button(ctrl, text="🔍- Alejar", command=lambda: self._zoom_ast(0.85), **btn_cfg).pack(side=tk.LEFT, padx=2)
        tk.Button(ctrl, text="100% Reset", command=lambda: self._zoom_ast(0.0), **btn_cfg).pack(side=tk.LEFT, padx=2)
        tk.Button(ctrl, text="💾 Guardar AST (.svg)", command=self._save_ast_svg, bg="#89b4fa", fg="#11111b", relief=tk.FLAT, padx=10, pady=2, font=("Segoe UI", 8, "bold"), cursor="hand2").pack(side=tk.RIGHT, padx=4)

        # Leyenda de colores de nodos
        for label_txt, col in [
            ("Programa/Función", "#89b4fa"),
            ("Control", "#cba6f7"),
            ("Declaración", "#a6e3a1"),
            ("Expresión", "#fab387"),
            ("Hoja/Literal", "#f9e2af"),
        ]:
            tk.Label(ctrl, text=f"■ {label_txt}", bg="#181825", fg=col, font=("Segoe UI", 8, "bold")).pack(side=tk.LEFT, padx=6)

        canvas_frame = tk.Frame(tab, bg="#181825")
        canvas_frame.pack(fill=tk.BOTH, expand=True)

        self.ast_canvas = tk.Canvas(canvas_frame, bg="#181825", highlightthickness=0)
        xs = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self.ast_canvas.xview)
        ys = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.ast_canvas.yview)
        self.ast_canvas.configure(xscrollcommand=xs.set, yscrollcommand=ys.set)

        ys.pack(side=tk.RIGHT, fill=tk.Y)
        xs.pack(side=tk.BOTTOM, fill=tk.X)
        self.ast_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Arrastrar con el ratón para mover el árbol
        self.ast_canvas.bind("<ButtonPress-1>", lambda e: self.ast_canvas.scan_mark(e.x, e.y))
        self.ast_canvas.bind("<B1-Motion>", lambda e: self.ast_canvas.scan_dragto(e.x, e.y, gain=1))

    def _build_tab_semantic(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="3. Semántico [FE]")

        paned = tk.PanedWindow(tab, orient=tk.VERTICAL, bg="#1e1e2e", sashwidth=4)
        paned.pack(fill=tk.BOTH, expand=True)

        top = tk.Frame(paned, bg="#181825")
        paned.add(top, height=340)
        cols = ("name", "type", "cat", "scope", "line", "extra")
        self.sym_tree = ttk.Treeview(top, columns=cols, show="headings")
        for c, title, w in [
            ("name", "Identificador", 140),
            ("type", "Tipo", 90),
            ("cat", "Categoría", 100),
            ("scope", "Ámbito", 150),
            ("line", "Línea", 60),
            ("extra", "Detalles / Parámetros", 220),
        ]:
            self.sym_tree.heading(c, text=title)
            self.sym_tree.column(c, width=w, anchor=tk.W if c != "line" else tk.CENTER)
        ys = ttk.Scrollbar(top, orient=tk.VERTICAL, command=self.sym_tree.yview)
        self.sym_tree.configure(yscrollcommand=ys.set)
        self.sym_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ys.pack(side=tk.RIGHT, fill=tk.Y)

        bot = tk.Frame(paned, bg="#181825")
        paned.add(bot, height=180)
        self.sem_log_text = tk.Text(bot, bg="#181825", fg="#cdd6f4", font=("Consolas", 9), bd=0, padx=8, pady=8, state=tk.DISABLED)
        self.sem_log_text.pack(fill=tk.BOTH, expand=True)

    def _build_tab_ir(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="4. Cód. Intermedio TAC [BE]")

        cols = ("idx", "op", "arg1", "arg2", "res", "tac")
        self.ir_tree = ttk.Treeview(tab, columns=cols, show="headings")
        for c, title, w in [
            ("idx", "#", 45),
            ("op", "Op", 100),
            ("arg1", "Arg1", 110),
            ("arg2", "Arg2", 110),
            ("res", "Resultado", 110),
            ("tac", "Instrucción TAC", 280),
        ]:
            self.ir_tree.heading(c, text=title)
            self.ir_tree.column(c, width=w, anchor=tk.W if c != "idx" else tk.CENTER)
        ys = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=self.ir_tree.yview)
        self.ir_tree.configure(yscrollcommand=ys.set)
        self.ir_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ys.pack(side=tk.RIGHT, fill=tk.Y)

    def _build_tab_optimizer(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="5. Optimización [BE]")

        paned = tk.PanedWindow(tab, orient=tk.VERTICAL, bg="#1e1e2e", sashwidth=4)
        paned.pack(fill=tk.BOTH, expand=True)

        top = tk.Frame(paned, bg="#1e1e2e")
        paned.add(top, height=340)

        left = tk.LabelFrame(top, text=" TAC Original ", bg="#181825", fg="#f38ba8", font=("Segoe UI", 9, "bold"))
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)
        self.opt_before = tk.Text(left, bg="#181825", fg="#cdd6f4", font=("Consolas", 9), bd=0, padx=8, pady=6, state=tk.DISABLED)
        self.opt_before.pack(fill=tk.BOTH, expand=True)

        right = tk.LabelFrame(top, text=" TAC Optimizado ", bg="#181825", fg="#a6e3a1", font=("Segoe UI", 9, "bold"))
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)
        self.opt_after = tk.Text(right, bg="#181825", fg="#a6e3a1", font=("Consolas", 9), bd=0, padx=8, pady=6, state=tk.DISABLED)
        self.opt_after.pack(fill=tk.BOTH, expand=True)

        bot = tk.LabelFrame(paned, text=" Registro de Optimizaciones Aplicadas ", bg="#181825", fg="#89b4fa", font=("Segoe UI", 9, "bold"))
        paned.add(bot, height=180)
        self.opt_log_text = tk.Text(bot, bg="#181825", fg="#f9e2af", font=("Consolas", 9), bd=0, padx=8, pady=6, state=tk.DISABLED)
        self.opt_log_text.pack(fill=tk.BOTH, expand=True)

    def _build_tab_codegen(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="6. Cód. Objeto & VM [BE]")

        paned = tk.PanedWindow(tab, orient=tk.VERTICAL, bg="#1e1e2e", sashwidth=4)
        paned.pack(fill=tk.BOTH, expand=True)

        top = tk.LabelFrame(paned, text=" Ensamblador MIPS32 Generado ", bg="#181825", fg="#89b4fa", font=("Segoe UI", 9, "bold"))
        paned.add(top, height=340)
        self.asm_text = tk.Text(top, bg="#181825", fg="#cdd6f4", font=("Consolas", 9), bd=0, padx=8, pady=6, state=tk.DISABLED)
        self.asm_text.pack(fill=tk.BOTH, expand=True)

        bot = tk.LabelFrame(paned, text=" Salida de Ejecución (Máquina Virtual TAC) ", bg="#181825", fg="#a6e3a1", font=("Segoe UI", 10, "bold"))
        paned.add(bot, height=180)
        self.vm_text = tk.Text(bot, bg="#11111b", fg="#a6e3a1", font=("Consolas", 10), bd=0, padx=8, pady=6, state=tk.DISABLED)
        self.vm_text.pack(fill=tk.BOTH, expand=True)

    def _build_console(self) -> None:
        frame = tk.LabelFrame(self, text=" Consola de Diagnósticos y Errores ", bg="#11111b", fg="#cdd6f4", font=("Segoe UI", 9, "bold"))
        frame.pack(fill=tk.X, padx=8, pady=(0, 8))

        self.console = tk.Text(frame, height=5, bg="#11111b", fg="#cdd6f4", font=("Consolas", 9), bd=0, padx=8, pady=4, state=tk.DISABLED)
        self.console.pack(fill=tk.X)
        self.console.tag_config("ERROR", foreground="#f38ba8")
        self.console.tag_config("WARNING", foreground="#f9e2af")
        self.console.tag_config("OK", foreground="#a6e3a1")
        self.console.tag_config("INFO", foreground="#89b4fa")

    # --- Acciones ---

    def _new_empty(self) -> None:
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", "#include <stdio.h>\n\nint main() {\n    \n    return 0;\n}\n")
        self._on_editor_change()
        self._reset_pipeline()

    def _open_file(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("Archivos C", "*.c *.h"), ("Todos", "*.*")])
        if path:
            with open(path, "r", encoding="utf-8") as f:
                self.editor.delete("1.0", tk.END)
                self.editor.insert("1.0", f.read())
            self._on_editor_change()
            self._reset_pipeline()

    def _save_file(self) -> None:
        path = filedialog.asksaveasfilename(defaultextension=".c", filetypes=[("Archivos C", "*.c")])
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.editor.get("1.0", tk.END))
            messagebox.showinfo("Guardado", f"Archivo guardado en:\n{path}")

    def _save_ast_svg(self) -> None:
        if self.pipeline.state.ast is None:
            messagebox.showwarning("AST no disponible", "Primero ejecuta el análisis sintáctico (Paso 2) para generar el AST.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".svg", filetypes=[("Gráfico Vectorial SVG", "*.svg")])
        if path:
            svg = render_ast_svg(self.pipeline.state.ast)
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)
            messagebox.showinfo("AST Guardado", f"AST gráfico guardado en:\n{path}")

    def _save_report(self) -> None:
        if self.pipeline.state.current_stage == 0:
            self._compile_all()
        path = filedialog.asksaveasfilename(
            defaultextension=".html",
            filetypes=[
                ("Documento HTML con AST Gráfico (imprimible a PDF)", "*.html"),
                ("Documento Markdown + SVG adjunto", "*.md"),
            ],
        )
        if not path:
            return
        if path.lower().endswith(".md"):
            svg_path = export_report_markdown(self.pipeline.state, path)
            messagebox.showinfo("Reporte Guardado", f"Documento Markdown guardado en:\n{path}\nAST Gráfico SVG:\n{svg_path}")
        else:
            export_report_html(self.pipeline.state, path)
            messagebox.showinfo("Reporte Guardado", f"Documento HTML completo guardado en:\n{path}\n(Puedes abrirlo en cualquier navegador e imprimirlo como PDF)")

    def _load_example(self, name: str) -> None:
        code = EXAMPLE_PROGRAMS.get(name, "")
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", code)
        self._on_editor_change()
        self._reset_pipeline()

    def _reset_pipeline(self) -> None:
        src = self.editor.get("1.0", tk.END)
        self.pipeline.reset(src)
        self._refresh_ui()
        self._log_console("Pipeline reiniciado. Escribe código manualmente o abre un archivo .c, luego usa 'Paso Siguiente' o 'Compilar Todo'.", "INFO")

    def _step_next(self) -> None:
        if self.pipeline.state.current_stage == 0:
            self.pipeline.reset(self.editor.get("1.0", tk.END))
        ok = self.pipeline.step_next()
        self._refresh_ui()
        if ok:
            st = self.pipeline.state.current_stage
            self.notebook.select(st)
            self._log_console(f"Completado: {STAGES[st - 1]}", "OK")
        else:
            if self.pipeline.state.has_errors():
                self._log_console("No se puede avanzar: corrige los errores reportados.", "ERROR")
            else:
                self._log_console("Todas las etapas del compilador han finalizado.", "INFO")

    def _compile_all(self) -> None:
        src = self.editor.get("1.0", tk.END)
        self.pipeline.compile_all(src)
        self._refresh_ui()
        if not self.pipeline.state.has_errors():
            self._log_console("Compilación completada exitosamente (Frontend + Backend).", "OK")
        else:
            self._log_console("Compilación detenida por errores.", "ERROR")

    def _run_vm(self) -> None:
        if self.pipeline.state.current_stage < 4:
            self._compile_all()
        if self.pipeline.state.has_errors():
            return
        self.pipeline.run_vm()
        self._refresh_ui()
        self.notebook.select(6)
        self._log_console(f"Ejecución en VM finalizada (código de retorno: {self.pipeline.state.vm_exit_code}).", "OK")

    def _zoom_ast(self, factor: float) -> None:
        if factor == 0.0:
            self._ast_zoom = 1.0
        else:
            self._ast_zoom = max(0.35, min(2.5, self._ast_zoom * factor))
        self._draw_ast_canvas()

    def _draw_ast_canvas(self) -> None:
        self.ast_canvas.delete("all")
        ast = self.pipeline.state.ast
        if ast is None:
            self.ast_canvas.create_text(220, 80, text="Ejecuta el Análisis Sintáctico (Paso 2) para ver el AST gráfico.", fill="#a6adc8", font=("Segoe UI", 11))
            return

        z = self._ast_zoom
        nodes, edges, total_w, total_h = compute_ast_layout(ast)

        # Dibujar aristas con etiquetas
        for e in edges:
            x1, y1 = e.x1 * z, e.y1 * z
            x2, y2 = e.x2 * z, e.y2 * z
            self.ast_canvas.create_line(x1, y1, x2, y2, fill="#7f849c", width=1.6, arrow=tk.LAST)
            mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            bw = max(24, len(e.label) * 6.2 * z)
            self.ast_canvas.create_rectangle(mx - bw / 2, my - 7 * z, mx + bw / 2, my + 7 * z, fill="#11111b", outline="")
            self.ast_canvas.create_text(mx, my, text=e.label, fill="#a6adc8", font=("Consolas", max(7, int(8 * z))))

        # Dibujar nodos
        for n in nodes:
            fill, border = CATEGORY_COLORS.get(n.category, ("#313244", "#cdd6f4"))
            x1 = (n.x - n.width / 2.0) * z
            y1 = n.y * z
            x2 = (n.x + n.width / 2.0) * z
            y2 = (n.y + n.height) * z
            self.ast_canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=border, width=2)
            self.ast_canvas.create_text(
                n.x * z,
                (n.y + n.height / 2.0) * z,
                text=n.label,
                fill="#cdd6f4",
                font=("Consolas", max(7, int(9 * z)), "bold"),
            )

        self.ast_canvas.configure(scrollregion=(0, 0, total_w * z, total_h * z))

    # --- Actualización de vistas ---

    def _set_text(self, widget: tk.Text, content: str) -> None:
        widget.config(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)
        widget.config(state=tk.DISABLED)

    def _log_console(self, msg: str, tag: str = "INFO") -> None:
        self.console.config(state=tk.NORMAL)
        self.console.delete("1.0", tk.END)
        for d in self.pipeline.state.diagnostics:
            self.console.insert(tk.END, str(d) + "\n", d.severity)
        self.console.insert(tk.END, f">>> {msg}\n", tag)
        self.console.config(state=tk.DISABLED)

    def _refresh_ui(self) -> None:
        st = self.pipeline.state

        stage_names_err = ["Léxico", "Sintáctico", "Semántico", "Backend", "Backend", "Backend"]
        for i, lbl in enumerate(self.stage_labels):
            stage_num = i + 1
            if st.stage_has_errors(stage_names_err[i]):
                lbl.config(bg="#f38ba8", fg="#11111b")
            elif st.current_stage >= stage_num:
                lbl.config(bg="#a6e3a1", fg="#11111b")
            elif st.current_stage + 1 == stage_num and not st.has_errors():
                lbl.config(bg="#89b4fa", fg="#11111b")
            else:
                lbl.config(bg="#313244", fg="#a6adc8")

        summary = [
            "=== ESTADO DEL COMPILADOR (MODULAR FRONTEND + BACKEND) ===\n",
            f"Etapa actual: {st.current_stage} / 6",
            f"Directivas #include detectadas: {', '.join(st.includes) if st.includes else 'Ninguna'}",
            f"Macros #define: {st.macros if st.macros else 'Ninguna'}\n",
            "--- FRONTEND ---",
            f"  1. Análisis Léxico    : {len(st.tokens)} tokens reconocidos",
            f"  2. Análisis Sintáctico: {'AST gráfico generado' if st.ast else 'Pendiente'}",
            f"  3. Análisis Semántico : {len(st.symbol_table.all_symbols) if st.symbol_table else 0} símbolos registrados\n",
            "--- BACKEND ---",
            f"  4. Código Intermedio  : {len(st.tac_raw)} instrucciones TAC originales",
            f"  5. Optimización       : {len(st.tac_optimized)} instrucciones TAC optimizadas",
            f"  6. Código Objeto      : {len(st.assembly_code.splitlines()) if st.assembly_code else 0} líneas MIPS32",
        ]
        self._set_text(self.summary_text, "\n".join(summary))

        # 1. Léxico
        self.lex_tree.delete(*self.lex_tree.get_children())
        for idx, tok in enumerate(st.tokens, start=1):
            self.lex_tree.insert("", tk.END, values=(idx, tok.type.name, tok.lexeme, tok.line, tok.column))

        # 2. AST Gráfico
        self._draw_ast_canvas()

        # 3. Semántico
        self.sym_tree.delete(*self.sym_tree.get_children())
        if st.symbol_table is not None:
            for sym in st.symbol_table.all_symbols:
                extra = f"params: ({', '.join(sym.params)})" if sym.category in ("función", "builtin") else ("const" if sym.is_const else "-")
                self.sym_tree.insert("", tk.END, values=(sym.name, sym.sym_type, sym.category, sym.scope_name, sym.line, extra))
        self._set_text(self.sem_log_text, "\n".join(st.semantic_logs))

        # 4. TAC Original
        self.ir_tree.delete(*self.ir_tree.get_children())
        for idx, ins in enumerate(st.tac_raw):
            self.ir_tree.insert("", tk.END, values=(idx, ins.op, ins.arg1 or "", ins.arg2 or "", ins.result or "", ins.format().strip()))

        # 5. Optimización
        self._set_text(self.opt_before, "\n".join(f"{i:02d}: {ins.format()}" for i, ins in enumerate(st.tac_raw)))
        self._set_text(self.opt_after, "\n".join(f"{i:02d}: {ins.format()}" for i, ins in enumerate(st.tac_optimized)))
        self._set_text(self.opt_log_text, "\n".join(st.opt_logs))

        # 6. Código Objeto & VM
        self._set_text(self.asm_text, st.assembly_code)
        if st.vm_exit_code is not None:
            vm_txt = f"{st.vm_output}\n--- Código de retorno (main): {st.vm_exit_code} ---\nVariables finales: {st.vm_env}"
        else:
            vm_txt = "Presiona '⚡ Ejecutar en VM' para simular la ejecución del programa compilado."
        self._set_text(self.vm_text, vm_txt)


def launch_gui() -> None:
    app = CompilerGUI()
    app.mainloop()
