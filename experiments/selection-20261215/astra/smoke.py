from engines import *
cases=dict(CSV=['a,b\n1,2\n',[['a','b'],['1','2']]],JSON=['[2,3]',[2,3]],HTML=['<a href="y">ok</a>',['ok']],URL=[['https://host.test/sub/file','ok'],'https://host.test/sub/ok'],VERSION=[['1.0.1','1.0.0'],['1.0.0','1.0.1']],GLOB=[['*.txt',['a.txt','b.md']],['a.txt']],TIME=['1970-01-01T00:00:05Z',5000000],TEXT=['ab',['a','b']])
a=[(k,i,probe(k,i,cases[k])) for k in T for i in T[k]]
print(len(a),'smoke',sum(v['ok'] for k,i,v in a),'ok')
for k,i,v in a:
 if not v['ok']:print(k,i,v)
