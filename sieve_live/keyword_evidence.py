"""Experimental declaration checks. Parse text and AST only, never import a target."""
import ast
import re

UNKNOWN = "UNKNOWN"


def declared(args, key):
    if key in {x.arg for x in args.args + args.kwonlyargs}:
        return "YES"
    return UNKNOWN if args.kwarg else "NO"


def manual(text, name, key):
    """Parse one Sphinx signature. Preserve newlines, including explicit continuations."""
    marker = r"(?m)^[ \t]*\.\. function::[ \t]+(?:\w+\.)?" + re.escape(name) + r"\("
    matches = list(re.finditer(marker, text))
    if len(matches) != 1:
        return [UNKNOWN, None]
    offset = matches[0].end()
    first = text.count("\n", 0, offset) + 1
    lines = []
    for line in text[offset:offset+8192].splitlines()[:12]:
        if not line.strip() or (lines and not line.startswith((" ", "\t"))):
            break
        lines.append(line.rstrip())
        if not lines[-1].endswith(")"):
            continue
        try:
            code = ast.parse("def f(" + "\n".join(lines) + ": pass")
        except (SyntaxError, ValueError, RecursionError):
            continue
        if (len(code.body) == 1 and isinstance(code.body[0], ast.FunctionDef)
                and len(code.body[0].body) == 1 and isinstance(code.body[0].body[0], ast.Pass)):
            return [declared(code.body[0].args, key), [first, first + len(lines) - 1]]
    return [UNKNOWN, [first, first + max(0, len(lines) - 1)]]


def unique_binding(scope, name, kind):
    """Reject aliases and conditional or repeated bindings visible in this scope."""
    hits = []
    stack = list(scope.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name == name:
                hits.append(node)
        elif isinstance(node, ast.alias):
            if (node.asname or node.name.split('.')[0]) in (name, '*'):
                return None
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)) and node.id == name:
            return None
        else:
            stack.extend(ast.iter_child_nodes(node))
    if len(hits) != 1 or hits[0] not in scope.body or not isinstance(hits[0], kind):
        return None
    return hits[0] if not hits[0].decorator_list else None


def forward(tree, fn, key):
    """Recognize one direct, unconditional local constructor call, no dispatch simulation."""
    kw = fn.args.kwarg.arg
    body = fn.body[:]
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    if len(body) != 2 or not isinstance(body[0], ast.Assign) or not isinstance(body[1], ast.Return):
        return UNKNOWN, None
    stmt, ret = body
    if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
        return UNKNOWN, None
    call = stmt.value
    if not isinstance(call, ast.Call) or call.args or not isinstance(call.func, ast.Name):
        return UNKNOWN, None
    if any(isinstance(n, ast.arg) and n.arg == call.func.id for n in ast.walk(fn.args)):
        return UNKNOWN, None
    if any(isinstance(n, ast.Name) and n.id == call.func.id and not isinstance(n.ctx, ast.Load)
           for n in ast.walk(fn)):
        return UNKNOWN, None
    if not any(isinstance(n, ast.Name) and n.id == stmt.targets[0].id for n in ast.walk(ret)):
        return UNKNOWN, None
    splats = [k.value for k in call.keywords if k.arg is None]
    if len(splats) != 1 or not isinstance(splats[0], ast.Name) or splats[0].id != kw:
        return UNKNOWN, None
    if sum(isinstance(n, ast.Name) and n.id == kw for n in ast.walk(fn)) != 1:
        return UNKNOWN, None
    if any(not isinstance(k.value, (ast.Constant, ast.Name)) for k in call.keywords):
        return UNKNOWN, None
    cls = unique_binding(tree, call.func.id, ast.ClassDef)
    if cls is None or cls.bases or cls.keywords:
        return UNKNOWN, None
    if any(getattr(n, 'name', '') == '__new__' for n in cls.body):
        return UNKNOWN, None
    init = unique_binding(cls, '__init__', ast.FunctionDef)
    if init is None or init.args.kwarg or init.args.vararg:
        return UNKNOWN, None
    args = init.args.posonlyargs + init.args.args
    if not args or args[0].arg != 'self' or len(init.args.posonlyargs) > 1:
        return UNKNOWN, None
    supplied = {k.arg for k in call.keywords if k.arg}
    required = {a.arg for a in args[1:len(args)-len(init.args.defaults)]}
    required.update(a.arg for a, d in zip(init.args.kwonlyargs, init.args.kw_defaults) if d is None)
    if not required <= supplied | {key} or any(declared(init.args, x) != 'YES' for x in supplied):
        return UNKNOWN, None
    trace = dict(call_line=call.lineno, constructor=cls.name,
                 constructor_lines=[init.lineno, init.end_lineno])
    if key in supplied or key == args[0].arg:
        return 'NO', trace
    return declared(init.args, key), trace


def source(tree, name, key):
    fn = unique_binding(tree, name, ast.FunctionDef)
    if not fn:
        return [UNKNOWN, None, None]
    decision, trace = declared(fn.args, key), None
    if decision == UNKNOWN and fn.args.kwarg:
        decision, trace = forward(tree, fn, key)
    return [decision, [fn.lineno, fn.end_lineno], trace]
