from base import *
def url(rel,res,base='https://docs.example.org/pkg/v1/readme.html?x=1'):
 return [[base,rel],res]
def glob(pattern,names,want):return [[pattern,names.split()],sorted(want.split())]
def ver(values,order):
 a=values.split();return [a,[a[int(x)] for x in order]]
def clusters(*xs):return [''.join(xs),list(xs)]
def csv(inp,out):return [inp,out]
REJ={'reject':True}
pub={
 'CSV':[csv('i,d\n0,"a\nb"\n',[['i','d'],['0','a\nb']]),csv('\ufeffk,a,b\n001,NA,\n',[['k','a','b'],['001','NA','']]),csv('v,x\n"a""b",  c \n',[['v','x'],['a"b','  c ']]),csv('h,v\r\n中,"a,b"\r\n',[['h','v'],['中','a,b']])],
 'JSON':[['{"n":9007199254740993}',{'n':9007199254740993}],['[3,]',REJ],['[NaN]',REJ],['["\\u7b54","a/b"]',['答','a/b']]],
 'URL':[url('?lang=cn#h','https://docs.example.org/pkg/v1/readme.html?lang=cn#h'),url('https://bücher.example/a b','https://xn--bcher-kva.example/a%20b'),url('%2e%2e/index','https://docs.example.org/pkg/index'),url('//OTHER.test:443/ok','https://other.test/ok')],
 'HTML':[['<a href="x">a<i>b</i> c</a>',['ab c']],['<a href="y">R&amp;D&nbsp;2026</a>',['R&D\xa02026']],['<p><a href="z">see <b>this',['see this']],['<a href="x">one<a href="y">two</a>',['one','two']]],
 'VERSION':[ver('2.0.0 2.0.0-rc.2 1.9.9','210'),ver('1.1.1+z 1.1.1+a 1.1.1','012'),ver('1.0.0-10 1.0.0-2 1.0.0-alpha','102'),ver('2.0.1-a 2.0.1-B','10')],
 'GLOB':[glob('**/*.ts','a.ts sub/d.ts sub/u/f.js','a.ts sub/d.ts'),glob('**/*.py','.env/a.py src/.x.py x.txt','.env/a.py src/.x.py'),glob('src/[ab].js','src/A.js src/a.js src/c.js','src/a.js'),glob('pkg/*.md','pkg/H.md pkg/doc/X.md pkg/y.ts','pkg/H.md')],
 'TIME':[['1970-01-01T00:00:00.012345Z',12345],['2025-03-01T12:30:00',REJ],['2025-02-29T00:00:00Z',REJ],['1969-12-31T23:59:59.999999+00:00',-1]],
 'TEXT':[clusters('e\u0301','t'),clusters('🇫🇷','!'),clusters('👩🏽‍🔬','a'),clusters('Z','\r\n','1')]}
hold={
 'CSV':[csv('code,ref\r\n003,"a,b"\r\n',[['code','ref'],['003','a,b']]),csv('item,text\n8,"x\r\ny"\n',[['item','text'],['8','x\r\ny']]),csv('n,q\n"a""x","""ok"""\n',[['n','q'],['a"x','"ok"']]),csv('\ufeff编号,备注,空\n0009,NULL,\n',[['编号','备注','空'],['0009','NULL','']]),csv('a,b\n 中 ,  x  \n,""\n',[['a','b'],[' 中 ','  x  '],['','']])],
 'JSON':[['{"a":[9223372036854775807,-9007199254740995,null]}',{'a':[9223372036854775807,-9007199254740995,None]}],['{"p":false,"s":"001","b":[true,0,"中"]}',{'p':False,'s':'001','b':[True,0,'中']}],['{"v":Infinity}',REJ],['{"x":1,}',REJ],['[1,/*note*/2]',REJ]],
 'URL':[url('../图 表?x=1#ref','https://docs.example.org/pkg/%E5%9B%BE%20%E8%A1%A8?x=1#ref'),url('//EXAMPLE.NET:443','https://example.net/'),url('a/%2E./%7E','https://docs.example.org/pkg/v1/%7E'),url('#p2','https://docs.example.org/pkg/v1/readme.html?x=1#p2'),url('https://例子.测试/文','https://xn--fsqu00a.xn--0zwm56d/%E6%96%87')],
 'HTML':[['<a href="/a">A<!-- x -->B&#x26;<b>C</b></a>',['AB&C']],['<a href="a">Über&nbsp;来源</a> / <a href="b"> 乙 </a>',['Über\xa0来源',' 乙 ']],['<a href="x">x<a href="y">y</a>z',['x','y']],['<div>intro<a href="z"><i>see</i> now',['see now']],['<a href="y">x&NotEqualTilde;y</a>',['x\u2242\u0338y']]],
 'VERSION':[ver('1.0.0-alpha.11 1.0.0-alpha.2 1.0.0-alpha 1.0.0','2103'),ver('1.10.0 1.9.12 2.0.0-beta 2.0.0','1023'),ver('2.1.0+xyz 2.1.0+abc 2.1.0-rc.1 2.1.0','2013'),ver('3.0.0-a2 3.0.0-a10 3.0.0-B 3.0.0-1','3210'),ver('1.0.0-rc.1 1.0.0-beta.11 1.0.0-beta.2 1.0.0-beta 1.0.0','32104')],
 'GLOB':[glob('*.py','x.py X.PY d/x.py .hidden.py','x.py .hidden.py'),glob('src/**/t?.js','src/t1.js src/a/tb.js src/a/b/t2.js src/t10.js','src/t1.js src/a/tb.js src/a/b/t2.js'),glob('docs/[a-c]*.md','z/docs/a.md docs/a.md docs/c23.md docs/D.md','docs/a.md docs/c23.md'),glob('**/data/*.csv','data/1.csv z/data/.2.csv z/data/d/2.csv','data/1.csv z/data/.2.csv'),glob('foo/*/bar.txt','foo/a/bar.txt foo/.d/bar.txt foo/a/b/bar.txt','foo/a/bar.txt foo/.d/bar.txt')],
 'TIME':[['1970-01-01T05:45:00.120007+05:45',120007],['1969-12-31T19:59:59.250004-04:00',-749996],['2024-02-29T00:00:00Z',1709164800000000],['2026-04-31T00:00:00+00:00',REJ],['2025-06-17T21:09:12.8',REJ]],
 'TEXT':[clusters('甲','a\u0308\u0323','Z'),clusters('🇨🇳','🇯🇵','🇩'),clusters('👨‍👩‍👧‍👦','👍🏿'),clusters('3️⃣','*️⃣','!'),clusters('x','\r\n','a','\n')]}
assert list(T)==list(pub)==list(hold)
for k in T:
 assert len(pub[k])==4 and len(hold[k])==5
 assert len({dump(x) for x,y in pub[k]+hold[k]})==9
if __name__=='__main__':
 save('public.json',pub);save('hidden.json',hold)
