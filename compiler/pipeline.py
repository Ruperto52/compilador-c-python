"""
Orquestador del Pipeline de Compilación (Frontend -> Backend).
Permite ejecutar el compilador etapa por etapa (para visualización interactiva
en la GUI) o ejecutar todas las etapas de forma continua.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from compiler.backend.codegen import MIPSCodeGenerator
from compiler.backend.ir_generator import IRGenerator
from compiler.backend.optimizer import TACOptimizer
from compiler.backend.tac import TACInstruction
from compiler.backend.vm import TACVirtualMachine
from compiler.errors import Diagnostic
from compiler.frontend.ast_nodes import Program
from compiler.frontend.lexer import Lexer
from compiler.frontend.parser import Parser
from compiler.frontend.semantic import SemanticAnalyzer
from compiler.frontend.symbol_table import SymbolTable
from compiler.frontend.tokens import Token


STAGES = [
    "1. Análisis Léxico (Frontend)",
    "2. Análisis Sintáctico (Frontend)",
    "3. Análisis Semántico (Frontend)",
    "4. Código Intermedio TAC (Backend)",
    "5. Optimización TAC (Backend)",
    "6. Código Objeto MIPS32 (Backend)",
]


@dataclass
class CompilationState:
    source_code: str = ""
    current_stage: int = 0  # 0 = sin iniciar, 1..6 = etapas completadas
    tokens: List[Token] = field(default_factory=list)
    includes: List[str] = field(default_factory=list)
    macros: Dict[str, str] = field(default_factory=dict)
    ast: Optional[Program] = None
    symbol_table: Optional[SymbolTable] = None
    semantic_logs: List[str] = field(default_factory=list)
    tac_raw: List[TACInstruction] = field(default_factory=list)
    tac_optimized: List[TACInstruction] = field(default_factory=list)
    opt_logs: List[str] = field(default_factory=list)
    assembly_code: str = ""
    diagnostics: List[Diagnostic] = field(default_factory=list)
    vm_output: str = ""
    vm_exit_code: Optional[int] = None
    vm_env: Dict[str, Any] = field(default_factory=dict)

    def has_errors(self) -> bool:
        return any(d.severity == "ERROR" for d in self.diagnostics)

    def stage_has_errors(self, stage_name: str) -> bool:
        return any(d.severity == "ERROR" and d.stage == stage_name for d in self.diagnostics)


class CompilerPipeline:
    """Controla la ejecución modular y paso a paso de todas las fases."""

    def __init__(self):
        self.state = CompilationState()

    def reset(self, source_code: str) -> CompilationState:
        self.state = CompilationState(source_code=source_code)
        return self.state

    def step_next(self) -> bool:
        """
        Avanza una etapa en el pipeline.
        Retorna True si se pudo ejecutar la siguiente etapa, False si ya terminó
        o si un error previo impide continuar.
        """
        if self.state.current_stage >= 6:
            return False

        nxt = self.state.current_stage + 1
        if nxt == 1:
            self._run_lexer()
        elif nxt == 2:
            if self.state.stage_has_errors("Léxico"):
                return False
            self._run_parser()
        elif nxt == 3:
            if self.state.stage_has_errors("Sintáctico"):
                return False
            self._run_semantic()
        elif nxt == 4:
            if self.state.stage_has_errors("Semántico"):
                return False
            self._run_ir()
        elif nxt == 5:
            self._run_optimizer()
        elif nxt == 6:
            self._run_codegen()

        self.state.current_stage = nxt
        return True

    def compile_all(self, source_code: str) -> CompilationState:
        """Ejecuta todas las etapas posibles hasta completar o encontrar errores."""
        self.reset(source_code)
        while self.step_next():
            pass
        return self.state

    def run_vm(self) -> None:
        """Ejecuta el TAC optimizado (o crudo si no se optimizó) en la Máquina Virtual."""
        tac = self.state.tac_optimized or self.state.tac_raw
        if not tac:
            return
        vm = TACVirtualMachine()
        out, code, env = vm.run(tac)
        self.state.vm_output = out
        self.state.vm_exit_code = code
        self.state.vm_env = env

    # --- Etapas individuales ---

    def _run_lexer(self) -> None:
        lexer = Lexer(self.state.source_code)
        tokens, diags = lexer.tokenize()
        self.state.tokens = tokens
        self.state.includes = lexer.includes
        self.state.macros = lexer.macros
        self.state.diagnostics.extend(diags)

    def _run_parser(self) -> None:
        parser = Parser(self.state.tokens)
        ast, diags = parser.parse()
        self.state.ast = ast
        self.state.diagnostics.extend(diags)

    def _run_semantic(self) -> None:
        if self.state.ast is None:
            return
        analyzer = SemanticAnalyzer()
        sym_table, diags, logs = analyzer.analyze(self.state.ast)
        self.state.symbol_table = sym_table
        self.state.semantic_logs = logs
        self.state.diagnostics.extend(diags)

    def _run_ir(self) -> None:
        if self.state.ast is None:
            return
        gen = IRGenerator()
        self.state.tac_raw = gen.generate(self.state.ast)

    def _run_optimizer(self) -> None:
        opt = TACOptimizer()
        optimized, logs = opt.optimize(self.state.tac_raw)
        self.state.tac_optimized = optimized
        self.state.opt_logs = logs

    def _run_codegen(self) -> None:
        gen = MIPSCodeGenerator()
        tac = self.state.tac_optimized or self.state.tac_raw
        self.state.assembly_code = gen.generate(tac)
