"""
Visualizador Gráfico del Árbol de Sintaxis Abstracta (AST).
Calcula un layout jerárquico (x, y) sin solapamientos para cualquier AST,
permitiendo dibujarlo tanto en el Canvas de Tkinter como exportarlo a SVG.
"""

from dataclasses import dataclass
from html import escape
from typing import Dict, List, Tuple
from compiler.frontend.ast_nodes import ASTNode


@dataclass
class VisualNode:
    id: int
    label: str
    category: str
    x: float
    y: float
    width: float
    height: float


@dataclass
class VisualEdge:
    parent_id: int
    child_id: int
    label: str
    x1: float
    y1: float
    x2: float
    y2: float


CATEGORY_COLORS: Dict[str, Tuple[str, str]] = {
    # (fill_color, border_color)
    "program": ("#1e3a5f", "#89b4fa"),
    "control": ("#3b2559", "#cba6f7"),
    "decl": ("#1b4332", "#a6e3a1"),
    "expr": ("#4a2c18", "#fab387"),
    "leaf": ("#4a3f18", "#f9e2af"),
}


def _classify_node(node: ASTNode) -> str:
    name = node.__class__.__name__
    if name in ("Program", "FunctionDecl", "Block"):
        return "program"
    if name in ("IfStmt", "WhileStmt", "DoWhileStmt", "ForStmt", "SwitchStmt", "CaseClause", "ReturnStmt", "BreakStmt", "ContinueStmt"):
        return "control"
    if name in ("VarDecl", "VarDeclItem", "Param", "ArrayInit"):
        return "decl"
    if name in ("Identifier", "Literal"):
        return "leaf"
    return "expr"


def compute_ast_layout(
    root: ASTNode,
    h_gap: float = 28.0,
    v_gap: float = 68.0,
    node_h: float = 36.0,
    min_node_w: float = 105.0,
    padding: float = 40.0,
) -> Tuple[List[VisualNode], List[VisualEdge], float, float]:
    """
    Calcula posiciones (x, y) mediante recorrido post-orden por ancho de subárbol.
    Retorna (nodos, aristas, ancho_total, alto_total).
    """
    nodes: List[VisualNode] = []
    edges: List[VisualEdge] = []
    counter = 0

    def node_width(lbl: str) -> float:
        return max(min_node_w, len(lbl) * 7.6 + 22.0)

    def layout_subtree(node: ASTNode, depth: int, left_x: float) -> Tuple[int, float, float]:
        """Retorna (node_id, center_x, total_subtree_width)."""
        nonlocal counter
        nid = counter
        counter += 1

        lbl = node.label()
        w = node_width(lbl)
        y = padding + depth * (node_h + v_gap)
        children = [(clbl, ch) for clbl, ch in node.children_labeled() if isinstance(ch, ASTNode)]

        if not children:
            cx = left_x + w / 2.0
            nodes.append(
                VisualNode(
                    id=nid,
                    label=lbl,
                    category=_classify_node(node),
                    x=cx,
                    y=y,
                    width=w,
                    height=node_h,
                )
            )
            return nid, cx, w

        cur_x = left_x
        child_infos: List[Tuple[int, str, float]] = []
        for idx, (clbl, ch) in enumerate(children):
            cid, ccx, cw = layout_subtree(ch, depth + 1, cur_x)
            child_infos.append((cid, clbl, ccx))
            cur_x += cw + (h_gap if idx < len(children) - 1 else 0.0)

        children_span = cur_x - left_x
        subtree_w = max(w, children_span)

        # Centrar al padre sobre sus hijos (o en su propio ancho si es mayor)
        first_cx = child_infos[0][2]
        last_cx = child_infos[-1][2]
        cx = (first_cx + last_cx) / 2.0
        if cx - w / 2.0 < left_x:
            cx = left_x + w / 2.0

        nodes.append(
            VisualNode(
                id=nid,
                label=lbl,
                category=_classify_node(node),
                x=cx,
                y=y,
                width=w,
                height=node_h,
            )
        )

        for cid, clbl, ccx in child_infos:
            edges.append(
                VisualEdge(
                    parent_id=nid,
                    child_id=cid,
                    label=clbl,
                    x1=cx,
                    y1=y + node_h,
                    x2=ccx,
                    y2=padding + (depth + 1) * (node_h + v_gap),
                )
            )

        return nid, cx, subtree_w

    layout_subtree(root, 0, padding)

    max_x = max((n.x + n.width / 2.0 for n in nodes), default=400.0) + padding
    max_y = max((n.y + n.height for n in nodes), default=300.0) + padding
    return nodes, edges, max_x, max_y


def render_ast_svg(root: ASTNode) -> str:
    """Genera un documento SVG vectorial del AST completo."""
    nodes, edges, width, height = compute_ast_layout(root)
    lines: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{int(width)}" height="{int(height)}" '
        f'viewBox="0 0 {int(width)} {int(height)}" style="background:#181825;font-family:Consolas,monospace;">',
        "<defs>",
        '  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">',
        '    <path d="M 0 1 L 10 5 L 0 9 z" fill="#7f849c"/>',
        "  </marker>",
        "</defs>",
    ]

    for e in edges:
        mx = (e.x1 + e.x2) / 2.0
        my = (e.y1 + e.y2) / 2.0
        lines.append(
            f'<line x1="{e.x1:.1f}" y1="{e.y1:.1f}" x2="{e.x2:.1f}" y2="{e.y2 - 2:.1f}" '
            f'stroke="#7f849c" stroke-width="1.6" marker-end="url(#arrow)"/>'
        )
        lines.append(
            f'<rect x="{mx - len(e.label)*3.4 - 4:.1f}" y="{my - 8:.1f}" width="{len(e.label)*6.8 + 8:.1f}" '
            f'height="15" rx="4" fill="#11111b"/>'
        )
        lines.append(
            f'<text x="{mx:.1f}" y="{my + 3:.1f}" text-anchor="middle" fill="#a6adc8" font-size="10">{escape(e.label)}</text>'
        )

    for n in nodes:
        fill, border = CATEGORY_COLORS.get(n.category, ("#313244", "#cdd6f4"))
        rx = n.x - n.width / 2.0
        ry = n.y
        lines.append(
            f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{n.width:.1f}" height="{n.height:.1f}" '
            f'rx="8" fill="{fill}" stroke="{border}" stroke-width="1.8"/>'
        )
        lines.append(
            f'<text x="{n.x:.1f}" y="{ry + n.height / 2.0 + 4:.1f}" text-anchor="middle" '
            f'fill="#cdd6f4" font-size="11.5" font-weight="bold">{escape(n.label)}</text>'
        )

    lines.append("</svg>")
    return "\n".join(lines)
