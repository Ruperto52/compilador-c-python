"""
Definición de excepciones y reportes de diagnóstico para las distintas
etapas del compilador (Léxico, Sintáctico, Semántico y Backend).
"""

from dataclasses import dataclass


@dataclass
class Diagnostic:
    """Representa un error o advertencia detectado durante la compilación."""
    stage: str          # 'Léxico', 'Sintáctico', 'Semántico', 'Backend'
    severity: str       # 'ERROR', 'WARNING'
    message: str
    line: int = 0
    column: int = 0

    def __str__(self) -> str:
        loc = f"Línea {self.line}, Col {self.column}" if self.line > 0 else "Global"
        return f"[{self.severity} - {self.stage}] ({loc}): {self.message}"


class CompilerError(Exception):
    """Excepción base del compilador."""
    def __init__(self, message: str, line: int = 0, column: int = 0, stage: str = "Compilador"):
        self.diagnostic = Diagnostic(
            stage=stage,
            severity="ERROR",
            message=message,
            line=line,
            column=column,
        )
        super().__init__(str(self.diagnostic))


class LexicalError(CompilerError):
    def __init__(self, message: str, line: int = 0, column: int = 0):
        super().__init__(message, line, column, stage="Léxico")


class SyntaxErrorC(CompilerError):
    def __init__(self, message: str, line: int = 0, column: int = 0):
        super().__init__(message, line, column, stage="Sintáctico")


class SemanticError(CompilerError):
    def __init__(self, message: str, line: int = 0, column: int = 0):
        super().__init__(message, line, column, stage="Semántico")
