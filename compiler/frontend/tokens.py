"""
Definición de los tipos de tokens (TokenType) y la estructura Token
utilizada por el Analizador Léxico y el Analizador Sintáctico.
"""

from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    # Palabras reservadas (Keywords)
    KW_INT = auto()
    KW_FLOAT = auto()
    KW_DOUBLE = auto()
    KW_CHAR = auto()
    KW_VOID = auto()
    KW_IF = auto()
    KW_ELSE = auto()
    KW_WHILE = auto()
    KW_DO = auto()
    KW_FOR = auto()
    KW_SWITCH = auto()
    KW_CASE = auto()
    KW_DEFAULT = auto()
    KW_BREAK = auto()
    KW_CONTINUE = auto()
    KW_RETURN = auto()
    KW_CONST = auto()
    KW_UNSIGNED = auto()
    KW_SIGNED = auto()
    KW_LONG = auto()
    KW_SHORT = auto()
    KW_SIZEOF = auto()

    # Identificadores y Literales
    IDENTIFIER = auto()
    INT_LITERAL = auto()
    FLOAT_LITERAL = auto()
    CHAR_LITERAL = auto()
    STRING_LITERAL = auto()

    # Operadores aritméticos
    PLUS = auto()           # +
    MINUS = auto()          # -
    STAR = auto()           # *
    SLASH = auto()          # /
    PERCENT = auto()        # %
    PLUS_PLUS = auto()      # ++
    MINUS_MINUS = auto()    # --

    # Operadores de asignación
    ASSIGN = auto()         # =
    PLUS_ASSIGN = auto()    # +=
    MINUS_ASSIGN = auto()   # -=
    STAR_ASSIGN = auto()    # *=
    SLASH_ASSIGN = auto()   # /=
    PERCENT_ASSIGN = auto() # %=

    # Operadores relacionales
    EQ = auto()             # ==
    NEQ = auto()            # !=
    LT = auto()             # <
    LE = auto()             # <=
    GT = auto()             # >
    GE = auto()             # >=

    # Operadores lógicos y bit a bit
    AND = auto()            # &&
    OR = auto()             # ||
    NOT = auto()            # !
    AMPERSAND = auto()      # &
    PIPE = auto()           # |
    CARET = auto()          # ^
    TILDE = auto()          # ~
    LSHIFT = auto()         # <<
    RSHIFT = auto()         # >>

    # Otros operadores y signos de puntuación
    QUESTION = auto()       # ?
    COLON = auto()          # :
    SEMICOLON = auto()      # ;
    COMMA = auto()          # ,
    DOT = auto()            # .
    LPAREN = auto()         # (
    RPAREN = auto()         # )
    LBRACE = auto()         # {
    RBRACE = auto()         # }
    LBRACKET = auto()       # [
    RBRACKET = auto()       # ]

    # Fin de archivo
    EOF = auto()


KEYWORDS = {
    "int": TokenType.KW_INT,
    "float": TokenType.KW_FLOAT,
    "double": TokenType.KW_DOUBLE,
    "char": TokenType.KW_CHAR,
    "void": TokenType.KW_VOID,
    "if": TokenType.KW_IF,
    "else": TokenType.KW_ELSE,
    "while": TokenType.KW_WHILE,
    "do": TokenType.KW_DO,
    "for": TokenType.KW_FOR,
    "switch": TokenType.KW_SWITCH,
    "case": TokenType.KW_CASE,
    "default": TokenType.KW_DEFAULT,
    "break": TokenType.KW_BREAK,
    "continue": TokenType.KW_CONTINUE,
    "return": TokenType.KW_RETURN,
    "const": TokenType.KW_CONST,
    "unsigned": TokenType.KW_UNSIGNED,
    "signed": TokenType.KW_SIGNED,
    "long": TokenType.KW_LONG,
    "short": TokenType.KW_SHORT,
    "sizeof": TokenType.KW_SIZEOF,
}

TYPE_KEYWORDS = {
    TokenType.KW_INT,
    TokenType.KW_FLOAT,
    TokenType.KW_DOUBLE,
    TokenType.KW_CHAR,
    TokenType.KW_VOID,
}

TYPE_QUALIFIERS = {
    TokenType.KW_CONST,
    TokenType.KW_UNSIGNED,
    TokenType.KW_SIGNED,
    TokenType.KW_LONG,
    TokenType.KW_SHORT,
}


@dataclass
class Token:
    """Representa una unidad léxica reconocida en el código fuente."""
    type: TokenType
    lexeme: str
    line: int
    column: int

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.lexeme!r}, L{self.line}:C{self.column})"
