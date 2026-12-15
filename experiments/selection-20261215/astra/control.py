from harness import *
k='TEXT';sel='abcdef'
first=json.loads(read('initial/run/A/answer1.json')['response'])
assert extract('A',first)[0]['TEXT']=='adbceg'
# Synthetic record to check the session transport only, not an experiment or recommendation.
dummy={k:dict(calls={i:dict(ok=False,actual=[]) for i in sel},test='1')}
assert begin('CONTROL',k,sel)['decision']=='RECORDING_STARTED_NOT_AUTHORIZATION'
z=end('CONTROL',k,sel,[dummy,dummy])
assert z['diagnostic']['completed']==1 and z['diagnostic']['actions']==12
print('format normalization ok, 12-action transport OK, no outcome labels or performance scores')
