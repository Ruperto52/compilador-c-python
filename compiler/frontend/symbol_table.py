"""
Tabla de Símbolos con soporte para ámbitos (scopes) jerárquicos.
Mantiene un registro histórico de todos los símbolos declarados para
poder mostrarlos en la interfaz gráfica después del análisis semántico.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Symbol:
    name: str
    sym_type: str               # 'int', 'float', 'double', 'char', 'void', etc.
    category: str               # 'variable', 'constante', 'arreglo', 'función', 'parámetro', 'builtin'
    scope_name: str
    line: int
    column: int = 0
    is_const: bool = False
    is_array: bool = False
    is_pointer: bool = False
    params: List[str] = field(default_factory=list)  # Tipos de parámetros si es función
    is_defined: bool = True     # False si es solo prototipo de función
    is_variadic: bool = False   # True para printf/scanf


class Scope:
    """Representa un ámbito léxico con enlace al ámbito padre."""

    def __init__(self, name: str, parent: Optional["Scope"] = None):
        self.name = name
        self.parent = parent
        self.symbols: Dict[str, Symbol] = {}

    def define(self, symbol: Symbol) -> bool:
        """Inserta un símbolo en el ámbito actual. Devuelve False si ya existía."""
        if symbol.name in self.symbols:
            existing = self.symbols[symbol.name]
            # Permitir definir una función después de su prototipo
            if existing.category == "función" and symbol.category == "función" and not existing.is_defined:
                self.symbols[symbol.name] = symbol
                return True
            return False
        self.symbols[symbol.name] = symbol
        return True

    def resolve(self, name: str) -> Optional[Symbol]:
        """Busca un símbolo desde el ámbito actual hacia los padres."""
        if name in self.symbols:
            return self.symbols[name]
        if self.parent is not None:
            return self.parent.resolve(name)
        return None


class SymbolTable:
    """Gestor de ámbitos y registro global de símbolos."""

    def __init__(self):
        self.global_scope = Scope("global")
        self.current_scope = self.global_scope
        self.all_symbols: List[Symbol] = []
        self._register_builtins()

    def _register_builtins(self) -> None:
        builtins = [
            Symbol("printf", "int", "builtin", "global", 0, params=["string"], is_variadic=True),
            Symbol("scanf", "int", "builtin", "global", 0, params=["string"], is_variadic=True),
            Symbol("puts", "int", "builtin", "global", 0, params=["string"]),
            Symbol("putchar", "int", "builtin", "global", 0, params=["int"]),
            Symbol("getchar", "int", "builtin", "global", 0, params=[]),
            Symbol("sizeof", "int", "builtin", "global", 0, params=[], is_variadic=True),
            Symbol("abs", "int", "builtin", "global", 0, params=["int"]),
            Symbol("sqrt", "double", "builtin", "global", 0, params=["double"]),
            Symbol("pow", "double", "builtin", "global", 0, params=["double", "double"]),
        ]
        for sym in builtins:
            self.global_scope.define(sym)
            self.all_symbols.append(sym)

    def enter_scope(self, name: str) -> Scope:
        self.current_scope = Scope(name, parent=self.current_scope)
        return self.current_scope

    def exit_scope(self) -> None:
        if self.current_scope.parent is not None:
            self.current_scope = self.current_scope.parent

    def define(self, symbol: Symbol) -> bool:
        ok = self.current_scope.define(symbol)
        if ok:
            # Evitar duplicar si se actualizó un prototipo
            for i, s in enumerate(self.all_symbols):
                if s.name == symbol.name and s.scope_name == symbol.scope_name and s.category == "función":
                    self.all_symbols[i] = symbol
                    return True
            self.all_symbols.append(symbol)
        return ok

    def resolve(self, name: str) -> Optional[Symbol]:
        return self.current_scope.resolve(name)
