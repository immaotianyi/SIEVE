from shared import *
import csv,html
esc=lambda x:html.escape(str(x))
S=get('run/summary.json');G=get('github.json')
R={a:get('run/'+a+'.json') for a in 'ABC'}
E={a:get('run/'+a+'-evaluation.json') for a in 'ABC'}
D={'optimal':'最小','larger':'合格偏大','correct_empty':'正确留空','false_positive':'不合格','unresolved':'未知','miss':'漏选'}
F={'size':'超限','types':'声明字段或路径','entry':'根入口','dependencies':'运行依赖','peerDependencies':'同伴依赖','optionalDependencies':'可选依赖','license':'许可标识','install':'安装钩子'}
rows=[];allc=[];data=[]; decisions=[]
for i,(k,t) in enumerate(T.items()):
 e=[E[a][k] for a in 'ABC'];ref=e[0]
 target='待定' if ref['unknown'] else '、'.join(ref['optimal']) or '无合格包'
 label=t['label'].split('（')[0]
 group=lambda x:'候选已变' if x else '未变'
 selected={a:{r['pkg']:r for r in R[a][k]['rows']} for a in 'ABC'}
 def cell(r):return '<td><b>'+esc(r['choice'] or '—')+'</b><small class="'+r['decision']+'">'+D[r['decision']]+'</small></td>'
 mismatch=len(set(x['choice'] for x in e))>1;diff=set(selected['B'])!=set(selected['C'])
 rows.append(f'<tr data-id="{i}" data-diff="{int(mismatch)}" data-list="{int(diff)}"><td><button type="button" aria-label="查看 {esc(label)}">{i+1:02}　{esc(label)}</button></td>'+''.join(cell(r) for r in e)+f'<td>{esc(target)}<small>'+('无法确定' if ref['unknown'] else (f"{ref['minimum']:,} B" if ref['minimum'] else '全池均不合格'))+'</small></td></tr>')
 decisions.append([k,t['label'],t['cap'],t['types'],target,ref['minimum']]+[v for x in e for v in (x['choice'],x['decision'],x['outcome'],x['categories'])])
 c=[]
 for r in t['rows']:
  p=r['pkg'];x=get('ref/'+key(p)+'.json')['proof'];m=get('snap/'+key(p)+'.json')
  methods=[selected[a].get(p,{}).get('lane','') for a in 'ABC']
  eligible='未知' if x['eligible']==None else '合格' if x['eligible'] else '、'.join(F[f] for f in x['fail'])
  c.append(dict(name=p,version=m['version'],repo=G[p]['repo'],category=r['category'],size=x.get('size'),eligible=eligible,methods=methods,chosen=[a for a in 'ABC' if E[a][k]['choice']==p],lic=x.get('license'),star=G[p]['stars']))
  allc.append([k,p,m['version'],G[p]['repo'],r['category'],r['relevance'],*methods,*[int(E[a][k]['choice']==p) for a in 'ABC'],x.get('size'),x['eligible'],eligible,m.get('types') or m.get('typings'),x.get('type_path'),m['dist']['tarball']])
 data.append(dict(title=t['label'],cap=t['cap']//1024,types=t['types'],rows=c,removed=sorted(set(selected['B'])-set(selected['C'])),added=sorted(set(selected['C'])-set(selected['B']))))
for f,head,body in [('decisions','task,scope,limit_B,types_required,target,minimum_B,'+','.join(a+'_'+v for a in 'ABC' for v in ['pick','class','primary','categories']),decisions),('candidates','task,package,version,github,category,prior,A_lane,B_lane,C_lane,A_pick,B_pick,C_pick,bytes,eligible,check,registry_types,archive_types,url',allc)]:
 with (H/(f+'.csv')).open('w',encoding='utf-8-sig',newline='') as fp:
  w=csv.writer(fp);w.writerow(head.split(','));w.writerows(body)
z=(H/'page.tpl').read_text().replace('%%rows%%',''.join(rows)).replace('%%data%%',json.dumps(data,ensure_ascii=False).replace('<','\\u003c'))
(H/'SIEVE-ABC.html').write_text(z)
