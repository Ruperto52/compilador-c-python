"""
Analizador Semántico para lenguaje C.
Recorre el AST verificando:
- Declaración y unicidad de identificadores en su ámbito.
- Compatibilidad y promoción de tipos en expresiones y asignaciones.
- Aridad y tipos de argumentos en llamadas a funciones.
- Sentencias de retorno, break y continue en contextos válidos.
"""

from typing import List, Optional, Tuple
from compiler.errors import Diagnostic
from compiler.frontend.ast_nodes import (
    ArrayAccess,
    ArrayInit,
    AssignExpr,
    ASTNode,
    BinaryOp,
    Block,
    BreakStmt,
    CallExpr,
    CastExpr,
    ContinueStmt,
    DoWhileStmt,
    ExprStmt,
    ForStmt,
    FunctionDecl,
    Identifier,
    IfStmt,
    Literal,
    Program,
    ReturnStmt,
    SwitchStmt,
    TernaryOp,
    UnaryOp,
    VarDecl,
    WhileStmt,
)
from compiler.frontend.symbol_table import Symbol, SymbolTable


NUMERIC_TYPES = {"char", "short", "int", "long", "unsigned int", "float", "double"}


def _base_type(t: str) -> str:
    """Normaliza calificadores como 'unsigned int' o 'long int' para comparar."""
    t = t.strip()
    if t.endswith("*"):
        return t
    parts = [p for p in t.split() if p not in ("const", "unsigned", "signed", "short", "long")]
    return parts[0] if parts else "int"


def _is_numeric(t: str) -> bool:
    return _base_type(t) in NUMERIC_TYPES


def _promote_numeric(t1: str, t2: str) -> str:
    b1, b2 = _base_type(t1), _base_type(t2)
    if "double" in (b1, b2):
        return "double"
    if "float" in (b1, b2):
        return "float"
    return "int"


class SemanticAnalyzer:
    """Ejecuta las comprobaciones semánticas sobre el AST."""

    def __init__(self):
        self.symbol_table = SymbolTable()
        self.diagnostics: List[Diagnostic] = []
        self.logs: List[str] = []
        self._current_function: Optional[Symbol] = None
        self._loop_depth = 0
        self._switch_depth = 0
        self._block_counter = 0

    def _error(self, message: str, line: int, column: int) -> None:
        self.diagnostics.append(
            Diagnostic(stage="Semántico", severity="ERROR", message=message, line=line, column=column)
        )

    def _warning(self, message: str, line: int, column: int) -> None:
        self.diagnostics.append(
            Diagnostic(stage="Semántico", severity="WARNING", message=message, line=line, column=column)
        )

    def _log(self, msg: str) -> None:
        self.logs.append(msg)

    def analyze(self, program: Program) -> Tuple[SymbolTable, List[Diagnostic], List[str]]:
        self.symbol_table = SymbolTable()
        self.diagnostics = []
        self.logs = []

        for decl in program.declarations:
            self._visit(decl)

        # Verificar que exista una función main (advertencia si falta)
        main_sym = self.symbol_table.global_scope.resolve("main")
        if main_sym is None or main_sym.category != "función":
            self._warning("No se encontró la función principal 'main'.", 1, 1)
        else:
            self._log("Función principal 'main' verificada correctamente.")

        return self.symbol_table, self.diagnostics, self.logs

    def _visit(self, node: ASTNode) -> str:
        method_name = f"_visit_{node.__class__.__name__}"
        visitor = getattr(self, method_name, self._generic_visit)
        return visitor(node)

    def _generic_visit(self, node: ASTNode) -> str:
        for _, child in node.children_labeled():
            if isinstance(child, ASTNode):
                self._visit(child)
        return "void"

    def _visit_FunctionDecl(self, node: FunctionDecl) -> str:
        param_types = [p.param_type + ("*" if p.is_pointer or p.is_array else "") for p in node.params]
        sym = Symbol(
            name=node.name,
            sym_type=node.return_type,
            category="función",
            scope_name="global",
            line=node.line,
            column=node.column,
            params=param_types,
            is_defined=(node.body is not None),
        )
        if not self.symbol_table.define(sym):
            self._error(f"Redeclaración de la función '{node.name}'.", node.line, node.column)
            return node.return_type

        if node.body is None:
            self._log(f"Prototipo registrado: {node.return_type} {node.name}({', '.join(param_types)})")
            return node.return_type

        self._log(f"Analizando función '{node.name}' -> retorno {node.return_type}")
        prev_fn = self._current_function
        self._current_function = sym
        self.symbol_table.enter_scope(f"func:{node.name}")

        for p in node.params:
            if p.name:
                psym = Symbol(
                    name=p.name,
                    sym_type=p.param_type,
                    category="parámetro",
                    scope_name=self.symbol_table.current_scope.name,
                    line=p.line,
                    column=p.column,
                    is_array=p.is_array,
                    is_pointer=p.is_pointer,
                )
                if not self.symbol_table.define(psym):
                    self._error(f"Parámetro duplicado '{p.name}' en función '{node.name}'.", p.line, p.column)

        for stmt in node.body.statements:
            self._visit(stmt)

        self.symbol_table.exit_scope()
        self._current_function = prev_fn
        return node.return_type

    def _visit_VarDecl(self, node: VarDecl) -> str:
        if _base_type(node.var_type) == "void" and not any(it.is_pointer for it in node.items):
            self._error("No se puede declarar una variable de tipo 'void'.", node.line, node.column)

        for item in node.items:
            category = "arreglo" if item.is_array else ("constante" if node.is_const else "variable")
            sym = Symbol(
                name=item.name,
                sym_type=node.var_type,
                category=category,
                scope_name=self.symbol_table.current_scope.name,
                line=item.line,
                column=item.column,
                is_const=node.is_const,
                is_array=item.is_array,
                is_pointer=item.is_pointer,
            )
            if not self.symbol_table.define(sym):
                self._error(
                    f"Redeclaración de '{item.name}' en el ámbito '{self.symbol_table.current_scope.name}'.",
                    item.line,
                    item.column,
                )
            else:
                self._log(f"Símbolo declarado: {node.var_type} {item.name} ({category}) en {sym.scope_name}")

            if item.array_size is not None:
                sz_type = self._visit(item.array_size)
                if _base_type(sz_type) not in ("int", "char"):
                    self._error(f"El tamaño del arreglo '{item.name}' debe ser entero, no '{sz_type}'.", item.line, item.column)

            if item.initializer is not None:
                init_type = self._visit(item.initializer)
                self._check_assignment_compat(node.var_type, init_type, item.line, item.column, item.name)

        return node.var_type

    def _visit_ArrayInit(self, node: ArrayInit) -> str:
        elem_type = "int"
        for elem in node.elements:
            elem_type = self._visit(elem)
        return elem_type

    def _visit_Block(self, node: Block) -> str:
        self._block_counter += 1
        self.symbol_table.enter_scope(f"bloque_{self._block_counter}@L{node.line}")
        for stmt in node.statements:
            self._visit(stmt)
        self.symbol_table.exit_scope()
        return "void"

    def _visit_IfStmt(self, node: IfStmt) -> str:
        cond_type = self._visit(node.condition)
        if _base_type(cond_type) == "void":
            self._error("La condición de 'if' no puede ser de tipo 'void'.", node.line, node.column)
        self._visit(node.then_branch)
        if node.else_branch is not None:
            self._visit(node.else_branch)
        return "void"

    def _visit_WhileStmt(self, node: WhileStmt) -> str:
        cond_type = self._visit(node.condition)
        if _base_type(cond_type) == "void":
            self._error("La condición de 'while' no puede ser 'void'.", node.line, node.column)
        self._loop_depth += 1
        self._visit(node.body)
        self._loop_depth -= 1
        return "void"

    def _visit_DoWhileStmt(self, node: DoWhileStmt) -> str:
        self._loop_depth += 1
        self._visit(node.body)
        self._loop_depth -= 1
        cond_type = self._visit(node.condition)
        if _base_type(cond_type) == "void":
            self._error("La condición de 'do-while' no puede ser 'void'.", node.line, node.column)
        return "void"

    def _visit_ForStmt(self, node: ForStmt) -> str:
        self._block_counter += 1
        self.symbol_table.enter_scope(f"for_{self._block_counter}@L{node.line}")
        if node.init is not None:
            self._visit(node.init)
        if node.condition is not None:
            cond_type = self._visit(node.condition)
            if _base_type(cond_type) == "void":
                self._error("La condición de 'for' no puede ser 'void'.", node.line, node.column)
        if node.increment is not None:
            self._visit(node.increment)
        self._loop_depth += 1
        self._visit(node.body)
        self._loop_depth -= 1
        self.symbol_table.exit_scope()
        return "void"

    def _visit_SwitchStmt(self, node: SwitchStmt) -> str:
        expr_type = self._visit(node.expr)
        if _base_type(expr_type) not in ("int", "char"):
            self._error(f"La expresión de 'switch' debe ser entera o char, no '{expr_type}'.", node.line, node.column)
        self._switch_depth += 1
        for c in node.cases:
            if c.value is not None:
                self._visit(c.value)
            for st in c.statements:
                self._visit(st)
        self._switch_depth -= 1
        return "void"

    def _visit_ReturnStmt(self, node: ReturnStmt) -> str:
        if self._current_function is None:
            self._error("'return' fuera de una función.", node.line, node.column)
            return "void"
        expected = _base_type(self._current_function.sym_type)
        if node.value is None:
            if expected != "void":
                self._error(
                    f"La función '{self._current_function.name}' debe retornar un valor de tipo '{expected}'.",
                    node.line,
                    node.column,
                )
        else:
            actual = self._visit(node.value)
            if expected == "void":
                self._error(
                    f"La función 'void' '{self._current_function.name}' no debe retornar un valor.",
                    node.line,
                    node.column,
                )
            else:
                self._check_assignment_compat(expected, actual, node.line, node.column, "return")
        return "void"

    def _visit_BreakStmt(self, node: BreakStmt) -> str:
        if self._loop_depth == 0 and self._switch_depth == 0:
            self._error("'break' fuera de un ciclo o 'switch'.", node.line, node.column)
        return "void"

    def _visit_ContinueStmt(self, node: ContinueStmt) -> str:
        if self._loop_depth == 0:
            self._error("'continue' fuera de un ciclo.", node.line, node.column)
        return "void"

    def _visit_ExprStmt(self, node: ExprStmt) -> str:
        if node.expr is not None:
            self._visit(node.expr)
        return "void"

    def _visit_AssignExpr(self, node: AssignExpr) -> str:
        if isinstance(node.target, Identifier):
            sym = self.symbol_table.resolve(node.target.name)
            if sym is not None and sym.is_const:
                self._error(f"No se puede modificar la constante '{sym.name}'.", node.line, node.column)
        elif not isinstance(node.target, (ArrayAccess, UnaryOp)):
            self._error("El lado izquierdo de la asignación debe ser modificable (l-value).", node.line, node.column)

        t_type = self._visit(node.target)
        v_type = self._visit(node.value)
        self._check_assignment_compat(t_type, v_type, node.line, node.column, "asignación")
        node.inferred_type = t_type
        return t_type

    def _visit_BinaryOp(self, node: BinaryOp) -> str:
        lt = self._visit(node.left)
        rt = self._visit(node.right)

        if _base_type(lt) == "void" or _base_type(rt) == "void":
            self._error(f"Operación '{node.op}' inválida sobre tipo 'void'.", node.line, node.column)
            node.inferred_type = "int"
            return "int"

        if node.op in ("==", "!=", "<", "<=", ">", ">=", "&&", "||"):
            node.inferred_type = "int"
            return "int"

        if node.op in ("%", "&", "|", "^", "<<", ">>"):
            if _base_type(lt) in ("float", "double") or _base_type(rt) in ("float", "double"):
                self._error(f"El operador '{node.op}' requiere operandos enteros.", node.line, node.column)
            node.inferred_type = "int"
            return "int"

        if _is_numeric(lt) and _is_numeric(rt):
            res = _promote_numeric(lt, rt)
            node.inferred_type = res
            return res

        node.inferred_type = lt
        return lt

    def _visit_UnaryOp(self, node: UnaryOp) -> str:
        ot = self._visit(node.operand)
        if node.op == "!":
            node.inferred_type = "int"
            return "int"
        if node.op == "&":
            node.inferred_type = ot + "*"
            return node.inferred_type
        if node.op == "*":
            res = ot[:-1] if ot.endswith("*") else ot
            node.inferred_type = res
            return res
        node.inferred_type = ot
        return ot

    def _visit_TernaryOp(self, node: TernaryOp) -> str:
        self._visit(node.condition)
        tt = self._visit(node.true_expr)
        ft = self._visit(node.false_expr)
        res = _promote_numeric(tt, ft) if (_is_numeric(tt) and _is_numeric(ft)) else tt
        node.inferred_type = res
        return res

    def _visit_CastExpr(self, node: CastExpr) -> str:
        self._visit(node.expr)
        return node.target_type

    def _visit_CallExpr(self, node: CallExpr) -> str:
        sym = self.symbol_table.resolve(node.callee)
        if sym is None:
            self._error(f"Llamada a función no declarada '{node.callee}'.", node.line, node.column)
            for a in node.args:
                self._visit(a)
            node.inferred_type = "int"
            return "int"

        if sym.category not in ("función", "builtin"):
            self._error(f"'{node.callee}' no es una función.", node.line, node.column)

        arg_types = [self._visit(a) for a in node.args]

        if not sym.is_variadic:
            if len(arg_types) != len(sym.params):
                self._error(
                    f"La función '{node.callee}' espera {len(sym.params)} argumento(s), pero recibió {len(arg_types)}.",
                    node.line,
                    node.column,
                )
            else:
                for idx, (expected, actual) in enumerate(zip(sym.params, arg_types)):
                    self._check_assignment_compat(
                        expected, actual, node.line, node.column, f"argumento {idx + 1} de '{node.callee}'"
                    )

        node.inferred_type = sym.sym_type
        return sym.sym_type

    def _visit_ArrayAccess(self, node: ArrayAccess) -> str:
        sym = self.symbol_table.resolve(node.name)
        if sym is None:
            self._error(f"Arreglo no declarado '{node.name}'.", node.line, node.column)
            self._visit(node.index)
            return "int"
        if not sym.is_array and not sym.is_pointer:
            self._error(f"'{node.name}' no es un arreglo ni un puntero.", node.line, node.column)
        idx_type = self._visit(node.index)
        if _base_type(idx_type) not in ("int", "char"):
            self._error(f"El índice del arreglo '{node.name}' debe ser entero, no '{idx_type}'.", node.line, node.column)
        node.inferred_type = sym.sym_type
        return sym.sym_type

    def _visit_Identifier(self, node: Identifier) -> str:
        sym = self.symbol_table.resolve(node.name)
        if sym is None:
            self._error(f"Identificador no declarado '{node.name}'.", node.line, node.column)
            node.inferred_type = "int"
            return "int"
        node.inferred_type = sym.sym_type
        return sym.sym_type

    def _visit_Literal(self, node: Literal) -> str:
        return node.lit_type

    def _check_assignment_compat(self, target: str, source: str, line: int, col: int, context: str) -> None:
        tb, sb = _base_type(target), _base_type(source)
        if tb == sb:
            return
        if sb == "void" or tb == "void":
            self._error(f"Tipo incompatible en {context}: no se puede asignar '{source}' a '{target}'.", line, col)
            return
        if tb == "string" or sb == "string":
            if not tb.endswith("*"):
                self._error(f"No se puede asignar una cadena ('string') a '{target}' en {context}.", line, col)
            return
        if _is_numeric(tb) and _is_numeric(sb):
            if tb in ("int", "char") and sb in ("float", "double"):
                self._warning(f"Posible pérdida de precisión al convertir '{sb}' a '{tb}' en {context}.", line, col)
            return
