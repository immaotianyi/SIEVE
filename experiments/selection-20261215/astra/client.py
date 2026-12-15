from pathlib import Path
import subprocess,json,time,os,queue,threading,hashlib,sys
H=Path(__file__).resolve().parent
MODEL='gpt-6.3-astra'
class Runner:
 def __init__(self):
  self.q=queue.Queue(); self.n=0
  opts=['codex','app-server','--stdio']
  for name in ['shell_tool','shell_snapshot','multi_agent','plugins','memories','apps','hooks','goals','js_repl','collaboration_modes']:
   if name not in ('collaboration_modes','js_repl'):opts.extend(['-c','features.'+name+'=false'])
  opts+=['-c','web_search="disabled"','-c','model_reasoning_effort="medium"']
  self.p=subprocess.Popen(opts,cwd=H/'empty',stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=1,text=True)
  def feed():
   for line in self.p.stdout:
    self.q.put(json.loads(line))
   self.q.put(None)
  threading.Thread(target=feed,daemon=True).start()
 def send(self,method,params,expect=True):
  self.n+=1
  msg=dict(method=method,params=params)
  if expect:msg['id']=self.n
  self.p.stdin.write(json.dumps(msg)+'\n');self.p.stdin.flush()
  if expect:
   while True:
    a=self.read()
    if a.get('id')==self.n and 'method' not in a:
     if 'error' in a:raise RuntimeError(str(a['error'].get('message','error'))[:290])
     return a['result']
 def read(self):
  a=self.q.get(timeout=190)
  if a is None: raise RuntimeError('server exited')
  if 'method' in a and 'id' in a:raise RuntimeError('unexpected request '+a['method'])
  return a
 def start(self):
  self.send('initialize',dict(clientInfo=dict(name='sieve-eval',version='0.1.0'),capabilities=dict(experimentalApi=True)))
  self.send('initialized',{},False)
  t=self.send('thread/start',dict(model=MODEL,cwd=str(H/'empty'),ephemeral=True,sandbox='read-only',approvalPolicy='never',developerInstructions='This is an isolated offline engineering selection exercise. Never use built-in tools, shell, files, web, or other agents. Your only interface is the supplied decision protocol. Use the returned observations. Output only the requested JSON.',config={'model_reasoning_effort':'medium','web_search':'disabled'}))
  self.tid=t['thread']['id']
  self.identity=dict(id_sha256=hashlib.sha256(self.tid.encode()).hexdigest(),model=t['model'],provider=t['modelProvider'],effort=t['reasoningEffort'],ephemeral=t['thread'].get('ephemeral'))
  return self.identity
 def turn(self,text,schema):
  k=self.send('turn/start',dict(threadId=self.tid,input=[dict(type='text',text=text)],effort='medium',outputSchema=schema))
  msgs=[];usage=[];items=[];start=time.monotonic()
  while True:
   if time.monotonic()-start>260:raise TimeoutError()
   a=self.read();m=a.get('method');q=a.get('params') or {}
   if q.get('threadId') not in (None,self.tid):raise RuntimeError('thread mismatch')
   if m=='thread/tokenUsage/updated':usage.append(q['tokenUsage'])
   if m=='item/completed':
    item=q['item'];items.append(item['type'])
    if item['type']=='agentMessage':msgs.append(item['text'])
    elif item['type'] not in ('reasoning','userMessage','plan'):raise RuntimeError('Non-protocol action '+item['type'])
   if m=='turn/completed':
    end=q['turn']
    if end['status']!='completed': raise RuntimeError(str(end.get('error'))[:250])
    if not usage or not msgs:raise RuntimeError('missing usage or answer '+str(items))
    return dict(usage=usage[-1],items=items,updates=len(usage),response=msgs[-1],ms=round(1000*(time.monotonic()-start)))
 def close(self):
  self.p.stdin.close()
  try:self.p.wait(4)
  except subprocess.TimeoutExpired:self.p.terminate()
if __name__=='__main__':
 a=Runner()
 try:
  print(a.start(),flush=True)
  schema={'type':'object','required':['ready'],'properties':{'ready':{'type':'boolean'}},'additionalProperties':False}
  for q in ['Return ready true.','Now return ready false.']:print(a.turn(q,schema),flush=True)
 finally:a.close()
