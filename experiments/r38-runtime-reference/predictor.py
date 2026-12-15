"""Static declarations only. Run in an isolated process without importing the targets."""
import ast
import hashlib
import os
import re
import sys
import sysconfig
import time

MODULES = ('base64', 'statistics', 'textwrap', 'json')
LIMIT = 262144
UNKNOWN = 'UNKNOWN'


def blob(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def check_manual(data, receipt, name, pin):
    if (receipt['path'] != f'Doc/library/{name}.rst' or receipt['commit'] != pin
            or receipt['repo'] != 'python/cpython' or receipt['blob'] != blob(data)
            or len(data) != receipt['bytes'] or not 0 < len(data) <= LIMIT):
        raise ValueError('manual binding mismatch')


def signature(args, key):
    named = {x.arg for x in args.args + args.kwonlyargs}
    if key in named:
        return 'YES'
    return UNKNOWN if args.kwarg else 'NO'


def document(text, function, key):
    # Be conservative about non-Python Sphinx optional-argument notation.
    pattern = r'(?m)^\s*?\.\. function::[ \t]+(?:\w+\.)?' + re.escape(function) + r'\('
    matches = list(re.finditer(pattern, text))
    if len(matches) != 1:
        return [UNKNOWN, None]
    start = matches[0].end()
    line = text.count('\n', 0, start) + 1
    lines = []
    for piece in text[start:].splitlines()[:12]:
        lines.append(piece.strip())
        if not lines[-1].endswith(')'):
            continue
        try:
            tree = ast.parse('def f(' + ' '.join(lines) + ': pass')
        except SyntaxError:
            continue
        if len(tree.body) == 1 and isinstance(tree.body[0], ast.FunctionDef):
            return [signature(tree.body[0].args, key), [line, line + len(lines) - 1]]
    return [UNKNOWN, [line, line]]


def source(tree, function, key):
    hits = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == function]
    if len(hits) != 1:
        return [UNKNOWN, None]
    node = hits[0]
    value = UNKNOWN if node.decorator_list else signature(node.args, key)
    return [value, [node.lineno, node.end_lineno]]


def combine(doc, src):
    return doc if doc == src and doc in ('YES', 'NO') else UNKNOWN


def read(path):
    with open(path, 'rb') as f:
        data = f.read(LIMIT + 1)
    if not 0 < len(data) <= LIMIT:
        raise ValueError('byte cap')
    return data


def predict(root, tasks, pin, receipts):
    if sys.version_info[:3] != (3, 12, 16):
        raise ValueError('requires the frozen interpreter version')
    channels, rows = [], []
    for module in MODULES:
        doc, tree = None, None
        receipt = receipts[module]
        try:
            data = read(os.path.join(root, module + '.rst'))
            check_manual(data, receipt, module, pin)
            doc = data.decode('utf8')
        except (KeyError, OSError, ValueError):
            pass
        channels.append(dict(receipt, route='manual', module=module, verified=doc is not None))
        rel = 'json/__init__.py' if module == 'json' else module + '.py'
        info = dict(route='installed_source', path=rel, module=module)
        begin = time.monotonic_ns()
        try:
            data = read(os.path.join(sysconfig.get_path('stdlib'), rel))
            info.update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
            tree = ast.parse(data)
        except (OSError, SyntaxError, ValueError):
            pass
        info.update(verified=tree is not None, elapsed_us=(time.monotonic_ns()-begin)//1000)
        channels.append(info)
        for qid, group, fn, key, *_ in tasks:
            if module != group:
                continue
            d = document(doc, fn, key) if doc is not None else [UNKNOWN, None]
            s = source(tree, fn, key) if tree is not None else [UNKNOWN, None]
            rows.append(dict(id=qid, module=module, function=fn, keyword=key,
                             manual=d, source=s, answer=combine(d[0], s[0])))
    if set(MODULES).intersection(sys.modules):
        raise RuntimeError('target imported during prediction')
    return dict(channels=channels, rows=rows, target_imports=0, python=sys.version.split()[0])


if __name__ == '__main__':
    print(repr(predict(*ast.literal_eval(sys.stdin.read()))))
