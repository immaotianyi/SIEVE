"""Child of stdlib_binding. Only four literal dependency imports are supported."""
import hashlib
import json
import sys


def snapshot(namespace):
    if '__getattr__' in namespace or '__dir__' in namespace:
        raise ValueError('dynamic namespace')
    if '__all__' in namespace:
        policy = '__all__'
        names = namespace['__all__']
        if type(names) not in (list, tuple):
            raise ValueError('unsupported __all__')
    else:
        policy = 'public'
        names = [n for n in namespace if type(n) is str and not n.startswith('_')]
    if len(names) > 4096 or not all(type(n) is str and n.isidentifier() and n in namespace
                                    for n in names):
        raise ValueError('unresolved export')
    return policy, sorted(set(names))


def collect(target):
    if target == 'heapq':
        import _heapq as dep
    elif target == 'bisect':
        import _bisect as dep
    elif target == 'dis':
        import opcode as dep
    elif target == 'tokenize':
        import token as dep
    else:
        raise ValueError('unsupported target')
    if target in sys.modules:
        raise ValueError('target import')
    policy, names = snapshot(vars(dep))
    origin = dep.__spec__.origin
    if origin in ('built-in', 'frozen'):
        identity = origin
    else:
        with open(origin, 'rb') as stream:
            data = stream.read(8388609)
        if not 0 < len(data) <= 8388608:
            raise ValueError('unbounded dependency')
        identity = hashlib.sha256(data).hexdigest()
    return dict(target=target, dependency=dep.__name__, identity=identity, policy=policy,
                runtime=sys.version, names=names)


if __name__ == '__main__':
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise SystemExit('requires -I -S -B')
    print(json.dumps(collect(sys.argv[1])))
