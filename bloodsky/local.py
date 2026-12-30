"""Conservative Python AST to Blood. Never import or interpret a supplied module."""

import ast
import re
from dataclasses import dataclass

from .sky import require

LIMIT = (1 << 63) - 1
RESERVED = {
    "namespace",
    "pub",
    "fn",
    "return",
    "test",
    "if",
    "else",
    "let",
    "match",
    "for",
    "while",
    "in",
    "loop",
    "break",
    "continue",
    "use",
    "move",
    "mut",
    "self",
    "priv",
    "struct",
    "bool",
    "i64",
    "true",
    "false",
    "std",
    "needs",
    "fails",
    "type",
    "enum",
    "package",
    "holdout",
    "lib",
}


def name(value):
    require(
        isinstance(value, str)
        and re.fullmatch("[a-z][a-z0-9_]{0,47}", value)
        and not value.startswith("bsky_")
        and value not in RESERVED,
        f"invalid identifier {value!r}",
    )
    return value


def integer(n):
    return type(n) is int and -LIMIT <= n <= LIMIT


@dataclass(frozen=True)
class Expr:
    code: str
    lo: int
    hi: int

    def __post_init__(self):
        require(
            integer(self.lo) and integer(self.hi) and self.lo <= self.hi, "possible i64 overflow"
        )


def translate(job, previous):
    if not job["file"].endswith(".py"):
        return None
    tree = ast.parse(job["source"])
    require(len(tree.body) == 1 and isinstance(tree.body[0], ast.FunctionDef), "expected one def")
    fn = tree.body[0]
    args = fn.args
    require(
        fn.name == job["id"] and [a.arg for a in args.args] == list(job["args"]),
        "function and arguments must match manifest order",
    )
    require(
        not (
            fn.decorator_list
            or args.posonlyargs
            or args.kwonlyargs
            or args.defaults
            or args.vararg
            or args.kwarg
            or getattr(fn, "type_params", [])
        ),
        "unsupported Python signature",
    )
    for annotation in [fn.returns, *(a.annotation for a in args.args)]:
        require(
            annotation is None or isinstance(annotation, ast.Name) and annotation.id == "int",
            "only int annotations supported",
        )
    env = {p: Expr(p, *bounds) for p, bounds in job["args"].items()}
    used = set()
    obligations = []
    cmp_ops = {
        ast.Lt: "<",
        ast.LtE: "<=",
        ast.Gt: ">",
        ast.GtE: ">=",
        ast.Eq: "==",
        ast.NotEq: "!=",
    }

    def visit(node):
        if isinstance(node, ast.Name) and node.id in env:
            return env[node.id]
        if isinstance(node, ast.Constant) and integer(node.value):
            return Expr(str(node.value), node.value, node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            a = visit(node.operand)
            return Expr(f"(0 - {a.code})", -a.hi, -a.lo)
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                return Expr(f"({a.code} + {b.code})", a.lo + b.lo, a.hi + b.hi)
            if isinstance(node.op, ast.Sub):
                return Expr(f"({a.code} - {b.code})", a.lo - b.hi, a.hi - b.lo)
            if isinstance(node.op, ast.Mult):
                vals = [x * y for x in (a.lo, a.hi) for y in (b.lo, b.hi)]
                return Expr(f"({a.code} * {b.code})", min(vals), max(vals))
            if isinstance(node.op, (ast.FloorDiv, ast.Mod)) and a.lo >= 0 and b.lo > 0:
                if isinstance(node.op, ast.FloorDiv):
                    return Expr(f"({a.code} / {b.code})", a.lo // b.hi, a.hi // b.lo)
                return Expr(f"({a.code} % {b.code})", 0, b.hi - 1)
        if isinstance(node, ast.IfExp) and isinstance(node.test, ast.Compare):
            test = node.test
            if len(test.ops) == 1 and type(test.ops[0]) in cmp_ops:
                a, b = visit(test.left), visit(test.comparators[0])
                yes, no = visit(node.body), visit(node.orelse)
                cond = f"{a.code} {cmp_ops[type(test.ops[0])]} {b.code}"
                return Expr(
                    f"(if {cond} {{ {yes.code} }} else {{ {no.code} }})",
                    min(yes.lo, no.lo),
                    max(yes.hi, no.hi),
                )
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            key = node.func.id
            if key in job["deps"] and key not in env:
                dep = previous[key]
                require(not node.keywords and len(node.args) == len(dep["args"]), "call signature")
                values = [visit(x) for x in node.args]
                for arg, v in zip(dep["args"], values):
                    lo, hi = dep["args"][arg]
                    if v.lo < lo or v.hi > hi:
                        # Interval arithmetic loses correlation between gross and saved.
                        obligations.append(f"{key}.{arg} must stay in [{lo},{hi}]")
                used.add(key)
                return Expr(key + "(" + ", ".join(v.code for v in values) + ")", *dep["returns"])
        raise NotImplementedError(type(node).__name__)

    lines = []
    try:
        for stmt in fn.body[:-1]:
            if not (
                isinstance(stmt, ast.Assign)
                and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
            ):
                raise NotImplementedError("statement")
            key = name(stmt.targets[0].id)
            require(key not in env and key not in job["deps"], "shadowing")
            val = visit(stmt.value)
            lines.append(f"    let {key}: i64 = {val.code}")
            env[key] = Expr(key, val.lo, val.hi)
        if not isinstance(fn.body[-1], ast.Return):
            raise NotImplementedError("return")
        value = visit(fn.body[-1].value)
    except NotImplementedError:
        require(not job["deps"], "dependent functions require supported local expressions")
        return None
    require(used == set(job["deps"]), "unused dependency")
    job["returns"] = [value.lo, value.hi]
    job["obligations"] = obligations
    return job["sig"] + " {\n" + "\n".join(lines + ["    " + value.code, "}"])
