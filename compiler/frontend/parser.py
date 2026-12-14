"""
Analizador Sintáctico (Parser) Descendente Recursivo para lenguaje C.
Construye el Árbol de Sintaxis Abstracta (AST) respetando la precedencia
de operadores de C y aplicando recuperación de errores en modo pánico.
"""

from typing import List, Optional, Tuple
from compiler.errors import Diagnostic, SyntaxErrorC
from compiler.frontend.ast_nodes import (
    ArrayAccess,
    ArrayInit,
    AssignExpr,
    ASTNode,
    BinaryOp,
    Block,
    BreakStmt,
    CallExpr,
    CaseClause,
    CastExpr,
    ContinueStmt,
    DoWhileStmt,
    ExprStmt,
    ForStmt,
    FunctionDecl,
    Identifier,
    IfStmt,
    Literal,
    Param,
    Program,
    ReturnStmt,
    SwitchStmt,
    TernaryOp,
    UnaryOp,
    VarDecl,
    VarDeclItem,
    WhileStmt,
)
from compiler.frontend.tokens import TYPE_KEYWORDS, TYPE_QUALIFIERS, Token, TokenType


class Parser:
    """Parser descendente recursivo para un subconjunto amplio de C."""

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
        self.diagnostics: List[Diagnostic] = []

    def _current(self) -> Token:
        if self.pos >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[self.pos]

    def _peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def _advance(self) -> Token:
        tok = self._current()
        if tok.type != TokenType.EOF:
            self.pos += 1
        return tok

    def _match(self, *types: TokenType) -> bool:
        if self._current().type in types:
            self._advance()
            return True
        return False

    def _expect(self, tok_type: TokenType, message: str) -> Token:
        if self._current().type == tok_type:
            return self._advance()
        tok = self._current()
        err = SyntaxErrorC(
            f"{message} (se encontró '{tok.lexeme}' [{tok.type.name}])",
            tok.line,
            tok.column,
        )
        self.diagnostics.append(err.diagnostic)
        raise err

    def _synchronize(self) -> None:
        """Recuperación de errores en modo pánico hasta el siguiente ';' o '}'."""
        self._advance()
        while self._current().type != TokenType.EOF:
            if self._peek(-1).type == TokenType.SEMICOLON:
                return
            if self._current().type in (
                TokenType.KW_INT,
                TokenType.KW_FLOAT,
                TokenType.KW_DOUBLE,
                TokenType.KW_CHAR,
                TokenType.KW_VOID,
                TokenType.KW_IF,
                TokenType.KW_WHILE,
                TokenType.KW_FOR,
                TokenType.KW_RETURN,
                TokenType.RBRACE,
            ):
                return
            self._advance()

    def _is_type_start(self, offset: int = 0) -> bool:
        t = self._peek(offset).type
        return t in TYPE_KEYWORDS or t in TYPE_QUALIFIERS

    def _parse_type_specifier(self) -> Tuple[str, bool]:
        """Lee calificadores (const, unsigned, long, short) y tipo base."""
        is_const = False
        parts: List[str] = []
        while self._current().type in TYPE_QUALIFIERS:
            tok = self._advance()
            if tok.type == TokenType.KW_CONST:
                is_const = True
            else:
                parts.append(tok.lexeme)

        if self._current().type in TYPE_KEYWORDS:
            parts.append(self._advance().lexeme)
        elif parts:
            # En C, 'unsigned' o 'long' sin tipo base implica 'int'
            parts.append("int")
        else:
            tok = self._current()
            err = SyntaxErrorC(f"Se esperaba un tipo de dato, se encontró '{tok.lexeme}'", tok.line, tok.column)
            self.diagnostics.append(err.diagnostic)
            raise err

        return " ".join(parts), is_const

    def parse(self) -> Tuple[Program, List[Diagnostic]]:
        """Punto de entrada del análisis sintáctico."""
        self.diagnostics = []
        declarations: List[ASTNode] = []

        while self._current().type != TokenType.EOF:
            try:
                decl = self._parse_top_level()
                if decl is not None:
                    declarations.append(decl)
            except SyntaxErrorC:
                self._synchronize()

        return Program(line=1, column=1, declarations=declarations), self.diagnostics

    def _parse_top_level(self) -> Optional[ASTNode]:
        if self._match(TokenType.SEMICOLON):
            return None

        start_tok = self._current()
        base_type, is_const = self._parse_type_specifier()

        # Puntero opcional en el tipo de retorno o variable
        is_ptr = self._match(TokenType.STAR)
        name_tok = self._expect(TokenType.IDENTIFIER, "Se esperaba un identificador")

        # ¿Es función (lleva '(')?
        if self._current().type == TokenType.LPAREN:
            return self._parse_function_decl(
                base_type + ("*" if is_ptr else ""), name_tok
            )

        # Es declaración de variable(s) global(es)
        return self._parse_var_decl_rest(base_type, is_const, name_tok, is_ptr, start_tok)

    def _parse_function_decl(self, return_type: str, name_tok: Token) -> FunctionDecl:
        self._expect(TokenType.LPAREN, "Se esperaba '('")
        params: List[Param] = []

        if self._current().type != TokenType.RPAREN:
            if self._current().type == TokenType.KW_VOID and self._peek().type == TokenType.RPAREN:
                self._advance()
            else:
                while True:
                    p_tok = self._current()
                    p_type, _ = self._parse_type_specifier()
                    p_ptr = self._match(TokenType.STAR)
                    p_name = ""
                    if self._current().type == TokenType.IDENTIFIER:
                        p_name = self._advance().lexeme
                    p_arr = False
                    if self._match(TokenType.LBRACKET):
                        if self._current().type != TokenType.RBRACKET:
                            self._parse_expression()
                        self._expect(TokenType.RBRACKET, "Se esperaba ']'")
                        p_arr = True
                    params.append(
                        Param(
                            line=p_tok.line,
                            column=p_tok.column,
                            param_type=p_type,
                            name=p_name,
                            is_array=p_arr,
                            is_pointer=p_ptr,
                        )
                    )
                    if not self._match(TokenType.COMMA):
                        break

        self._expect(TokenType.RPAREN, "Se esperaba ')'")

        body: Optional[Block] = None
        if self._current().type == TokenType.LBRACE:
            body = self._parse_block()
        else:
            self._expect(TokenType.SEMICOLON, "Se esperaba ';' o '{' después de la cabecera de función")

        return FunctionDecl(
            line=name_tok.line,
            column=name_tok.column,
            return_type=return_type,
            name=name_tok.lexeme,
            params=params,
            body=body,
        )

    def _parse_var_decl_rest(
        self,
        base_type: str,
        is_const: bool,
        first_name: Token,
        first_ptr: bool,
        start_tok: Token,
        consume_semicolon: bool = True,
    ) -> VarDecl:
        items: List[VarDeclItem] = []

        def parse_item(name_tok: Token, is_ptr: bool) -> VarDeclItem:
            is_array = False
            array_size: Optional[ASTNode] = None
            if self._match(TokenType.LBRACKET):
                is_array = True
                if self._current().type != TokenType.RBRACKET:
                    array_size = self._parse_expression()
                self._expect(TokenType.RBRACKET, "Se esperaba ']'")

            init: Optional[ASTNode] = None
            if self._match(TokenType.ASSIGN):
                if self._current().type == TokenType.LBRACE:
                    init = self._parse_array_init()
                else:
                    init = self._parse_assignment()

            return VarDeclItem(
                line=name_tok.line,
                column=name_tok.column,
                name=name_tok.lexeme,
                is_pointer=is_ptr,
                is_array=is_array,
                array_size=array_size,
                initializer=init,
            )

        items.append(parse_item(first_name, first_ptr))

        while self._match(TokenType.COMMA):
            ptr = self._match(TokenType.STAR)
            ntok = self._expect(TokenType.IDENTIFIER, "Se esperaba identificador después de ','")
            items.append(parse_item(ntok, ptr))

        if consume_semicolon:
            self._expect(TokenType.SEMICOLON, "Se esperaba ';' al final de la declaración")

        return VarDecl(
            line=start_tok.line,
            column=start_tok.column,
            var_type=base_type,
            is_const=is_const,
            items=items,
        )

    def _parse_array_init(self) -> ArrayInit:
        tok = self._expect(TokenType.LBRACE, "Se esperaba '{'")
        elements: List[ASTNode] = []
        if self._current().type != TokenType.RBRACE:
            elements.append(self._parse_assignment())
            while self._match(TokenType.COMMA):
                if self._current().type == TokenType.RBRACE:
                    break
                elements.append(self._parse_assignment())
        self._expect(TokenType.RBRACE, "Se esperaba '}'")
        return ArrayInit(line=tok.line, column=tok.column, elements=elements)

    def _parse_block(self) -> Block:
        tok = self._expect(TokenType.LBRACE, "Se esperaba '{'")
        stmts: List[ASTNode] = []
        while self._current().type not in (TokenType.RBRACE, TokenType.EOF):
            try:
                stmt = self._parse_statement()
                if stmt is not None:
                    stmts.append(stmt)
            except SyntaxErrorC:
                self._synchronize()
        self._expect(TokenType.RBRACE, "Se esperaba '}'")
        return Block(line=tok.line, column=tok.column, statements=stmts)

    def _parse_statement(self) -> Optional[ASTNode]:
        tok = self._current()

        if tok.type == TokenType.LBRACE:
            return self._parse_block()

        if self._is_type_start():
            base_type, is_const = self._parse_type_specifier()
            is_ptr = self._match(TokenType.STAR)
            name_tok = self._expect(TokenType.IDENTIFIER, "Se esperaba nombre de variable")
            return self._parse_var_decl_rest(base_type, is_const, name_tok, is_ptr, tok)

        if tok.type == TokenType.KW_IF:
            return self._parse_if()
        if tok.type == TokenType.KW_WHILE:
            return self._parse_while()
        if tok.type == TokenType.KW_DO:
            return self._parse_do_while()
        if tok.type == TokenType.KW_FOR:
            return self._parse_for()
        if tok.type == TokenType.KW_SWITCH:
            return self._parse_switch()
        if tok.type == TokenType.KW_RETURN:
            return self._parse_return()
        if tok.type == TokenType.KW_BREAK:
            self._advance()
            self._expect(TokenType.SEMICOLON, "Se esperaba ';' después de 'break'")
            return BreakStmt(line=tok.line, column=tok.column)
        if tok.type == TokenType.KW_CONTINUE:
            self._advance()
            self._expect(TokenType.SEMICOLON, "Se esperaba ';' después de 'continue'")
            return ContinueStmt(line=tok.line, column=tok.column)
        if self._match(TokenType.SEMICOLON):
            return ExprStmt(line=tok.line, column=tok.column, expr=None)

        expr = self._parse_expression()
        self._expect(TokenType.SEMICOLON, "Se esperaba ';' después de la expresión")
        return ExprStmt(line=tok.line, column=tok.column, expr=expr)

    def _parse_if(self) -> IfStmt:
        tok = self._advance()  # if
        self._expect(TokenType.LPAREN, "Se esperaba '(' después de 'if'")
        cond = self._parse_expression()
        self._expect(TokenType.RPAREN, "Se esperaba ')' después de la condición de 'if'")
        then_b = self._parse_statement() or ExprStmt(line=tok.line, column=tok.column)
        else_b: Optional[ASTNode] = None
        if self._match(TokenType.KW_ELSE):
            else_b = self._parse_statement() or ExprStmt(line=tok.line, column=tok.column)
        return IfStmt(line=tok.line, column=tok.column, condition=cond, then_branch=then_b, else_branch=else_b)

    def _parse_while(self) -> WhileStmt:
        tok = self._advance()  # while
        self._expect(TokenType.LPAREN, "Se esperaba '(' después de 'while'")
        cond = self._parse_expression()
        self._expect(TokenType.RPAREN, "Se esperaba ')'")
        body = self._parse_statement() or ExprStmt(line=tok.line, column=tok.column)
        return WhileStmt(line=tok.line, column=tok.column, condition=cond, body=body)

    def _parse_do_while(self) -> DoWhileStmt:
        tok = self._advance()  # do
        body = self._parse_statement() or ExprStmt(line=tok.line, column=tok.column)
        self._expect(TokenType.KW_WHILE, "Se esperaba 'while' después del bloque 'do'")
        self._expect(TokenType.LPAREN, "Se esperaba '('")
        cond = self._parse_expression()
        self._expect(TokenType.RPAREN, "Se esperaba ')'")
        self._expect(TokenType.SEMICOLON, "Se esperaba ';' después de 'do-while'")
        return DoWhileStmt(line=tok.line, column=tok.column, body=body, condition=cond)

    def _parse_for(self) -> ForStmt:
        tok = self._advance()  # for
        self._expect(TokenType.LPAREN, "Se esperaba '(' después de 'for'")

        init: Optional[ASTNode] = None
        if self._current().type != TokenType.SEMICOLON:
            if self._is_type_start():
                t_tok = self._current()
                b_type, is_c = self._parse_type_specifier()
                ptr = self._match(TokenType.STAR)
                n_tok = self._expect(TokenType.IDENTIFIER, "Se esperaba identificador")
                init = self._parse_var_decl_rest(b_type, is_c, n_tok, ptr, t_tok, consume_semicolon=False)
            else:
                init = self._parse_expression()
        self._expect(TokenType.SEMICOLON, "Se esperaba ';' en 'for' (init)")

        cond: Optional[ASTNode] = None
        if self._current().type != TokenType.SEMICOLON:
            cond = self._parse_expression()
        self._expect(TokenType.SEMICOLON, "Se esperaba ';' en 'for' (condición)")

        incr: Optional[ASTNode] = None
        if self._current().type != TokenType.RPAREN:
            incr = self._parse_expression()
        self._expect(TokenType.RPAREN, "Se esperaba ')' al final de la cabecera 'for'")

        body = self._parse_statement() or ExprStmt(line=tok.line, column=tok.column)
        return ForStmt(line=tok.line, column=tok.column, init=init, condition=cond, increment=incr, body=body)

    def _parse_switch(self) -> SwitchStmt:
        tok = self._advance()  # switch
        self._expect(TokenType.LPAREN, "Se esperaba '(' después de 'switch'")
        expr = self._parse_expression()
        self._expect(TokenType.RPAREN, "Se esperaba ')'")
        self._expect(TokenType.LBRACE, "Se esperaba '{' en 'switch'")

        cases: List[CaseClause] = []
        while self._current().type not in (TokenType.RBRACE, TokenType.EOF):
            c_tok = self._current()
            if self._match(TokenType.KW_CASE):
                val = self._parse_expression()
                self._expect(TokenType.COLON, "Se esperaba ':' después del valor de 'case'")
                stmts: List[ASTNode] = []
                while self._current().type not in (
                    TokenType.KW_CASE,
                    TokenType.KW_DEFAULT,
                    TokenType.RBRACE,
                    TokenType.EOF,
                ):
                    st = self._parse_statement()
                    if st is not None:
                        stmts.append(st)
                cases.append(CaseClause(line=c_tok.line, column=c_tok.column, value=val, statements=stmts))
            elif self._match(TokenType.KW_DEFAULT):
                self._expect(TokenType.COLON, "Se esperaba ':' después de 'default'")
                stmts = []
                while self._current().type not in (
                    TokenType.KW_CASE,
                    TokenType.KW_DEFAULT,
                    TokenType.RBRACE,
                    TokenType.EOF,
                ):
                    st = self._parse_statement()
                    if st is not None:
                        stmts.append(st)
                cases.append(CaseClause(line=c_tok.line, column=c_tok.column, value=None, statements=stmts))
            else:
                err = SyntaxErrorC("Se esperaba 'case' o 'default' dentro de 'switch'", c_tok.line, c_tok.column)
                self.diagnostics.append(err.diagnostic)
                raise err

        self._expect(TokenType.RBRACE, "Se esperaba '}' al final de 'switch'")
        return SwitchStmt(line=tok.line, column=tok.column, expr=expr, cases=cases)

    def _parse_return(self) -> ReturnStmt:
        tok = self._advance()  # return
        val: Optional[ASTNode] = None
        if self._current().type != TokenType.SEMICOLON:
            val = self._parse_expression()
        self._expect(TokenType.SEMICOLON, "Se esperaba ';' después de 'return'")
        return ReturnStmt(line=tok.line, column=tok.column, value=val)

    # --- Jerarquía de Expresiones ---

    def _parse_expression(self) -> ASTNode:
        return self._parse_assignment()

    def _parse_assignment(self) -> ASTNode:
        expr = self._parse_ternary()
        assign_ops = {
            TokenType.ASSIGN: "=",
            TokenType.PLUS_ASSIGN: "+=",
            TokenType.MINUS_ASSIGN: "-=",
            TokenType.STAR_ASSIGN: "*=",
            TokenType.SLASH_ASSIGN: "/=",
            TokenType.PERCENT_ASSIGN: "%=",
        }
        if self._current().type in assign_ops:
            op_tok = self._advance()
            right = self._parse_assignment()
            return AssignExpr(
                line=op_tok.line,
                column=op_tok.column,
                op=assign_ops[op_tok.type],
                target=expr,
                value=right,
            )
        return expr

    def _parse_ternary(self) -> ASTNode:
        expr = self._parse_logical_or()
        if self._match(TokenType.QUESTION):
            q_tok = self._peek(-1)
            t_expr = self._parse_expression()
            self._expect(TokenType.COLON, "Se esperaba ':' en operador ternario")
            f_expr = self._parse_ternary()
            return TernaryOp(line=q_tok.line, column=q_tok.column, condition=expr, true_expr=t_expr, false_expr=f_expr)
        return expr

    def _parse_logical_or(self) -> ASTNode:
        expr = self._parse_logical_and()
        while self._match(TokenType.OR):
            op = self._peek(-1)
            right = self._parse_logical_and()
            expr = BinaryOp(line=op.line, column=op.column, op="||", left=expr, right=right)
        return expr

    def _parse_logical_and(self) -> ASTNode:
        expr = self._parse_bitwise_or()
        while self._match(TokenType.AND):
            op = self._peek(-1)
            right = self._parse_bitwise_or()
            expr = BinaryOp(line=op.line, column=op.column, op="&&", left=expr, right=right)
        return expr

    def _parse_bitwise_or(self) -> ASTNode:
        expr = self._parse_bitwise_xor()
        while self._match(TokenType.PIPE):
            op = self._peek(-1)
            right = self._parse_bitwise_xor()
            expr = BinaryOp(line=op.line, column=op.column, op="|", left=expr, right=right)
        return expr

    def _parse_bitwise_xor(self) -> ASTNode:
        expr = self._parse_bitwise_and()
        while self._match(TokenType.CARET):
            op = self._peek(-1)
            right = self._parse_bitwise_and()
            expr = BinaryOp(line=op.line, column=op.column, op="^", left=expr, right=right)
        return expr

    def _parse_bitwise_and(self) -> ASTNode:
        expr = self._parse_equality()
        while self._match(TokenType.AMPERSAND):
            op = self._peek(-1)
            right = self._parse_equality()
            expr = BinaryOp(line=op.line, column=op.column, op="&", left=expr, right=right)
        return expr

    def _parse_equality(self) -> ASTNode:
        expr = self._parse_relational()
        while self._current().type in (TokenType.EQ, TokenType.NEQ):
            op = self._advance()
            right = self._parse_relational()
            expr = BinaryOp(line=op.line, column=op.column, op=op.lexeme, left=expr, right=right)
        return expr

    def _parse_relational(self) -> ASTNode:
        expr = self._parse_shift()
        while self._current().type in (TokenType.LT, TokenType.LE, TokenType.GT, TokenType.GE):
            op = self._advance()
            right = self._parse_shift()
            expr = BinaryOp(line=op.line, column=op.column, op=op.lexeme, left=expr, right=right)
        return expr

    def _parse_shift(self) -> ASTNode:
        expr = self._parse_additive()
        while self._current().type in (TokenType.LSHIFT, TokenType.RSHIFT):
            op = self._advance()
            right = self._parse_additive()
            expr = BinaryOp(line=op.line, column=op.column, op=op.lexeme, left=expr, right=right)
        return expr

    def _parse_additive(self) -> ASTNode:
        expr = self._parse_multiplicative()
        while self._current().type in (TokenType.PLUS, TokenType.MINUS):
            op = self._advance()
            right = self._parse_multiplicative()
            expr = BinaryOp(line=op.line, column=op.column, op=op.lexeme, left=expr, right=right)
        return expr

    def _parse_multiplicative(self) -> ASTNode:
        expr = self._parse_unary()
        while self._current().type in (TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            op = self._advance()
            right = self._parse_unary()
            expr = BinaryOp(line=op.line, column=op.column, op=op.lexeme, left=expr, right=right)
        return expr

    def _parse_unary(self) -> ASTNode:
        tok = self._current()

        # Casting explícito: (tipo) expr
        if tok.type == TokenType.LPAREN and self._is_type_start(1):
            self._advance()  # (
            target_type, _ = self._parse_type_specifier()
            if self._match(TokenType.STAR):
                target_type += "*"
            self._expect(TokenType.RPAREN, "Se esperaba ')' en el cast")
            operand = self._parse_unary()
            return CastExpr(line=tok.line, column=tok.column, target_type=target_type, expr=operand)

        if tok.type in (
            TokenType.PLUS,
            TokenType.MINUS,
            TokenType.NOT,
            TokenType.TILDE,
            TokenType.PLUS_PLUS,
            TokenType.MINUS_MINUS,
            TokenType.STAR,
            TokenType.AMPERSAND,
        ):
            op = self._advance()
            operand = self._parse_unary()
            return UnaryOp(line=op.line, column=op.column, op=op.lexeme, operand=operand, is_postfix=False)

        if tok.type == TokenType.KW_SIZEOF:
            self._advance()
            self._expect(TokenType.LPAREN, "Se esperaba '(' después de sizeof")
            if self._is_type_start():
                t_name, _ = self._parse_type_specifier()
                self._expect(TokenType.RPAREN, "Se esperaba ')'")
                return CallExpr(line=tok.line, column=tok.column, callee="sizeof", args=[Literal(tok.line, tok.column, t_name, "string")])
            inner = self._parse_expression()
            self._expect(TokenType.RPAREN, "Se esperaba ')'")
            return CallExpr(line=tok.line, column=tok.column, callee="sizeof", args=[inner])

        return self._parse_postfix()

    def _parse_postfix(self) -> ASTNode:
        expr = self._parse_primary()

        while True:
            tok = self._current()
            if tok.type == TokenType.LPAREN and isinstance(expr, Identifier):
                self._advance()
                args: List[ASTNode] = []
                if self._current().type != TokenType.RPAREN:
                    args.append(self._parse_assignment())
                    while self._match(TokenType.COMMA):
                        args.append(self._parse_assignment())
                self._expect(TokenType.RPAREN, "Se esperaba ')' en llamada a función")
                expr = CallExpr(line=expr.line, column=expr.column, callee=expr.name, args=args)
            elif tok.type == TokenType.LBRACKET and isinstance(expr, Identifier):
                self._advance()
                idx = self._parse_expression()
                self._expect(TokenType.RBRACKET, "Se esperaba ']'")
                expr = ArrayAccess(line=expr.line, column=expr.column, name=expr.name, index=idx)
            elif tok.type in (TokenType.PLUS_PLUS, TokenType.MINUS_MINUS):
                op = self._advance()
                expr = UnaryOp(line=op.line, column=op.column, op=op.lexeme, operand=expr, is_postfix=True)
            else:
                break

        return expr

    def _parse_primary(self) -> ASTNode:
        tok = self._current()

        if tok.type == TokenType.INT_LITERAL:
            self._advance()
            raw = tok.lexeme.rstrip("uUlL")
            val = int(raw, 16) if raw.lower().startswith("0x") else int(raw)
            return Literal(line=tok.line, column=tok.column, value=val, lit_type="int")

        if tok.type == TokenType.FLOAT_LITERAL:
            self._advance()
            raw = tok.lexeme.rstrip("fF")
            return Literal(line=tok.line, column=tok.column, value=float(raw), lit_type="float")

        if tok.type == TokenType.CHAR_LITERAL:
            self._advance()
            inner = tok.lexeme[1:-1]
            return Literal(line=tok.line, column=tok.column, value=inner, lit_type="char")

        if tok.type == TokenType.STRING_LITERAL:
            self._advance()
            inner = tok.lexeme[1:-1]
            return Literal(line=tok.line, column=tok.column, value=inner, lit_type="string")

        if tok.type == TokenType.IDENTIFIER:
            self._advance()
            return Identifier(line=tok.line, column=tok.column, name=tok.lexeme)

        if self._match(TokenType.LPAREN):
            inner = self._parse_expression()
            self._expect(TokenType.RPAREN, "Se esperaba ')'")
            return inner

        err = SyntaxErrorC(f"Expresión inesperada: '{tok.lexeme}'", tok.line, tok.column)
        self.diagnostics.append(err.diagnostic)
        raise err
