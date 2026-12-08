"""A route that reads before `transaktion(s)` opens only a savepoint: the request answers 201 and nothing is
committed (found in block C: an import reported success and left no trace). The API tests cannot see this,
because they run inside a rolled-back outer transaction — so the order is checked in the source."""

from __future__ import annotations

import ast
from pathlib import Path

ROUTEN = Path(__file__).resolve().parents[1] / "app" / "api"


def test_keine_route_liest_vor_der_transaktion():
    falsch = []
    for datei in ROUTEN.rglob("*.py"):
        for fn in ast.walk(ast.parse(datei.read_text())):
            if not isinstance(fn, ast.AsyncFunctionDef):
                continue
            for i, stmt in enumerate(fn.body):
                if isinstance(stmt, ast.AsyncWith) and "transaktion" in ast.unparse(stmt.items[0].context_expr):
                    if any(isinstance(n, ast.Await) for vorher in fn.body[:i] for n in ast.walk(vorher)):
                        falsch.append(f"{datei.name}:{fn.name}")
                    break
    assert falsch == []
