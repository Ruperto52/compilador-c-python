"""
Generador de Código Intermedio (IR Generator).
Traduce el Árbol de Sintaxis Abstracta (AST) validado a una secuencia
de instrucciones de Código de Tres Direcciones (TAC).
"""

from typing import List, Optional, Tuple
from compiler.backend.tac import TACInstruction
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


class IRGenerator:
    """Recorre el AST y emite instrucciones TAC."""

    def __init__(self):
        self.instructions: List[TACInstruction] = []
        self._temp_count = 0
        self._label_count = 0
        self._break_stack: List[str] = []
        self._continue_stack: List[str] = []

    def _new_temp(self) -> str:
        name = f"t{self._temp_count}"
        self._temp_count += 1
        return name

    def _new_label(self, prefix: str = "L") -> str:
        name = f"{prefix}{self._label_count}"
        self._label_count += 1
        return name

    def _emit(
        self,
        op: str,
        arg1: Optional[str] = None,
        arg2: Optional[str] = None,
        result: Optional[str] = None,
    ) -> None:
        self.instructions.append(TACInstruction(op=op, arg1=arg1, arg2=arg2, result=result))

    def generate(self, program: Program) -> List[TACInstruction]:
        self.instructions = []
        self._temp_count = 0
        self._label_count = 0
        self._break_stack = []
        self._continue_stack = []

        for decl in program.declarations:
            self._gen(decl)

        return self.instructions

    def _gen(self, node: ASTNode) -> Optional[str]:
        method_name = f"_gen_{node.__class__.__name__}"
        visitor = getattr(self, method_name, self._gen_default)
        return visitor(node)

    def _gen_default(self, node: ASTNode) -> Optional[str]:
        return None

    def _gen_FunctionDecl(self, node: FunctionDecl) -> None:
        if node.body is None:
            return  # Prototipo sin cuerpo
        self._emit("func_begin", result=node.name)
        for p in node.params:
            if p.name:
                self._emit("param_decl", result=p.name)
        self._gen(node.body)
        # Asegurar retorno implícito al final de la función
        if not self.instructions or self.instructions[-1].op != "return":
            self._emit("return", arg1="0" if node.return_type != "void" else None)
        self._emit("func_end", result=node.name)

    def _gen_Block(self, node: Block) -> None:
        for stmt in node.statements:
            self._gen(stmt)

    def _gen_VarDecl(self, node: VarDecl) -> None:
        for item in node.items:
            if item.is_array:
                size_str = "10"
                if item.array_size is not None:
                    size_str = self._gen(item.array_size) or "10"
                elif isinstance(item.initializer, ArrayInit):
                    size_str = str(len(item.initializer.elements))
                self._emit("alloc", arg1=size_str, result=item.name)
                if isinstance(item.initializer, ArrayInit):
                    for idx, elem in enumerate(item.initializer.elements):
                        val = self._gen(elem)
                        self._emit("array_store", arg1=str(idx), arg2=val, result=item.name)
            elif item.initializer is not None:
                val = self._gen(item.initializer)
                self._emit("assign", arg1=val, result=item.name)

    def _gen_IfStmt(self, node: IfStmt) -> None:
        cond = self._gen(node.condition)
        else_lbl = self._new_label("L_else_")
        end_lbl = self._new_label("L_endif_")

        if node.else_branch is not None:
            self._emit("if_false", arg1=cond, result=else_lbl)
            self._gen(node.then_branch)
            self._emit("goto", result=end_lbl)
            self._emit("label", result=else_lbl)
            self._gen(node.else_branch)
            self._emit("label", result=end_lbl)
        else:
            self._emit("if_false", arg1=cond, result=end_lbl)
            self._gen(node.then_branch)
            self._emit("label", result=end_lbl)

    def _gen_WhileStmt(self, node: WhileStmt) -> None:
        start_lbl = self._new_label("L_while_")
        end_lbl = self._new_label("L_endwhile_")

        self._break_stack.append(end_lbl)
        self._continue_stack.append(start_lbl)

        self._emit("label", result=start_lbl)
        cond = self._gen(node.condition)
        self._emit("if_false", arg1=cond, result=end_lbl)
        self._gen(node.body)
        self._emit("goto", result=start_lbl)
        self._emit("label", result=end_lbl)

        self._break_stack.pop()
        self._continue_stack.pop()

    def _gen_DoWhileStmt(self, node: DoWhileStmt) -> None:
        start_lbl = self._new_label("L_do_")
        cond_lbl = self._new_label("L_docond_")
        end_lbl = self._new_label("L_enddo_")

        self._break_stack.append(end_lbl)
        self._continue_stack.append(cond_lbl)

        self._emit("label", result=start_lbl)
        self._gen(node.body)
        self._emit("label", result=cond_lbl)
        cond = self._gen(node.condition)
        self._emit("if_true", arg1=cond, result=start_lbl)
        self._emit("label", result=end_lbl)

        self._break_stack.pop()
        self._continue_stack.pop()

    def _gen_ForStmt(self, node: ForStmt) -> None:
        if node.init is not None:
            self._gen(node.init)

        start_lbl = self._new_label("L_for_")
        incr_lbl = self._new_label("L_forincr_")
        end_lbl = self._new_label("L_endfor_")

        self._break_stack.append(end_lbl)
        self._continue_stack.append(incr_lbl)

        self._emit("label", result=start_lbl)
        if node.condition is not None:
            cond = self._gen(node.condition)
            self._emit("if_false", arg1=cond, result=end_lbl)
        self._gen(node.body)
        self._emit("label", result=incr_lbl)
        if node.increment is not None:
            self._gen(node.increment)
        self._emit("goto", result=start_lbl)
        self._emit("label", result=end_lbl)

        self._break_stack.pop()
        self._continue_stack.pop()

    def _gen_SwitchStmt(self, node: SwitchStmt) -> None:
        expr_val = self._gen(node.expr)
        end_lbl = self._new_label("L_endswitch_")
        self._break_stack.append(end_lbl)

        case_labels: List[Tuple[str, object]] = []
        default_lbl: Optional[str] = None

        for c in node.cases:
            lbl = self._new_label("L_case_")
            case_labels.append((lbl, c))
            if c.value is None:
                default_lbl = lbl
            else:
                c_val = self._gen(c.value)
                tmp = self._new_temp()
                self._emit("==", arg1=expr_val, arg2=c_val, result=tmp)
                self._emit("if_true", arg1=tmp, result=lbl)

        self._emit("goto", result=default_lbl or end_lbl)

        for lbl, c in case_labels:
            self._emit("label", result=lbl)
            for st in c.statements:
                self._gen(st)

        self._emit("label", result=end_lbl)
        self._break_stack.pop()

    def _gen_BreakStmt(self, node: BreakStmt) -> None:
        if self._break_stack:
            self._emit("goto", result=self._break_stack[-1])

    def _gen_ContinueStmt(self, node: ContinueStmt) -> None:
        if self._continue_stack:
            self._emit("goto", result=self._continue_stack[-1])

    def _gen_ReturnStmt(self, node: ReturnStmt) -> None:
        if node.value is not None:
            val = self._gen(node.value)
            self._emit("return", arg1=val)
        else:
            self._emit("return")

    def _gen_ExprStmt(self, node: ExprStmt) -> None:
        if node.expr is not None:
            self._gen(node.expr)

    def _gen_AssignExpr(self, node: AssignExpr) -> str:
        rhs = self._gen(node.value)

        if isinstance(node.target, Identifier):
            name = node.target.name
            if node.op == "=":
                self._emit("assign", arg1=rhs, result=name)
            else:
                bin_op = node.op[0]  # '+', '-', '*', '/', '%'
                tmp = self._new_temp()
                self._emit(bin_op, arg1=name, arg2=rhs, result=tmp)
                self._emit("assign", arg1=tmp, result=name)
            return name

        if isinstance(node.target, ArrayAccess):
            idx = self._gen(node.target.index)
            if node.op == "=":
                self._emit("array_store", arg1=idx, arg2=rhs, result=node.target.name)
            else:
                bin_op = node.op[0]
                cur = self._new_temp()
                self._emit("array_load", arg1=node.target.name, arg2=idx, result=cur)
                tmp = self._new_temp()
                self._emit(bin_op, arg1=cur, arg2=rhs, result=tmp)
                self._emit("array_store", arg1=idx, arg2=tmp, result=node.target.name)
            return rhs or "0"

        return rhs or "0"

    def _gen_BinaryOp(self, node: BinaryOp) -> str:
        left = self._gen(node.left)
        right = self._gen(node.right)
        tmp = self._new_temp()
        self._emit(node.op, arg1=left, arg2=right, result=tmp)
        return tmp

    def _gen_UnaryOp(self, node: UnaryOp) -> str:
        if node.op in ("++", "--") and isinstance(node.operand, Identifier):
            name = node.operand.name
            arith = "+" if node.op == "++" else "-"
            if node.is_postfix:
                old_tmp = self._new_temp()
                self._emit("assign", arg1=name, result=old_tmp)
                new_tmp = self._new_temp()
                self._emit(arith, arg1=name, arg2="1", result=new_tmp)
                self._emit("assign", arg1=new_tmp, result=name)
                return old_tmp
            else:
                new_tmp = self._new_temp()
                self._emit(arith, arg1=name, arg2="1", result=new_tmp)
                self._emit("assign", arg1=new_tmp, result=name)
                return name

        val = self._gen(node.operand)
        if node.op == "+":
            return val or "0"
        tmp = self._new_temp()
        self._emit("unary", arg1=node.op, arg2=val, result=tmp)
        return tmp

    def _gen_TernaryOp(self, node: TernaryOp) -> str:
        cond = self._gen(node.condition)
        res = self._new_temp()
        false_lbl = self._new_label("L_tern_f_")
        end_lbl = self._new_label("L_tern_end_")

        self._emit("if_false", arg1=cond, result=false_lbl)
        t_val = self._gen(node.true_expr)
        self._emit("assign", arg1=t_val, result=res)
        self._emit("goto", result=end_lbl)
        self._emit("label", result=false_lbl)
        f_val = self._gen(node.false_expr)
        self._emit("assign", arg1=f_val, result=res)
        self._emit("label", result=end_lbl)
        return res

    def _gen_CastExpr(self, node: CastExpr) -> str:
        return self._gen(node.expr) or "0"

    def _gen_CallExpr(self, node: CallExpr) -> str:
        arg_vals = [self._gen(a) for a in node.args]
        for av in arg_vals:
            self._emit("param", arg1=av)
        res = self._new_temp()
        self._emit("call", arg1=node.callee, arg2=str(len(arg_vals)), result=res)
        return res

    def _gen_ArrayAccess(self, node: ArrayAccess) -> str:
        idx = self._gen(node.index)
        tmp = self._new_temp()
        self._emit("array_load", arg1=node.name, arg2=idx, result=tmp)
        return tmp

    def _gen_Identifier(self, node: Identifier) -> str:
        return node.name

    def _gen_Literal(self, node: Literal) -> str:
        if node.lit_type == "string":
            return f'"{node.value}"'
        if node.lit_type == "char":
            return f"'{node.value}'"
        return str(node.value)
