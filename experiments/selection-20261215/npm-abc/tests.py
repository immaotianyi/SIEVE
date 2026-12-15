from policy import check,pick
from shared import *
from oracle import adjudicate
from score import score
t=dict(types=1,cap=100)
m=dict(name='control-a',license='MIT',version='1.0.0',dist=dict(unpackedSize=100,integrity='synthetic'),types='x.d.ts')
f={'index.js':50,'x.d.ts':30,'package.json':20}
count=0
for attrs,valid in [({},True),({'dependencies':{'a':'1'}},False),({'peerDependencies':{'a':'1'}},False),({'optionalDependencies':{'a':'1'}},False),({'license':'GPL-3.0'},False),({'types':''},False),({'exports':{'./sub':'./index.js'}},False),({'gypfile':True},False),({'scripts':{'install':'anything'}},False)]:
 assert check(m|attrs,t)['ok']==valid
 assert adjudicate('control-a',m|attrs,f,**t)['eligible']==valid
 count+=2
assert check(m,dict(types=1,cap=99))['ok']==False
assert adjudicate('control-a',m,f,99,1)['eligible']==False
assert adjudicate('control-a',m|dict(main='absent.js'),{'x.d.ts':30,'package.json':20},**t)['eligible']==False
assert adjudicate('control-a',m|dict(types='absent.d.ts'),f,**t)['eligible']==False
assert check({},t)['ok'] is None
assert pick([]) is None
assert pick([dict(pkg='b',ok=True,size=1),dict(pkg='a',ok=True,size=1)])=='a'
count+=7
bad=dict(eligible=False); ok=dict(eligible=True,size=2);u=dict(eligible=None)
for opts,choice,decision in [([bad],None,'correct_empty'),([bad],0,'false_positive'),([ok],None,'miss'),([ok,ok],1,'optimal'),([ok,ok|dict(size=3)],1,'larger'),([ok,u],0,'unresolved')]:
 assert score(dict(enumerate(opts)),choice)['decision']==decision
 count+=1
print(count,'controls passed')
