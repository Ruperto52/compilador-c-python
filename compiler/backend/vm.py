"""
Máquina Virtual (Intérprete) para Código de Tres Direcciones (TAC).
Permite ejecutar el código compilado directamente dentro de la herramienta
para validar la salida estándar (printf) y los valores finales en memoria,
sin depender de ningún compilador externo.
"""

import re
from typing import Any, Dict, List, Optional, Tuple
from compiler.backend.tac import TACInstruction


class TACVirtualMachine:
    """Ejecuta instrucciones TAC con pila de llamadas (soporte para recursión)."""

    def __init__(self, max_steps: int = 50000):
        self.max_steps = max_steps

    def run(self, instructions: List[TACInstruction]) -> Tuple[str, int, Dict[str, Any]]:
        """
        Ejecuta desde 'main'.
        Retorna (stdout_text, exit_code, global_and_last_env).
        """
        # Indexar funciones y etiquetas
        func_bounds: Dict[str, Tuple[int, int]] = {}
        labels: Dict[str, int] = {}
        cur_func: Optional[str] = None
        cur_start = 0

        for i, ins in enumerate(instructions):
            if ins.op == "func_begin" and ins.result:
                cur_func = ins.result
                cur_start = i
            elif ins.op == "func_end" and cur_func:
                func_bounds[cur_func] = (cur_start, i)
                cur_func = None
            elif ins.op == "label" and ins.result:
                labels[ins.result] = i

        if "main" not in func_bounds:
            return "[VM] No se encontró la función 'main' para ejecutar.\n", -1, {}

        output: List[str] = []
        global_env: Dict[str, Any] = {}

        # Inicializar variables globales (fuera de funciones)
        in_func = False
        for ins in instructions:
            if ins.op == "func_begin":
                in_func = True
            elif ins.op == "func_end":
                in_func = False
            elif not in_func:
                if ins.op == "assign" and ins.result:
                    global_env[ins.result] = self._eval_val(ins.arg1, global_env)
                elif ins.op == "alloc" and ins.result:
                    sz = int(self._eval_val(ins.arg1, global_env) or 10)
                    global_env[ins.result] = [0] * max(1, sz)

        steps = 0

        def exec_function(fn_name: str, args: List[Any]) -> Any:
            nonlocal steps
            if fn_name not in func_bounds:
                raise RuntimeError(f"Función '{fn_name}' no definida en tiempo de ejecución.")

            start, end = func_bounds[fn_name]
            local_env: Dict[str, Any] = {}
            ip = start + 1
            param_idx = 0
            pending_params: List[Any] = []

            def get_var(name: Optional[str]) -> Any:
                if name is None:
                    return 0
                if name.startswith('"') and name.endswith('"'):
                    return bytes(name[1:-1], "utf-8").decode("unicode_escape")
                if name.startswith("'") and name.endswith("'"):
                    inner = bytes(name[1:-1], "utf-8").decode("unicode_escape")
                    return ord(inner[0]) if inner else 0
                try:
                    return int(name)
                except ValueError:
                    pass
                try:
                    return float(name)
                except ValueError:
                    pass
                if name in local_env:
                    return local_env[name]
                if name in global_env:
                    return global_env[name]
                return 0

            def set_var(name: str, val: Any) -> None:
                if name in global_env and name not in local_env:
                    global_env[name] = val
                else:
                    local_env[name] = val

            while ip <= end:
                steps += 1
                if steps > self.max_steps:
                    raise RuntimeError("Límite de pasos de ejecución excedido (posible ciclo infinito).")

                ins = instructions[ip]
                op = ins.op

                if op == "param_decl" and ins.result:
                    val = args[param_idx] if param_idx < len(args) else 0
                    local_env[ins.result] = val
                    param_idx += 1
                elif op == "alloc" and ins.result:
                    sz = int(get_var(ins.arg1))
                    local_env[ins.result] = [0] * max(1, sz)
                elif op == "assign" and ins.result:
                    set_var(ins.result, get_var(ins.arg1))
                elif op == "array_load" and ins.result and ins.arg1:
                    arr = get_var(ins.arg1)
                    idx = int(get_var(ins.arg2))
                    if isinstance(arr, list) and 0 <= idx < len(arr):
                        set_var(ins.result, arr[idx])
                    else:
                        set_var(ins.result, 0)
                elif op == "array_store" and ins.result:
                    arr = get_var(ins.result)
                    idx = int(get_var(ins.arg1))
                    val = get_var(ins.arg2)
                    if isinstance(arr, list) and 0 <= idx < len(arr):
                        arr[idx] = val
                elif op == "unary" and ins.result:
                    v = get_var(ins.arg2)
                    if ins.arg1 == "-":
                        set_var(ins.result, -v)
                    elif ins.arg1 == "!":
                        set_var(ins.result, 1 if not v else 0)
                    elif ins.arg1 == "~":
                        set_var(ins.result, ~int(v))
                elif op in ("+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">=", "&&", "||", "&", "|", "^", "<<", ">>"):
                    a = get_var(ins.arg1)
                    b = get_var(ins.arg2)
                    res = self._apply_binop(op, a, b)
                    if ins.result:
                        set_var(ins.result, res)
                elif op == "goto" and ins.result:
                    ip = labels[ins.result]
                    continue
                elif op == "if_false" and ins.result:
                    if not get_var(ins.arg1):
                        ip = labels[ins.result]
                        continue
                elif op == "if_true" and ins.result:
                    if get_var(ins.arg1):
                        ip = labels[ins.result]
                        continue
                elif op == "param":
                    pending_params.append(get_var(ins.arg1))
                elif op == "call":
                    callee = ins.arg1 or ""
                    argc = int(ins.arg2 or "0")
                    call_args = pending_params[-argc:] if argc > 0 else []
                    if argc > 0:
                        pending_params = pending_params[:-argc]
                    ret_val = self._handle_builtin(callee, call_args, output)
                    if ret_val is None:
                        ret_val = exec_function(callee, call_args)
                    if ins.result:
                        set_var(ins.result, ret_val)
                elif op == "return":
                    if fn_name == "main":
                        # Guardar snapshot de variables locales de main para inspección
                        for k, v in local_env.items():
                            if not k.startswith("t"):
                                global_env[f"main.{k}"] = v
                    return get_var(ins.arg1) if ins.arg1 is not None else 0

                ip += 1

            return 0

        try:
            exit_code = exec_function("main", [])
            return "".join(output), int(exit_code or 0), global_env
        except Exception as exc:
            return "".join(output) + f"\n[Error en tiempo de ejecución]: {exc}\n", -1, global_env

    def _eval_val(self, token: Optional[str], env: Dict[str, Any]) -> Any:
        if token is None:
            return 0
        try:
            return int(token)
        except ValueError:
            try:
                return float(token)
            except ValueError:
                return env.get(token, 0)

    def _apply_binop(self, op: str, a: Any, b: Any) -> Any:
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                raise ZeroDivisionError("División entre cero en tiempo de ejecución.")
            return a // b if isinstance(a, int) and isinstance(b, int) else a / b
        if op == "%":
            return int(a) % int(b)
        if op == "==":
            return 1 if a == b else 0
        if op == "!=":
            return 1 if a != b else 0
        if op == "<":
            return 1 if a < b else 0
        if op == "<=":
            return 1 if a <= b else 0
        if op == ">":
            return 1 if a > b else 0
        if op == ">=":
            return 1 if a >= b else 0
        if op == "&&":
            return 1 if (a and b) else 0
        if op == "||":
            return 1 if (a or b) else 0
        if op == "&":
            return int(a) & int(b)
        if op == "|":
            return int(a) | int(b)
        if op == "^":
            return int(a) ^ int(b)
        if op == "<<":
            return int(a) << int(b)
        if op == ">>":
            return int(a) >> int(b)
        return 0

    def _handle_builtin(self, name: str, args: List[Any], output: List[str]) -> Optional[Any]:
        if name == "printf":
            if not args:
                return 0
            fmt = str(args[0])
            rest = list(args[1:])
            idx = 0

            def repl(match: re.Match) -> str:
                nonlocal idx
                spec = match.group(0)
                if spec == "%%":
                    return "%"
                if idx >= len(rest):
                    return spec
                val = rest[idx]
                idx += 1
                if spec.endswith(("d", "i")):
                    return str(int(val))
                if spec.endswith("f"):
                    return f"{float(val):.2f}"
                if spec.endswith("c"):
                    return chr(int(val)) if isinstance(val, int) else str(val)[0]
                return str(val)

            formatted = re.sub(r"%(?:\.\d+)?[diufcs%]", repl, fmt)
            output.append(formatted)
            return len(formatted)

        if name == "puts":
            txt = str(args[0]) if args else ""
            output.append(txt + "\n")
            return 0
        if name == "putchar":
            ch = chr(int(args[0])) if args else ""
            output.append(ch)
            return 0
        if name == "abs":
            return abs(args[0]) if args else 0
        if name == "sqrt":
            import math
            return math.sqrt(float(args[0])) if args else 0.0
        if name == "pow":
            return pow(args[0], args[1]) if len(args) >= 2 else 0.0
        return None
