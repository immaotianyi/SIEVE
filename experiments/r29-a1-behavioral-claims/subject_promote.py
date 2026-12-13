def promote(before, after, used, meta_limit=1):
    if type(used) is not int or used < 0:
        raise GateError('invalid meta iteration count')
    if used >= meta_limit:
        return 'STOP_META_BUDGET'
    if len(before) != len(after) or not before or any(type(v) is not bool for v in before+after):
        return 'RETAIN'
    if any(a and not b for a,b in zip(before,after)) or sum(after) <= sum(before):
        return 'RETAIN'
    return 'ACCEPT_FOR_NEXT_RUN'
