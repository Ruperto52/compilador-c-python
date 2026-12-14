# Compilador Modular de Lenguaje C en Python

Proyecto final de la materia de **Compiladores** desarrollado en Python 3 con interfaz gráfica (`Tkinter / ttk`) que permite visualizar paso a paso todas las etapas del **Frontend** y **Backend**.

## Arquitectura Modular

```text
compilador_c/
├── main.py                     # Punto de entrada (GUI por defecto o modo --cli)
├── compiler/
│   ├── errors.py               # Clases Diagnostic y excepciones por etapa
│   ├── pipeline.py             # Orquestador paso a paso (Frontend -> Backend)
│   ├── frontend/
│   │   ├── tokens.py           # Definición de TokenType y Token
│   │   ├── lexer.py            # Analizador Léxico (AFD manual, comentarios, #define)
│   │   ├── ast_nodes.py        # Nodos del Árbol de Sintaxis Abstracta (AST)
│   │   ├── parser.py           # Analizador Sintáctico Descendente Recursivo
│   │   ├── symbol_table.py     # Tabla de Símbolos con ámbitos jerárquicos
│   │   └── semantic.py         # Analizador Semántico (tipos, ámbitos, aridad, const)
│   └── backend/
│       ├── tac.py              # Cuádruplos de Código de Tres Direcciones (TAC)
│       ├── ir_generator.py     # Generador de Código Intermedio (AST -> TAC)
│       ├── optimizer.py        # Optimizador TAC (Constant Folding, Propagation, DCE)
│       ├── codegen.py          # Generador de Código Objeto (Ensamblador MIPS32)
│       └── vm.py               # Máquina Virtual TAC para ejecución y pruebas
├── gui/
│   └── app.py                  # Interfaz gráfica paso a paso (Tkinter)
└── tests/
    └── test_compiler.py        # Suite de pruebas unitarias (unittest)
```

## Requisitos y Ejecución

No requiere bibliotecas externas fuera de la biblioteca estándar de Python 3 (solo `tkinter`, incluido por defecto en Python para Windows y macOS; en Ubuntu/Debian: `sudo apt install python3-tk`).

### Modo Interfaz Gráfica (GUI)
```bash
python3 main.py
```
- **Paso Siguiente**: Ejecuta una fase a la vez y cambia automáticamente a la pestaña correspondiente.
- **Compilar Todo**: Ejecuta las 6 fases completas (Frontend + Backend).
- **Ejecutar en VM**: Ejecuta el código intermedio optimizado en la Máquina Virtual integrada para comprobar la salida (`printf`) y el valor de retorno.

### Modo Consola (CLI) y Pruebas
```bash
python3 main.py --cli archivo.c --run
python3 -m unittest discover -s tests -v
```
