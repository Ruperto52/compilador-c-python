"""
Analizador Léxico (Scanner) para lenguaje C.
Implementado mediante un Autómata Finito Determinista (AFD) manual
que recorre el código carácter por carácter, rastreando línea y columna.
"""

from typing import Dict, List, Tuple
from compiler.errors import Diagnostic
from compiler.frontend.tokens import KEYWORDS, Token, TokenType


class Lexer:
    """Convierte una cadena de código fuente en C en una lista de Tokens."""

    def __init__(self, source: str):
        self.source = source
        self.length = len(source)
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens: List[Token] = []
        self.diagnostics: List[Diagnostic] = []
        self.macros: Dict[str, str] = {}
        self.includes: List[str] = []

    def _current(self) -> str:
        if self.pos >= self.length:
            return "\0"
        return self.source[self.pos]

    def _peek(self, offset: int = 1) -> str:
        idx = self.pos + offset
        if idx >= self.length:
            return "\0"
        return self.source[idx]

    def _advance(self) -> str:
        ch = self._current()
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return ch

    def _add_error(self, message: str, line: int, column: int) -> None:
        self.diagnostics.append(
            Diagnostic(stage="Léxico", severity="ERROR", message=message, line=line, column=column)
        )

    def _skip_whitespace_and_comments(self) -> None:
        while self.pos < self.length:
            ch = self._current()
            if ch in (" ", "\t", "\r", "\n"):
                self._advance()
            elif ch == "/" and self._peek() == "/":
                # Comentario de una línea
                while self.pos < self.length and self._current() != "\n":
                    self._advance()
            elif ch == "/" and self._peek() == "*":
                # Comentario multilínea
                start_line, start_col = self.line, self.column
                self._advance()  # /
                self._advance()  # *
                closed = False
                while self.pos < self.length:
                    if self._current() == "*" and self._peek() == "/":
                        self._advance()
                        self._advance()
                        closed = True
                        break
                    self._advance()
                if not closed:
                    self._add_error("Comentario multilínea '/*' sin cerrar.", start_line, start_col)
            else:
                break

    def _handle_preprocessor(self) -> None:
        """Procesa directivas básicas de preprocesador (#include, #define)."""
        start_line = self.line
        line_text = ""
        while self.pos < self.length and self._current() != "\n":
            line_text += self._advance()
        stripped = line_text.strip()
        if stripped.startswith("#include"):
            inc = stripped[len("#include"):].strip()
            self.includes.append(inc)
        elif stripped.startswith("#define"):
            parts = stripped[len("#define"):].strip().split(None, 1)
            if len(parts) == 2:
                self.macros[parts[0]] = parts[1].strip()
        else:
            self.diagnostics.append(
                Diagnostic(
                    stage="Léxico",
                    severity="WARNING",
                    message=f"Directiva de preprocesador ignorada: {stripped}",
                    line=start_line,
                    column=1,
                )
            )

    def _read_number(self) -> Token:
        start_line, start_col = self.line, self.column
        lexeme = ""
        is_float = False

        # Hexadecimal (0x...)
        if self._current() == "0" and self._peek() in ("x", "X"):
            lexeme += self._advance()
            lexeme += self._advance()
            hex_digits = 0
            while self._current().lower() in "0123456789abcdef":
                lexeme += self._advance()
                hex_digits += 1
            if hex_digits == 0:
                self._add_error(f"Literal hexadecimal inválido '{lexeme}'.", start_line, start_col)
            return Token(TokenType.INT_LITERAL, lexeme, start_line, start_col)

        while self._current().isdigit():
            lexeme += self._advance()

        if self._current() == "." and self._peek().isdigit():
            is_float = True
            lexeme += self._advance()  # .
            while self._current().isdigit():
                lexeme += self._advance()

        # Notación científica (e/E)
        if self._current() in ("e", "E"):
            is_float = True
            lexeme += self._advance()
            if self._current() in ("+", "-"):
                lexeme += self._advance()
            exp_digits = 0
            while self._current().isdigit():
                lexeme += self._advance()
                exp_digits += 1
            if exp_digits == 0:
                self._add_error(f"Exponente numérico inválido en '{lexeme}'.", start_line, start_col)

        # Sufijo opcional f/F/l/L
        if self._current() in ("f", "F"):
            is_float = True
            lexeme += self._advance()
        elif self._current() in ("l", "L", "u", "U"):
            lexeme += self._advance()

        tok_type = TokenType.FLOAT_LITERAL if is_float else TokenType.INT_LITERAL
        return Token(tok_type, lexeme, start_line, start_col)

    def _read_identifier_or_keyword(self) -> List[Token]:
        start_line, start_col = self.line, self.column
        lexeme = ""
        while self._current().isalnum() or self._current() == "_":
            lexeme += self._advance()

        # Sustitución simple de macro #define
        if lexeme in self.macros:
            macro_val = self.macros[lexeme]
            sub_lexer = Lexer(macro_val)
            sub_tokens, _ = sub_lexer.tokenize()
            result = []
            for t in sub_tokens:
                if t.type != TokenType.EOF:
                    result.append(Token(t.type, t.lexeme, start_line, start_col))
            if result:
                return result

        tok_type = KEYWORDS.get(lexeme, TokenType.IDENTIFIER)
        return [Token(tok_type, lexeme, start_line, start_col)]

    def _read_string(self) -> Token:
        start_line, start_col = self.line, self.column
        lexeme = self._advance()  # "
        closed = False
        while self.pos < self.length:
            ch = self._current()
            if ch == "\n":
                break
            if ch == "\\":
                lexeme += self._advance()
                if self.pos < self.length:
                    lexeme += self._advance()
                continue
            if ch == '"':
                lexeme += self._advance()
                closed = True
                break
            lexeme += self._advance()

        if not closed:
            self._add_error("Cadena de texto sin comilla de cierre '\"'.", start_line, start_col)
        return Token(TokenType.STRING_LITERAL, lexeme, start_line, start_col)

    def _read_char(self) -> Token:
        start_line, start_col = self.line, self.column
        lexeme = self._advance()  # '
        closed = False
        while self.pos < self.length:
            ch = self._current()
            if ch == "\n":
                break
            if ch == "\\":
                lexeme += self._advance()
                if self.pos < self.length:
                    lexeme += self._advance()
                continue
            if ch == "'":
                lexeme += self._advance()
                closed = True
                break
            lexeme += self._advance()

        if not closed:
            self._add_error("Literal de carácter sin comilla de cierre '''.", start_line, start_col)
        elif len(lexeme) < 3:
            self._add_error("Literal de carácter vacío ''.", start_line, start_col)
        return Token(TokenType.CHAR_LITERAL, lexeme, start_line, start_col)

    def tokenize(self) -> Tuple[List[Token], List[Diagnostic]]:
        """Ejecuta el análisis léxico completo y devuelve (tokens, diagnósticos)."""
        self.tokens = []
        self.diagnostics = []

        while self.pos < self.length:
            self._skip_whitespace_and_comments()
            if self.pos >= self.length:
                break

            ch = self._current()
            start_line, start_col = self.line, self.column

            # Preprocesador
            if ch == "#":
                self._handle_preprocessor()
                continue

            # Números
            if ch.isdigit() or (ch == "." and self._peek().isdigit()):
                self.tokens.append(self._read_number())
                continue

            # Identificadores o palabras reservadas
            if ch.isalpha() or ch == "_":
                self.tokens.extend(self._read_identifier_or_keyword())
                continue

            # Cadenas y caracteres
            if ch == '"':
                self.tokens.append(self._read_string())
                continue
            if ch == "'":
                self.tokens.append(self._read_char())
                continue

            # Operadores compuestos de 2 caracteres
            two = ch + self._peek()
            two_char_map = {
                "++": TokenType.PLUS_PLUS,
                "--": TokenType.MINUS_MINUS,
                "+=": TokenType.PLUS_ASSIGN,
                "-=": TokenType.MINUS_ASSIGN,
                "*=": TokenType.STAR_ASSIGN,
                "/=": TokenType.SLASH_ASSIGN,
                "%=": TokenType.PERCENT_ASSIGN,
                "==": TokenType.EQ,
                "!=": TokenType.NEQ,
                "<=": TokenType.LE,
                ">=": TokenType.GE,
                "&&": TokenType.AND,
                "||": TokenType.OR,
                "<<": TokenType.LSHIFT,
                ">>": TokenType.RSHIFT,
            }
            if two in two_char_map:
                self._advance()
                self._advance()
                self.tokens.append(Token(two_char_map[two], two, start_line, start_col))
                continue

            # Operadores y puntuadores de 1 carácter
            one_char_map = {
                "+": TokenType.PLUS,
                "-": TokenType.MINUS,
                "*": TokenType.STAR,
                "/": TokenType.SLASH,
                "%": TokenType.PERCENT,
                "=": TokenType.ASSIGN,
                "<": TokenType.LT,
                ">": TokenType.GT,
                "!": TokenType.NOT,
                "&": TokenType.AMPERSAND,
                "|": TokenType.PIPE,
                "^": TokenType.CARET,
                "~": TokenType.TILDE,
                "?": TokenType.QUESTION,
                ":": TokenType.COLON,
                ";": TokenType.SEMICOLON,
                ",": TokenType.COMMA,
                ".": TokenType.DOT,
                "(": TokenType.LPAREN,
                ")": TokenType.RPAREN,
                "{": TokenType.LBRACE,
                "}": TokenType.RBRACE,
                "[": TokenType.LBRACKET,
                "]": TokenType.RBRACKET,
            }
            if ch in one_char_map:
                self._advance()
                self.tokens.append(Token(one_char_map[ch], ch, start_line, start_col))
                continue

            # Carácter no reconocido
            self._advance()
            self._add_error(f"Carácter léxico inesperado: '{ch}'.", start_line, start_col)

        self.tokens.append(Token(TokenType.EOF, "EOF", self.line, self.column))
        return self.tokens, self.diagnostics
