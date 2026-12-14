"""
Generador de Código Objeto (Ensamblador MIPS32) a partir del TAC optimizado.
Produce secciones .data (cadenas y variables/arreglos) y .text (instrucciones
MIPS32 comentadas que mapean cada cuádruplo TAC a código máquina simbólico).
"""

from typing import Dict, List
from compiler.backend.tac import TACInstruction


def _is_int_literal(val: str) -> bool:
    try:
        int(val)
        return True
    except (ValueError, TypeError):
        return False


class MIPSCodeGenerator:
    """Traduce instrucciones TAC a código ensamblador MIPS32."""

    def __init__(self):
        self.data_lines: List[str] = []
        self.text_lines: List[str] = []
        self.strings: Dict[str, str] = {}
        self.variables: Dict[str, int] = {}  # nombre -> tamaño en palabras (1 o N para arreglos)
        self._str_counter = 0

    def _intern_string(self, s: str) -> str:
        if s not in self.strings:
            lbl = f"str_{self._str_counter}"
            self._str_counter += 1
            self.strings[s] = lbl
        return self.strings[s]

    def _ensure_var(self, name: str, size: int = 1) -> None:
        if not name or _is_int_literal(name) or name.startswith('"') or name.startswith("'"):
            return
        if name not in self.variables:
            self.variables[name] = size

    def _load_operand(self, op: str, reg: str) -> List[str]:
        if op.startswith('"'):
            lbl = self._intern_string(op)
            return [f"    la   {reg}, {lbl}"]
        if op.startswith("'") and len(op) >= 3:
            ascii_val = ord(op[1])
            return [f"    li   {reg}, {ascii_val}    # '{op[1]}'"]
        if _is_int_literal(op):
            return [f"    li   {reg}, {op}"]
        self._ensure_var(op)
        return [f"    lw   {reg}, var_{op}"]

    def generate(self, instructions: List[TACInstruction]) -> str:
        self.data_lines = [".data"]
        self.text_lines = [".text", ".globl main", ""]
        self.strings = {}
        self.variables = {}
        self._str_counter = 0

        pending_params: List[str] = []
        param_decl_idx = 0

        for ins in instructions:
            self.text_lines.append(f"    # TAC: {ins.format().strip()}")

            if ins.op == "func_begin":
                param_decl_idx = 0
                self.text_lines.append(f"{ins.result}:")
                self.text_lines.append("    addi $sp, $sp, -8")
                self.text_lines.append("    sw   $ra, 4($sp)")
                self.text_lines.append("    sw   $fp, 0($sp)")
                self.text_lines.append("    move $fp, $sp")

            elif ins.op == "func_end":
                self.text_lines.append(f"end_{ins.result}:")
                self.text_lines.append("    move $sp, $fp")
                self.text_lines.append("    lw   $fp, 0($sp)")
                self.text_lines.append("    lw   $ra, 4($sp)")
                self.text_lines.append("    addi $sp, $sp, 8")
                if ins.result == "main":
                    self.text_lines.append("    li   $v0, 10        # syscall exit")
                    self.text_lines.append("    syscall")
                else:
                    self.text_lines.append("    jr   $ra")
                self.text_lines.append("")

            elif ins.op == "param_decl":
                self._ensure_var(ins.result or "")
                if param_decl_idx < 4:
                    self.text_lines.append(f"    sw   $a{param_decl_idx}, var_{ins.result}")
                param_decl_idx += 1

            elif ins.op == "alloc":
                size = int(ins.arg1) if _is_int_literal(ins.arg1 or "") else 10
                self._ensure_var(ins.result or "", size=size)

            elif ins.op == "label":
                self.text_lines.append(f"{ins.result}:")

            elif ins.op == "goto":
                self.text_lines.append(f"    j    {ins.result}")

            elif ins.op == "if_false":
                self.text_lines.extend(self._load_operand(ins.arg1 or "0", "$t0"))
                self.text_lines.append(f"    beqz $t0, {ins.result}")

            elif ins.op == "if_true":
                self.text_lines.extend(self._load_operand(ins.arg1 or "0", "$t0"))
                self.text_lines.append(f"    bnez $t0, {ins.result}")

            elif ins.op == "assign":
                self._ensure_var(ins.result or "")
                self.text_lines.extend(self._load_operand(ins.arg1 or "0", "$t0"))
                self.text_lines.append(f"    sw   $t0, var_{ins.result}")

            elif ins.op == "array_load":
                self._ensure_var(ins.arg1 or "")
                self._ensure_var(ins.result or "")
                self.text_lines.extend(self._load_operand(ins.arg2 or "0", "$t1"))
                self.text_lines.append("    sll  $t1, $t1, 2")
                self.text_lines.append(f"    la   $t2, var_{ins.arg1}")
                self.text_lines.append("    add  $t2, $t2, $t1")
                self.text_lines.append("    lw   $t0, 0($t2)")
                self.text_lines.append(f"    sw   $t0, var_{ins.result}")

            elif ins.op == "array_store":
                self._ensure_var(ins.result or "")
                self.text_lines.extend(self._load_operand(ins.arg1 or "0", "$t1"))
                self.text_lines.append("    sll  $t1, $t1, 2")
                self.text_lines.append(f"    la   $t2, var_{ins.result}")
                self.text_lines.append("    add  $t2, $t2, $t1")
                self.text_lines.extend(self._load_operand(ins.arg2 or "0", "$t0"))
                self.text_lines.append("    sw   $t0, 0($t2)")

            elif ins.op == "unary":
                self._ensure_var(ins.result or "")
                self.text_lines.extend(self._load_operand(ins.arg2 or "0", "$t0"))
                if ins.arg1 == "-":
                    self.text_lines.append("    neg  $t0, $t0")
                elif ins.arg1 == "!":
                    self.text_lines.append("    seq  $t0, $t0, $zero")
                self.text_lines.append(f"    sw   $t0, var_{ins.result}")

            elif ins.op in ("+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">=", "&&", "||"):
                self._ensure_var(ins.result or "")
                self.text_lines.extend(self._load_operand(ins.arg1 or "0", "$t0"))
                self.text_lines.extend(self._load_operand(ins.arg2 or "0", "$t1"))
                mips_map = {
                    "+": "    add  $t2, $t0, $t1",
                    "-": "    sub  $t2, $t0, $t1",
                    "*": "    mul  $t2, $t0, $t1",
                    "/": "    div  $t0, $t1\n    mflo $t2",
                    "%": "    div  $t0, $t1\n    mfhi $t2",
                    "==": "    seq  $t2, $t0, $t1",
                    "!=": "    sne  $t2, $t0, $t1",
                    "<": "    slt  $t2, $t0, $t1",
                    "<=": "    sle  $t2, $t0, $t1",
                    ">": "    sgt  $t2, $t0, $t1",
                    ">=": "    sge  $t2, $t0, $t1",
                    "&&": "    and  $t2, $t0, $t1",
                    "||": "    or   $t2, $t0, $t1",
                }
                self.text_lines.append(mips_map[ins.op])
                self.text_lines.append(f"    sw   $t2, var_{ins.result}")

            elif ins.op == "param":
                pending_params.append(ins.arg1 or "0")

            elif ins.op == "call":
                for i, p in enumerate(pending_params[:4]):
                    self.text_lines.extend(self._load_operand(p, f"$a{i}"))
                pending_params.clear()
                if ins.arg1 == "printf":
                    self.text_lines.append("    li   $v0, 4         # syscall print_string (simulado)")
                    self.text_lines.append("    syscall")
                else:
                    self.text_lines.append(f"    jal  {ins.arg1}")
                if ins.result:
                    self._ensure_var(ins.result)
                    self.text_lines.append(f"    sw   $v0, var_{ins.result}")

            elif ins.op == "return":
                if ins.arg1 is not None:
                    self.text_lines.extend(self._load_operand(ins.arg1, "$v0"))

        # Construir sección .data al final cuando ya conocemos todas las variables y cadenas
        for s_val, lbl in self.strings.items():
            self.data_lines.append(f"    {lbl}: .asciiz {s_val}")
        for var_name, size in self.variables.items():
            if size > 1:
                self.data_lines.append(f"    var_{var_name}: .space {size * 4}")
            else:
                self.data_lines.append(f"    var_{var_name}: .word 0")
        self.data_lines.append("")

        return "\n".join(self.data_lines + self.text_lines)
