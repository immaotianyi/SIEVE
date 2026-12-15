"""Run only eight specified, in-memory standard-library calls in a fresh interpreter."""
import base64
import hashlib
import json
import statistics
import sys
import textwrap
import time

# Inputs are literal constants, independent of predictor output. No imported fixture code.
CASES = [
    ('K1', base64.b64decode, (b'YQ==',), 'validate', True),
    ('K2', base64.urlsafe_b64decode, (b'YQ==',), 'validate', True),
    ('K3', statistics.quantiles, ([1, 2, 3, 4],), 'method', 'inclusive'),
    ('K4', statistics.median, ([1, 2, 3],), 'method', 'inclusive'),
    ('K5', textwrap.shorten, ('one two three', 7), 'placeholder', '...'),
    ('K6', textwrap.indent, ('a', ' '), 'predicate', None),
    ('K7', json.dumps, ({'z': 1},), 'sort_keys', True),
    ('K8', json.loads, ('{"z":1}',), 'sort_keys', True),
]


def classify(error, keyword):
    if error is None:
        return 'YES'
    if type(error) is TypeError and f"unexpected keyword argument '{keyword}'" in str(error):
        return 'NO'
    return 'UNKNOWN'


def invoke(qid, fn, args, key, value):
    row = dict(id=qid, keyword=key, control='FAILED', observed='UNKNOWN')
    try:
        fn(*args)
    except Exception as e:
        row['control_error'] = type(e).__name__
        return row
    row['control'] = 'OK'
    try:
        result = fn(*args, **{key: value})
        row.update(observed=classify(None, key), result_type=type(result).__name__)
    except Exception as e:
        row.update(observed=classify(e, key), error=type(e).__name__, message=str(e)[:220])
    return row


if __name__ == '__main__':
    if sys.version_info[:3] != (3, 12, 16) or not sys.flags.isolated or not sys.flags.no_site:
        raise RuntimeError('wrong interpreter or isolation flags')
    begin = time.monotonic_ns()
    rows = [invoke(*case) for case in CASES]
    elapsed = (time.monotonic_ns() - begin) // 1000
    with open(sys.executable, 'rb') as f:
        binary = hashlib.file_digest(f, 'sha256').hexdigest()
    print(json.dumps(dict(python=sys.version.split()[0], binary_sha256=binary, rows=rows,
                          control_and_keyword_us=elapsed)))
