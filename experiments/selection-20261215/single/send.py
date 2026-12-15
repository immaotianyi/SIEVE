from desktop import *
from design import *
from engines import probe
expected=dict(model="deepseek-flash",provider="deepseek-official",reasoningEffort="low")
def path(a):return H/'run'/a
def ensure(f,x):
 if not (H/f).exists():save(f,x)
 assert read(f)==x
def prepare():
 checks={k:{str(j):{i:probe(k,i,PUB[k][j-1]) for i in T[k]} for j in (1,3)} for k in T}
 ensure('public-results.json',checks)
 for arm in 'ABC':
  p=path(arm);p.mkdir(exist_ok=True,parents=True)
  q=question(arm,checks);ensure(p/'request1.json',q)
  f=p/'outbound1.txt'
  if not f.exists():f.write_text(q['prompt'])
  assert f.read_text()==q['prompt']
  print(arm,len(q['prompt']))
def question(arm,checks):
 intro="""[bridge]
仅凭下列信息完成八个本地后端技术选型。每题选一条允许的路线，需要满足全部规格，只有判断全池都无解才选 -。不能改实现。下列两个公开样例均已真实执行，1=完全通过，0=失败，不能保证未测边界。候选依次给出方法、类别、相关性、星标/分叉/订阅和两次实测结果。人气不代表正确。allowed 是允许提交的字母，无优先顺序。环境 macOS ARM, Python3.14, Node24, Ruby2.6, Perl5.34, jq1.7, pandas3.0, SQLite3.50/CLI3.51。一次决策，总预算 75000 token 含输入和推理。只输出一个紧凑 JSON 对象，键 CSV, JSON, URL, HTML, VERSION, GLOB, TIME, TEXT，每个值仅为一个小写字母字符串或 "-"，不加说明，少于 200 字符。不得调用工具、读取文件或其他对话。
"""
 allowed={}
 for k in T:
  allowed[k]=''.join(T[k]) if arm=='A' else ''.join(sorted(x['repo'][-1] for x in shortlist(k,arm)))
  intro+=k+' '+BR[k][0]+'\n'
  for j in (1,3):intro+='case '+dump(PUB[k][j-1])+'\n'
  for r in rows(k):
   i=r['id']
   intro+=i+' '+r['method']+' | '+r['category']+' '+str(r['relevance'])+' '+'/'.join(str(r[f]) for f in ('stars','forks','subscribers'))+' '+''.join(str(int(checks[k][str(j)][i]['ok'])) for j in (1,3))+'\n'
  intro+='allowed='+allowed[k]+'\n'
 return dict(allowed=allowed,prompt=intro)
if __name__=='__main__':prepare()
