from desktop import *
from design import *
expected={'model':'deepseek-flash','provider':'deepseek-official','reasoningEffort':'max'}
def envelope(a,n,req):
 intro='[bridge]\n仅以紧凑 JSON 作答，少于 1400 字符。不得调用工具、访问文件或其他会话。试跑由外部程序完成。本轮只输出一个对象，不附说明。键名严格为 CSV, JSON, URL, HTML, VERSION, GLOB, TIME, TEXT。'
 if n==1 and a=='A':fmt='每个键的值是对象，字段 six 为互不重复的六个候选小写字母连写，test 为菜单编号字符串。'
 elif n==3:fmt='每个键的值是对象，字段 choice 为本组已试跑的一个小写字母或 "-"，note 为简短中文依据和风险（不超过60字）。'
 else:fmt='每个键的值仅为一个菜单编号字符串（"1"、"2"、"3"、"4"）。'
 return intro+fmt+'\n'+req['prompt']
def path(a):return H/'run'/a
def new_data(a,n,req):
 d=path(a);d.mkdir(mode=0o700,parents=True,exist_ok=True)
 out=d/f'request{n}.json'
 if not out.exists():save(out,req)
 assert read(out)==req
 msg=envelope(a,n,req)
 p=d/f'outbound{n}.txt'
 if not p.exists():p.write_text(msg)
 assert msg==p.read_text()
 return msg
def start(a,n,req):
 assert a in 'ABC' and 1<=n<=3
 if n==1 and a!='A':assert (path('ABC'['ABC'.index(a)-1])/'gate.json').exists()
 if n!=1:assert read(path(a)/f'answer{n-1}.json')['accepted']
 msg=new_data(a,n,req)
 t=new(a);tid=t['taskId']
 tag=f'append-{a}-{n}'
 if not (pr/(tag+'-result.json')).exists():
  if not (pr/(tag+'-body.json')).exists():
   x=inspect_session(t)
   assert not x['running']
   v=x['projections']['values']
   assert t['agentPreset']=='chat' and v.get('agentPreset')=='chat'
   if n==1:assert x.get('blank') and not sum(v['tokenUsage'].values())
   nxt=(v.get('modelSelection') or {}).get('next')
   if nxt:assert all(nxt[k]==value for k,value in expected.items()),nxt
   defaultfile=(Path.home()/'.dsh/profiles/desktop/cordis.patch.yml').read_text()
   assert 'name: "@deepseek-ai/dsh-agent-default-model"\n  config:\n    provider: deepseek-official\n    model: deepseek-flash\n    reasoningEffort: max' in defaultfile
  r=bridge('/tasks/append',tag,dict(taskId=tid,kind='instruction',message=msg,mode='queue'))
  assert r.get('accepted'),r.keys()
  print(a,n,'submitted',r.get('round'),flush=True)
 return t
if __name__=='__main__':start('A',1,brief('A'))
