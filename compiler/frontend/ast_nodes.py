"""
Definición de los nodos del Árbol de Sintaxis Abstracta (AST) para lenguaje C.
Cada nodo almacena su ubicación (line, column) para reportar errores semánticos
y provee utilidades para recorrer o visualizar el árbol.
"""

from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple


@dataclass
class ASTNode:
    line: int = 0
    column: int = 0

    def label(self) -> str:
        return self.__class__.__name__

    def children_labeled(self) -> List[Tuple[str, Any]]:
        """Devuelve pares (etiqueta, valor/nodo) para visualizar el AST en la GUI."""
        return []


@dataclass
class Program(ASTNode):
    declarations: List[ASTNode] = field(default_factory=list)

    def label(self) -> str:
        return f"Program ({len(self.declarations)} decls)"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [(f"decl[{i}]", d) for i, d in enumerate(self.declarations)]


@dataclass
class Param(ASTNode):
    param_type: str = "int"
    name: str = ""
    is_array: bool = False
    is_pointer: bool = False

    def label(self) -> str:
        ptr = "*" if self.is_pointer else ""
        arr = "[]" if self.is_array else ""
        return f"Param({self.param_type}{ptr} {self.name}{arr})"


@dataclass
class FunctionDecl(ASTNode):
    return_type: str = "int"
    name: str = ""
    params: List[Param] = field(default_factory=list)
    body: Optional["Block"] = None  # None si es solo prototipo

    def label(self) -> str:
        kind = "Prototipo" if self.body is None else "Función"
        return f"{kind}: {self.return_type} {self.name}(...)"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = [(f"param[{i}]", p) for i, p in enumerate(self.params)]
        if self.body is not None:
            items.append(("body", self.body))
        return items


@dataclass
class VarDeclItem(ASTNode):
    name: str = ""
    is_pointer: bool = False
    array_size: Optional[ASTNode] = None
    is_array: bool = False
    initializer: Optional[ASTNode] = None

    def label(self) -> str:
        ptr = "*" if self.is_pointer else ""
        arr = "[]" if self.is_array else ""
        return f"VarItem({ptr}{self.name}{arr})"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = []
        if self.array_size is not None:
            items.append(("size", self.array_size))
        if self.initializer is not None:
            items.append(("init", self.initializer))
        return items


@dataclass
class VarDecl(ASTNode):
    var_type: str = "int"
    is_const: bool = False
    items: List[VarDeclItem] = field(default_factory=list)

    def label(self) -> str:
        c = "const " if self.is_const else ""
        names = ", ".join(it.name for it in self.items)
        return f"VarDecl({c}{self.var_type} {names})"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [(f"var[{i}]", it) for i, it in enumerate(self.items)]


@dataclass
class ArrayInit(ASTNode):
    elements: List[ASTNode] = field(default_factory=list)

    def label(self) -> str:
        return f"ArrayInit ({len(self.elements)} elem)"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [(f"[{i}]", e) for i, e in enumerate(self.elements)]


@dataclass
class Block(ASTNode):
    statements: List[ASTNode] = field(default_factory=list)

    def label(self) -> str:
        return f"Block ({len(self.statements)} stmts)"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [(f"stmt[{i}]", s) for i, s in enumerate(self.statements)]


@dataclass
class IfStmt(ASTNode):
    condition: ASTNode = field(default_factory=ASTNode)
    then_branch: ASTNode = field(default_factory=ASTNode)
    else_branch: Optional[ASTNode] = None

    def label(self) -> str:
        return "IfStmt"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = [("cond", self.condition), ("then", self.then_branch)]
        if self.else_branch is not None:
            items.append(("else", self.else_branch))
        return items


@dataclass
class WhileStmt(ASTNode):
    condition: ASTNode = field(default_factory=ASTNode)
    body: ASTNode = field(default_factory=ASTNode)

    def label(self) -> str:
        return "WhileStmt"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("cond", self.condition), ("body", self.body)]


@dataclass
class DoWhileStmt(ASTNode):
    body: ASTNode = field(default_factory=ASTNode)
    condition: ASTNode = field(default_factory=ASTNode)

    def label(self) -> str:
        return "DoWhileStmt"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("body", self.body), ("cond", self.condition)]


@dataclass
class ForStmt(ASTNode):
    init: Optional[ASTNode] = None
    condition: Optional[ASTNode] = None
    increment: Optional[ASTNode] = None
    body: ASTNode = field(default_factory=ASTNode)

    def label(self) -> str:
        return "ForStmt"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = []
        if self.init is not None:
            items.append(("init", self.init))
        if self.condition is not None:
            items.append(("cond", self.condition))
        if self.increment is not None:
            items.append(("incr", self.increment))
        items.append(("body", self.body))
        return items


@dataclass
class CaseClause(ASTNode):
    value: Optional[ASTNode] = None  # None para default
    statements: List[ASTNode] = field(default_factory=list)

    def label(self) -> str:
        return "DefaultClause" if self.value is None else "CaseClause"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = []
        if self.value is not None:
            items.append(("value", self.value))
        items.extend((f"stmt[{i}]", s) for i, s in enumerate(self.statements))
        return items


@dataclass
class SwitchStmt(ASTNode):
    expr: ASTNode = field(default_factory=ASTNode)
    cases: List[CaseClause] = field(default_factory=list)

    def label(self) -> str:
        return "SwitchStmt"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = [("expr", self.expr)]
        items.extend((f"case[{i}]", c) for i, c in enumerate(self.cases))
        return items


@dataclass
class ReturnStmt(ASTNode):
    value: Optional[ASTNode] = None

    def label(self) -> str:
        return "ReturnStmt"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("value", self.value)] if self.value is not None else []


@dataclass
class BreakStmt(ASTNode):
    def label(self) -> str:
        return "BreakStmt"


@dataclass
class ContinueStmt(ASTNode):
    def label(self) -> str:
        return "ContinueStmt"


@dataclass
class ExprStmt(ASTNode):
    expr: Optional[ASTNode] = None

    def label(self) -> str:
        return "ExprStmt" if self.expr is not None else "EmptyStmt(;)"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("expr", self.expr)] if self.expr is not None else []


# --- Expresiones ---

@dataclass
class BinaryOp(ASTNode):
    op: str = ""
    left: ASTNode = field(default_factory=ASTNode)
    right: ASTNode = field(default_factory=ASTNode)
    inferred_type: str = ""

    def label(self) -> str:
        t = f" : {self.inferred_type}" if self.inferred_type else ""
        return f"BinaryOp('{self.op}'{t})"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("left", self.left), ("right", self.right)]


@dataclass
class UnaryOp(ASTNode):
    op: str = ""
    operand: ASTNode = field(default_factory=ASTNode)
    is_postfix: bool = False
    inferred_type: str = ""

    def label(self) -> str:
        pos = "post" if self.is_postfix else "pre"
        return f"UnaryOp('{self.op}', {pos})"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("operand", self.operand)]


@dataclass
class TernaryOp(ASTNode):
    condition: ASTNode = field(default_factory=ASTNode)
    true_expr: ASTNode = field(default_factory=ASTNode)
    false_expr: ASTNode = field(default_factory=ASTNode)
    inferred_type: str = ""

    def label(self) -> str:
        return "TernaryOp(?:)"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("cond", self.condition), ("true", self.true_expr), ("false", self.false_expr)]


@dataclass
class CastExpr(ASTNode):
    target_type: str = "int"
    expr: ASTNode = field(default_factory=ASTNode)

    def label(self) -> str:
        return f"Cast({self.target_type})"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("expr", self.expr)]


@dataclass
class AssignExpr(ASTNode):
    op: str = "="
    target: ASTNode = field(default_factory=ASTNode)
    value: ASTNode = field(default_factory=ASTNode)
    inferred_type: str = ""

    def label(self) -> str:
        return f"Assign('{self.op}')"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("target", self.target), ("value", self.value)]


@dataclass
class CallExpr(ASTNode):
    callee: str = ""
    args: List[ASTNode] = field(default_factory=list)
    inferred_type: str = ""

    def label(self) -> str:
        return f"Call({self.callee})"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [(f"arg[{i}]", a) for i, a in enumerate(self.args)]


@dataclass
class ArrayAccess(ASTNode):
    name: str = ""
    index: ASTNode = field(default_factory=ASTNode)
    inferred_type: str = ""

    def label(self) -> str:
        return f"ArrayAccess({self.name}[...])"

    def children_labeled(self) -> List[Tuple[str, Any]]:
        return [("index", self.index)]


@dataclass
class Identifier(ASTNode):
    name: str = ""
    inferred_type: str = ""

    def label(self) -> str:
        t = f" : {self.inferred_type}" if self.inferred_type else ""
        return f"Id({self.name}{t})"


@dataclass
class Literal(ASTNode):
    value: Any = None
    lit_type: str = "int"  # 'int', 'float', 'char', 'string'

    def label(self) -> str:
        return f"Literal({self.lit_type}: {self.value!r})"


def format_ast_text(node: ASTNode, indent: int = 0, prefix: str = "") -> str:
    """Genera una representación textual indentada del AST."""
    lines = ["  " * indent + (f"{prefix}: " if prefix else "") + node.label()]
    for child_label, child in node.children_labeled():
        if isinstance(child, ASTNode):
            lines.append(format_ast_text(child, indent + 1, child_label))
    return "\n".join(lines)
