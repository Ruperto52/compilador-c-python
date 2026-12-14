"""
Representación Intermedia: Código de Tres Direcciones (TAC - Three-Address Code)
basado en cuádruplos (op, arg1, arg2, result).
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class TACInstruction:
    """Cuádruplo de Código de Tres Direcciones."""
    op: str
    arg1: Optional[str] = None
    arg2: Optional[str] = None
    result: Optional[str] = None

    def format(self) -> str:
        """Devuelve una representación legible tipo TAC."""
        if self.op == "label":
            return f"{self.result}:"
        if self.op == "func_begin":
            return f"FUNC_BEGIN {self.result}"
        if self.op == "func_end":
            return f"FUNC_END {self.result}"
        if self.op == "param_decl":
            return f"  PARAM_DECL {self.result}"
        if self.op == "alloc":
            return f"  ALLOC {self.result}[{self.arg1}]"
        if self.op == "goto":
            return f"  goto {self.result}"
        if self.op == "if_false":
            return f"  if_false {self.arg1} goto {self.result}"
        if self.op == "if_true":
            return f"  if_true {self.arg1} goto {self.result}"
        if self.op == "param":
            return f"  param {self.arg1}"
        if self.op == "call":
            if self.result:
                return f"  {self.result} = call {self.arg1}, {self.arg2}"
            return f"  call {self.arg1}, {self.arg2}"
        if self.op == "return":
            return f"  return {self.arg1}" if self.arg1 is not None else "  return"
        if self.op == "assign":
            return f"  {self.result} = {self.arg1}"
        if self.op == "array_load":
            return f"  {self.result} = {self.arg1}[{self.arg2}]"
        if self.op == "array_store":
            return f"  {self.result}[{self.arg1}] = {self.arg2}"
        if self.op == "unary":
            return f"  {self.result} = {self.arg1}{self.arg2}"
        if self.arg2 is not None:
            return f"  {self.result} = {self.arg1} {self.op} {self.arg2}"
        return f"  {self.op} {self.arg1 or ''} {self.result or ''}".strip()
