"""
Optimizador de Código Intermedio (TAC).
Aplica optimizaciones clásicas por pasadas iterativas y registra un historial
detallado de cada transformación para visualizarla en la interfaz gráfica:
  1. Plegado de constantes (Constant Folding)
  2. Simplificación algebraica (Algebraic Simplification)
  3. Propagación de constantes y copias dentro de bloques básicos
  4. Eliminación de código muerto (Dead Code Elimination)
"""

from copy import deepcopy
from typing import Dict, List, Optional, Set, Tuple
from compiler.backend.tac import TACInstruction


def _parse_number(val: Optional[str]) -> Optional[float]:
    if val is None:
        return None
    try:
        if "." in val or "e" in val.lower():
            return float(val)
        return int(val)
    except ValueError:
        return None


def _fmt_num(val: float) -> str:
    if isinstance(val, int) or (isinstance(val, float) and val.is_integer()):
        return str(int(val))
    return f"{val:.6g}"


class TACOptimizer:
    """Ejecuta pasadas de optimización sobre una lista de instrucciones TAC."""

    def __init__(self):
        self.logs: List[str] = []

    def optimize(self, instructions: List[TACInstruction], max_passes: int = 4) -> Tuple[List[TACInstruction], List[str]]:
        self.logs = []
        current = deepcopy(instructions)

        for p in range(1, max_passes + 1):
            changed = False
            current, c1 = self._constant_folding_and_algebraic(current, p)
            current, c2 = self._constant_propagation(current, p)
            current, c3 = self._dead_code_elimination(current, p)
            changed = c1 or c2 or c3
            if not changed:
                break

        if not self.logs:
            self.logs.append("No se encontraron oportunidades adicionales de optimización.")
        return current, self.logs

    def _constant_folding_and_algebraic(
        self, instrs: List[TACInstruction], pass_num: int
    ) -> Tuple[List[TACInstruction], bool]:
        changed = False
        out: List[TACInstruction] = []

        for idx, ins in enumerate(instrs):
            op = ins.op
            if op in ("+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">=", "&&", "||"):
                n1 = _parse_number(ins.arg1)
                n2 = _parse_number(ins.arg2)

                # 1. Plegado de constantes
                if n1 is not None and n2 is not None:
                    res_val: Optional[float] = None
                    if op == "+":
                        res_val = n1 + n2
                    elif op == "-":
                        res_val = n1 - n2
                    elif op == "*":
                        res_val = n1 * n2
                    elif op == "/" and n2 != 0:
                        res_val = int(n1 // n2) if isinstance(n1, int) and isinstance(n2, int) else n1 / n2
                    elif op == "%" and n2 != 0 and isinstance(n1, int) and isinstance(n2, int):
                        res_val = n1 % n2
                    elif op == "==":
                        res_val = 1 if n1 == n2 else 0
                    elif op == "!=":
                        res_val = 1 if n1 != n2 else 0
                    elif op == "<":
                        res_val = 1 if n1 < n2 else 0
                    elif op == "<=":
                        res_val = 1 if n1 <= n2 else 0
                    elif op == ">":
                        res_val = 1 if n1 > n2 else 0
                    elif op == ">=":
                        res_val = 1 if n1 >= n2 else 0
                    elif op == "&&":
                        res_val = 1 if (n1 != 0 and n2 != 0) else 0
                    elif op == "||":
                        res_val = 1 if (n1 != 0 or n2 != 0) else 0

                    if res_val is not None:
                        new_ins = TACInstruction("assign", arg1=_fmt_num(res_val), result=ins.result)
                        self.logs.append(
                            f"[Pasada {pass_num} - Constant Folding] #{idx}: {ins.format().strip()}  ==>  {new_ins.format().strip()}"
                        )
                        out.append(new_ins)
                        changed = True
                        continue

                # 2. Simplificación algebraica
                if op == "+" and n2 == 0:
                    new_ins = TACInstruction("assign", arg1=ins.arg1, result=ins.result)
                    self.logs.append(
                        f"[Pasada {pass_num} - Simplificación Algebraica] #{idx}: {ins.format().strip()}  ==>  {new_ins.format().strip()}"
                    )
                    out.append(new_ins)
                    changed = True
                    continue
                if op == "+" and n1 == 0:
                    new_ins = TACInstruction("assign", arg1=ins.arg2, result=ins.result)
                    self.logs.append(
                        f"[Pasada {pass_num} - Simplificación Algebraica] #{idx}: {ins.format().strip()}  ==>  {new_ins.format().strip()}"
                    )
                    out.append(new_ins)
                    changed = True
                    continue
                if op == "-" and n2 == 0:
                    new_ins = TACInstruction("assign", arg1=ins.arg1, result=ins.result)
                    self.logs.append(
                        f"[Pasada {pass_num} - Simplificación Algebraica] #{idx}: {ins.format().strip()}  ==>  {new_ins.format().strip()}"
                    )
                    out.append(new_ins)
                    changed = True
                    continue
                if op == "*" and (n1 == 0 or n2 == 0):
                    new_ins = TACInstruction("assign", arg1="0", result=ins.result)
                    self.logs.append(
                        f"[Pasada {pass_num} - Simplificación Algebraica] #{idx}: {ins.format().strip()}  ==>  {new_ins.format().strip()}"
                    )
                    out.append(new_ins)
                    changed = True
                    continue
                if op == "*" and n2 == 1:
                    new_ins = TACInstruction("assign", arg1=ins.arg1, result=ins.result)
                    self.logs.append(
                        f"[Pasada {pass_num} - Simplificación Algebraica] #{idx}: {ins.format().strip()}  ==>  {new_ins.format().strip()}"
                    )
                    out.append(new_ins)
                    changed = True
                    continue
                if op == "*" and n1 == 1:
                    new_ins = TACInstruction("assign", arg1=ins.arg2, result=ins.result)
                    self.logs.append(
                        f"[Pasada {pass_num} - Simplificación Algebraica] #{idx}: {ins.format().strip()}  ==>  {new_ins.format().strip()}"
                    )
                    out.append(new_ins)
                    changed = True
                    continue
                if op == "/" and n2 == 1:
                    new_ins = TACInstruction("assign", arg1=ins.arg1, result=ins.result)
                    self.logs.append(
                        f"[Pasada {pass_num} - Simplificación Algebraica] #{idx}: {ins.format().strip()}  ==>  {new_ins.format().strip()}"
                    )
                    out.append(new_ins)
                    changed = True
                    continue

            out.append(ins)

        return out, changed

    def _constant_propagation(
        self, instrs: List[TACInstruction], pass_num: int
    ) -> Tuple[List[TACInstruction], bool]:
        """Propaga constantes conocidas dentro de cada bloque básico."""
        changed = False
        const_map: Dict[str, str] = {}
        out: List[TACInstruction] = []

        for idx, ins in enumerate(instrs):
            # Al cruzar fronteras de bloque básico, limpiamos el mapa por seguridad
            if ins.op in ("label", "func_begin", "func_end", "goto", "if_false", "if_true"):
                if ins.op in ("if_false", "if_true") and ins.arg1 in const_map:
                    old = ins.format().strip()
                    ins = TACInstruction(ins.op, arg1=const_map[ins.arg1], arg2=ins.arg2, result=ins.result)
                    self.logs.append(
                        f"[Pasada {pass_num} - Propagación de Constantes] #{idx}: {old}  ==>  {ins.format().strip()}"
                    )
                    changed = True
                const_map.clear()
                out.append(ins)
                continue

            new_arg1 = ins.arg1
            new_arg2 = ins.arg2
            modified = False

            if ins.op != "array_load" and new_arg1 in const_map:
                new_arg1 = const_map[new_arg1]
                modified = True
            if ins.op != "unary" and new_arg2 in const_map:
                new_arg2 = const_map[new_arg2]
                modified = True
            elif ins.op == "unary" and new_arg2 in const_map:
                new_arg2 = const_map[new_arg2]
                modified = True

            new_ins = TACInstruction(ins.op, arg1=new_arg1, arg2=new_arg2, result=ins.result)
            if modified:
                self.logs.append(
                    f"[Pasada {pass_num} - Propagación de Constantes] #{idx}: {ins.format().strip()}  ==>  {new_ins.format().strip()}"
                )
                changed = True

            # Actualizar mapa de constantes
            if new_ins.op == "assign" and new_ins.result and _parse_number(new_ins.arg1) is not None:
                const_map[new_ins.result] = new_ins.arg1
            elif new_ins.result and new_ins.op not in ("array_store", "param"):
                # Si la variable se reasigna con algo no constante, invalidarla
                const_map.pop(new_ins.result, None)

            if new_ins.op == "call":
                # Una llamada puede modificar variables globales
                for k in list(const_map.keys()):
                    if not k.startswith("t"):
                        const_map.pop(k, None)

            out.append(new_ins)

        return out, changed

    def _dead_code_elimination(
        self, instrs: List[TACInstruction], pass_num: int
    ) -> Tuple[List[TACInstruction], bool]:
        """Elimina temporales nunca leídos y saltos condicionales constantes."""
        changed = False
        used_vars: Set[str] = set()

        for ins in instrs:
            if ins.op in ("assign", "+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">=", "&&", "||", "&", "|", "^", "<<", ">>"):
                if ins.arg1:
                    used_vars.add(ins.arg1)
                if ins.arg2:
                    used_vars.add(ins.arg2)
            elif ins.op in ("if_false", "if_true", "param", "return", "alloc"):
                if ins.arg1:
                    used_vars.add(ins.arg1)
            elif ins.op == "unary":
                if ins.arg2:
                    used_vars.add(ins.arg2)
            elif ins.op == "array_load":
                if ins.arg1:
                    used_vars.add(ins.arg1)
                if ins.arg2:
                    used_vars.add(ins.arg2)
            elif ins.op == "array_store":
                if ins.arg1:
                    used_vars.add(ins.arg1)
                if ins.arg2:
                    used_vars.add(ins.arg2)

        out: List[TACInstruction] = []
        for idx, ins in enumerate(instrs):
            # Eliminar asignaciones a temporales t_k que jamás se leen (si no es call con efectos)
            if (
                ins.result
                and ins.result.startswith("t")
                and ins.result not in used_vars
                and ins.op not in ("call", "label", "func_begin", "func_end", "param_decl")
            ):
                self.logs.append(
                    f"[Pasada {pass_num} - Código Muerto (DCE)] #{idx}: Eliminada instrucción sin uso '{ins.format().strip()}'"
                )
                changed = True
                continue

            # Eliminar saltos condicionales con condición constante conocida
            if ins.op == "if_false" and _parse_number(ins.arg1) is not None:
                val = _parse_number(ins.arg1)
                if val != 0:
                    self.logs.append(
                        f"[Pasada {pass_num} - Código Muerto (DCE)] #{idx}: Salto nunca tomado eliminado '{ins.format().strip()}'"
                    )
                    changed = True
                    continue
                else:
                    new_ins = TACInstruction("goto", result=ins.result)
                    self.logs.append(
                        f"[Pasada {pass_num} - Código Muerto (DCE)] #{idx}: '{ins.format().strip()}'  ==>  '{new_ins.format().strip()}'"
                    )
                    out.append(new_ins)
                    changed = True
                    continue

            out.append(ins)

        return out, changed
