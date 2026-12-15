"""New cases only. No input, prediction or stored reference access."""
import difflib
from io import StringIO
import json
import sys
import textwrap


def cases():
    return [
        ('N1', json.dump, lambda: ({'z':1}, StringIO()), 'sort_keys', True),
        ('N2', json.load, lambda: (StringIO('{}'),), 'sort_keys', True),
        ('N3', textwrap.wrap, lambda: ('a bb',), 'initial_indent', '>'),
        ('N4', textwrap.shorten, lambda: ('one two', 5), 'max_lines', 2),
        ('N5', difflib.get_close_matches, lambda: ('a', ['a']), 'cutoff', 0.6),
        ('N6', difflib.get_close_matches, lambda: ('a', ['a']), 'limit', 1)
    ]


def check(i, fn, fresh, key, value):
    row = dict(id=i, control=False, observed='UNKNOWN')
    try:
        fn(*fresh())
        row['control'] = True
        fn(*fresh(), **{key:value})
        row['observed'] = 'YES'
    except Exception as e:
        row['error'] = str(e)[:180]
        if row['control'] and type(e) is TypeError and any(
            f"{reason} '{key}'" in str(e) for reason in
            ['unexpected keyword argument','multiple values for keyword argument']):
            row['observed'] = 'NO'
    return row


if __name__ == '__main__':
    if sys.version_info[:3] != (3,12,16) or not sys.flags.isolated or not sys.flags.no_site:
        raise ValueError('wrong runtime')
    print(json.dumps([check(*c) for c in cases()]))
