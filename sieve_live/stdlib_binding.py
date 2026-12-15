"""Opt-in CPython diagnostic. Only use with local unmodified standard-library source."""
import ast
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

from . import keyword_evidence as original

PAIRS = {'heapq': '_heapq', 'bisect': '_bisect', 'dis': 'opcode', 'tokenize': 'token'}
HELPER = Path(__file__).with_name('_stdlib_exports.py')


def probe(module):
    """Only the constant helper decides which dependency to import."""
    if module not in PAIRS or sys.implementation.name != 'cpython':
        return None
    started = time.monotonic_ns()
    try:
        raw = subprocess.check_output([sys.executable, '-I', '-S', '-B', str(HELPER), module],
                                      timeout=5, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE)
        result = json.loads(raw)
        if (result['target'] != module or result['dependency'] != PAIRS[module]
                or result['runtime'] != sys.version or result['policy'] not in ('public', '__all__')
                or not result['identity'] or type(result['names']) is not list
                or not all(type(n) is str and n.isidentifier() for n in result['names'])):
            return None
    except (subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError):
        return None
    result['elapsed_us'] = (time.monotonic_ns() - started) // 1000
    return result


class MaskStars(ast.NodeTransformer):
    def visit_ImportFrom(self, node):
        if any(alias.name == '*' for alias in node.names):
            return ast.copy_location(ast.Pass(), node)
        return node


def other_binding(tree, name):
    # These name stores are not represented by ast.Name(Store).
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.name == name:
            return True
        if type(node).__name__ in ('MatchAs','MatchStar','MatchMapping') and (
                getattr(node, 'name', None) == name or getattr(node, 'rest', None) == name):
            return True
        if isinstance(node, ast.Global) and name in node.names:
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in (
                'exec','eval','globals','locals','vars'):
            return True
    return False


def assess(module, tree, queries):
    """Return original or narrowly recovered declaration evidence and a separate receipt.

    A receipt applies only to this tree and process. No file-supplied namespace or
    cached receipt is accepted. A recovered declaration still requires manual agreement.
    """
    queries = list(queries)
    answers = [original.source(tree, fn, key) for fn, key in queries]
    stars = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
             and any(a.name == '*' for a in n.names)]
    if (not stars or module not in PAIRS or any(n.level or n.module != PAIRS[module]
            or len(n.names) != 1 for n in stars)):
        return answers, None
    masked = MaskStars().visit(deepcopy(tree))
    candidates = {}
    for i, (name, key) in enumerate(queries):
        if answers[i][0] != original.UNKNOWN or other_binding(tree,name):
            continue
        fn = original.unique_binding(masked, name, ast.FunctionDef)
        if not fn or fn.args.kwarg:
            continue
        candidates[i] = [original.declared(fn.args,key), [fn.lineno,fn.end_lineno], None]
    if not candidates:
        return answers, None
    receipt = probe(module)
    if receipt is None:
        return answers, dict(target=module, status='UNAVAILABLE')
    names = receipt.pop('names')
    receipt.update(status='OBSERVED', export_count=len(names),
                   names_sha256=sha256(json.dumps(names,separators=(',',':')).encode()).hexdigest(),
                   star_lines=[n.lineno for n in stars],
                   collisions={queries[i][0]:queries[i][0] in names for i in candidates})
    for i, value in candidates.items():
        if not receipt['collisions'][queries[i][0]]:
            answers[i] = value
    return answers, receipt
