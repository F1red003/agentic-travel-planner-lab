"""MCP server: calculator-mcp (Safe Arithmetic Calculator)."""

from __future__ import annotations

import ast
import operator
import sys
from pathlib import Path
from typing import Any

from mcp.server import MCPServer

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_servers._runner import run_mcp_server

server = MCPServer("calculator-mcp")

_BIN_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_SAFE_FUNCS: dict[str, Any] = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("Exponent too large")
        return float(_BIN_OPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return float(_UNARY_OPS[type(node.op)](_eval_node(node.operand)))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = _SAFE_FUNCS.get(node.func.id)
        if fn is None or node.keywords:
            raise ValueError(f"Unsupported function: {node.func.id}")
        args = [_eval_node(arg) for arg in node.args]
        return float(fn(*args))
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


@server.tool()
def calculate(expression: str) -> dict[str, Any]:
    """Evaluate a mathematical arithmetic expression safely.

    Args:
        expression: Arithmetic expression such as "(120 * 5) + 45.5" or "round(845 / 5, 2)".
    """
    cleaned = expression.strip()
    if not cleaned:
        raise ValueError("Expression cannot be empty")
    tree = ast.parse(cleaned, mode="eval")
    result = _eval_node(tree)
    return {
        "expression": cleaned,
        "result": round(result, 4) if result % 1 else int(result),
    }


@server.tool()
def sum_expenses(items: list[float]) -> dict[str, Any]:
    """Sum a list of numeric expense items accurately.

    Args:
        items: List of numeric amounts to add together.
    """
    total = round(sum(float(x) for x in items), 2)
    return {
        "count": len(items),
        "items": [float(x) for x in items],
        "total": total,
    }


if __name__ == "__main__":
    run_mcp_server(server, default_port=3335)
