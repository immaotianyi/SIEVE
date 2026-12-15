from verify import *
from html import escape as e
import csv
S=audit()
labels={'CSV':'导入候选表格','JSON':'无损转发证据记录','URL':'解析网页相对链接','HTML':'提取不完整网页里的链接文本','VERSION':'按 SemVer 排列版本','GLOB':'匹配仓库文件','TIME':'时间戳转微秒','TEXT':'按可见字符截断标签'}
briefs=['保留前导零、空字段、引号内换行及中英文内容。','保留 64 位整数和布尔值，拒绝非有限数、尾逗号和注释。','按浏览器规则处理国际化域名、空格、端口及编码后的路径。','保留子节点文本、空格和实体，处理嵌套或未闭合的链接。','正确比较预发布版本、大小写及多位数字。构建元数据相同优先级时保持原顺序。','根目录锚定、区分大小写，支持隐藏文件、字符范围和跨层通配。','拒绝非法日期和缺失时区，正确转换非整点偏移与纪元前时间。','保留肤色、旗帜、家庭组合、按键、组合重音与回车换行。']
sel={a:read(f'run/{a}/queue.json')['selected'] for a in 'ABC'}
results={a:read(f'run/{a}/scores.json') for a in 'ABC'}
notes={a:read(f'run/{a}/decision.json') for a in 'ABC'}
pub={a:[read(f'run/{a}/probe{n}.json') for n in (1,2)] for a in 'ABC'}
ref=read('run/reference.json')
h=read('hidden.json')
menus=read('brief.json')
p=read('public.json')
def table(names,items):
 return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+x+'</th>' for x in names)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(x)+'</td>' for x in r)+'</tr>' for r in items)+'</tbody></table></div>'
def tok(n):return format(n,',')
def j(x):return '<code>'+e(dump(x))+'</code>'
def status(a,k,i):
 return '<b>★ 选用</b>' if notes[a][k]['choice']==i else '入围' if i in sel[a][k] else '—'
def fixtures(k):
 v=[]
 for n,(case,out) in enumerate(h[k]):
  bad=[i.upper() for i,z in ref[k].items() if not z[n]['ok']]
  v.append([n+1,j(case),j(out),', '.join(bad) or '均通过'])
 return table(['编号','实际输入','预期输出','失败路线'],v)
parts=[];matrix=[];cc=[]
for ix,(k,t) in enumerate(T.items()):
 tr=[];picks=[];votes=[];ok=results['A'][k]['eligible']
 for a in 'ABC':
  i=notes[a][k]['choice'];subset=sel[a][k];tests=[int(r[k]['test'])-1 for r in pub[a]]
  picks.append(i)
  votes.append([f'<b>{a}</b>',e(t[i]['method']),e(' → '.join(menus[k][1][v] for v in tests)),e(notes[a][k]['note'])])
  cc.append([a,k,subset,i,t[i]['method'],results[a][k]['passed'],','.join(ok),tests[0]+1,tests[1]+1,notes[a][k]['note']])
 for i,r in t.items():
  count=sum(z['ok'] for z in ref[k][i])
  tr.append([i.upper(),e(r['method']),*[status(a,k,i) for a in 'ABC'],f'<span class="{"good" if count==5 else "muted"}">{count} / 5</span>'])
 removed=set(sel['B'][k])-set(sel['C'][k]);added=set(sel['C'][k])-set(sel['B'][k])
 diff='名单成员相同' if not removed else '移出 '+'、'.join(i.upper() for i in sorted(removed))+'，换入 '+'、'.join(i.upper() for i in sorted(added))
 matrix.append([f'<a href="#{k}">{labels[k]}</a>',len(ok),*[e(t[i]['method']) for i in picks],'<b>5 / 5</b>'])
 parts.append(f'<details id="{k}"><summary>{ix+1:02}　{labels[k]} <small>　{len(ok)} / 8 条路线合格</small></summary><p>{briefs[ix]}</p>'+table(['组','最终技术选择','两次试跑主题','Agent 提交的依据与局限'],votes)+f'<p><b>C 对 B</b>　{diff}。字母只在本题内部使用。</p>'+table(['路线','技术方案','A','B','C','隐藏通过'],tr)+'<details><summary>查看 5 个隐藏输入、预期值和失败路线</summary>'+fixtures(k)+'</details><p><a href="#summary">回到逐题总表 ↑</a></p></details>')
met=[]
for a in 'ABC':
 z=S[a]['tokens'];ident=read(f'run/{a}/identity.json')
 met.append([a,'<code>'+ident['id_sha256'][:12]+'</code>',tok(z['inputTokens']),tok(z['cachedInputTokens']),tok(z['outputTokens']),tok(z['reasoningOutputTokens']),'<b>'+tok(z['totalTokens'])+'</b>'])
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline'"><title>SIEVE F02 · 独立 Agent 功能选型对照</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f6f7f4;color:#182f38;font:16px/1.7 system-ui,-apple-system,"PingFang SC",sans-serif}main{max-width:1200px;margin:auto;padding:25px 35px 60px}header{display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;border-bottom:1px solid #133339;padding-bottom:12px;font:600 14px ui-monospace,monospace;letter-spacing:1px}h1{font-size:clamp(29px,4vw,44px);letter-spacing:-1px;line-height:1.28;margin:26px 0 12px}h2{font-size:23px;margin:28px 0 12px}p{margin:10px 0 15px}.lead{font-size:18px;max-width:940px}.muted,small,footer{color:#54686c;font-size:14px}a,b,.good{color:#006952;font-weight:620;text-underline-offset:3px}.panel{display:grid;grid-template-columns:repeat(3,1fr);background:#fff;border:1px solid #c9d9d3;overflow:hidden;border-radius:10px;margin:22px 0 13px}.cell{padding:18px 22px}.cell+.cell{border-left:1px solid #d4ddda}.big{font-size:35px;font-weight:650;margin:5px 0 8px;line-height:1.35}.track{height:7px;background:#e4eae5;margin:8px 0 6px;border-radius:2px;overflow:hidden}.track div{background:#1e7e6c;height:100%}.scroll{overflow:auto;border:1px solid #d6dfda;border-radius:8px;background:white}table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.55;text-align:left;font-variant-numeric:tabular-nums}th,td{padding:10px 12px;min-width:54px}th{background:#e2eee7;font-size:13px;white-space:nowrap}td{border-top:1px solid #e0e6e0;max-width:340px}td:last-child{min-width:78px}tr:hover{background:#f5faf6}summary{cursor:pointer;font-size:17px;font-weight:610;padding:14px 2px}details{border-top:1px solid #c8d6d0;scroll-margin:15px}details details{margin-top:10px;border:0}details details summary{font-size:14px;color:#176850}code{font-size:13px;white-space:pre-wrap;overflow-wrap:anywhere}footer{padding:17px 0;margin-top:30px;border-top:1px solid #91a7a1;overflow-wrap:anywhere}.why{border-left:3px solid #127460;padding:12px 17px;background:#e8efea;margin:18px 0}#summary+div table{min-width:880px}#summary+div td:first-child{min-width:160px}details table{min-width:850px}.short{color:#5c6e72;font-size:14px;margin:5px 0 15px}@media(max-width:700px){main{padding:18px 15px 38px}.panel{grid-template-columns:1fr}.cell{padding:10px 14px}.cell+.cell{border:0;border-top:1px solid #c8d6d0}.big{float:right;font-size:21px;margin:0}.lead{font-size:16px}.track{height:5px}header{font-size:12px}small{font-size:13px}th,td{padding:7px}h2{font-size:21px}}@media print{main{padding:0}body{background:#fff}table,details table,#summary+div table{min-width:0;font-size:10px}td,th{padding:5px}tr{break-inside:avoid}.scroll{overflow:visible}}
</style><main><header><span>SIEVE　/　F02</span><span>独立 Agent 功能选型实验　·　2026-12-15</span></header>
<h1>三组全部通过，未观察到额外收益</h1>
<p class="lead">三个独立的 GPT-6.3 Astra 会话在相同的总 token 上限内各自试跑、选型。每组都选对 8 道题，通过 40 个隐藏用例。C 修改了四份名单，只有时间解析题改变了最终选择，两种实现都通过了验收。</p><div class="panel">"""
for a,name in zip('ABC',['普通 Agent + 清单','现有 SIEVE','SIEVE + Inflection']):
 z=S[a]['tokens']['totalTokens'];html+=f'<div class="cell"><b>{a}　{name}</b><div class="big">8 / 8 <small>题</small></div><div class="track"><div style="width:{z/750:.2f}%"></div></div><small>使用 {z:,} / 75,000 token</small></div>'
html+='''</div><p class="short">条形显示可用 token 的消耗比例。每题 8 个适配器，6 个入围名额，2 轮自选公开测试，5 个隐藏验收用例。只要有一个隐藏用例不通过，整题失败。</p>
<div class="why"><b>这轮最重要的限制</b>　所有题目中，人工预设相关性最高的一档都包含合格路线。普通 Agent 已达到满分，SIEVE 无法在正确率上继续得分。八题全有解，也没有检验无解时能否正确拒绝。结果不能证明三种方法等效。</div>
<h2 id="summary">逐题选择与验收</h2>'''
html+=table(['任务 · 点开看证据','合格数','A','B','C','三组各自'],matrix)
html+='''<p>链接解析只有 Node 的 WHATWG URL 路线通过全部输入。版本排序只有 npm semver 比较器通过。三组在这两道题都保留并选中了唯一合格路线。其余六题各有 3 至 6 条合格路线。</p><h2>筛选改变了什么</h2>'''
html+=table(['观察项','A','B','C'],[['有合格路线可选的题目','8 / 8','8 / 8','8 / 8'],['入围的合格路线数','30 / 30','24 / 30','24 / 30'],['入围技术类别数，按题累加','31 / 37','36 / 37','37 / 37'],['误选　/　有解却拒绝','0 / 0','0 / 0','0 / 0']])
html+='''<p>30 条合格路线来自全池 64 条路线的实际运行。类别与合格路线覆盖均为事后诊断，不改变主评分。B 对 A、C 对 B 均为 0 胜、0 负、8 平。没有非平局可做符号检验。A 与 B 封卷后各自运行原生预检，后继组最多严格赢 0 题，换版至少需赢 6 题。保留现行版本。</p><h2>三份独立会话与计量</h2>'''
html+=table(['组','线程指纹前缀','输入','其中缓存','输出','其中推理','合计'],met)
html+='''<p>同一登录服务、独立临时线程和进程，GPT-6.3 Astra，medium。只传递任务、自己选定的测试结果和下一阶段的请求。各自的第一、第二、第三轮累计限额为 21,000、46,000 和 75,000。总计为输入加输出，缓存与推理已经包含，不重复加。每轮服务端回执到达后才接纳结果，无法在单次生成内部逐 token 截断。三组合计 111,393，最多与最少相差 431，约 1.17%。没有额外使用其他模型替任何一组判断。</p>
<p class="short">独立校准使用 18,116 token。首次启动在第一轮名单出现空格时中止，另耗 11,591 token，未运行选型用例。修复格式处理后，正式三组全部使用全新会话。上述两项不计入表内，总计量含校准和中止为 141,100，不含主控对话。会话指纹、逐轮计量与选择均可在复核包中查看。</p>
<h2>每题的原始选择与隐藏样例</h2><p class="short">点击任务展开。字母为题内路线编号。★ 标出各组最终选择。技术名称对应本次固定调用方式，其他配置可能得到不同结果。</p>'''
html+=''.join(parts)
html+='''<h2>实验边界</h2>
<p>场景取自 SIEVE 资料接入、文件发现和证据处理的研发需要，由实验方编写适配器和验收用例。Agent 各自决定公开测试和最终选择，编排器实际执行本机已有工具。A 自选 6 条路线。B 使用 DESF 的 4 个社区名额、1 个相关名额和 1 个探索名额。C 让社区排序也计入先前预留的两个名额。B、C 均真实调用了独立的 Agent Exchange 会话。技术候选按 API 区分，同一项目可以有多个适配器。缺少 Beautiful Soup 社区指标的条目保留未知。</p>
<p>每组只运行了一个 Agent，每题的适配器共用部分上游项目。统计单位是 8 个技术决策。试验只覆盖固定输入下的输出正确性，覆盖不了长时间运行、并发、上线风险、开销和维护成本。独立服务端回执仅做本地留档，无外部签名。验收隐藏于三组决策过程，未采用第三方外部盲评。</p>
<p>全部复跑了 288 次公开测试、320 次全池隐藏测试、120 次选中方案验收。复跑程序起初按键顺序比较 JSON，一项 Perl 对象键顺序不同。修正复跑比较器以遵守原有无序规则后，728 次均一致，正式评分未变。16 份 SIEVE 会话诊断、9 份阶段请求和 2 次可达性预检也已复核。</p>
<footer>本地版本 d61af96cf6b64fa03fc82552c5b940b1e0e2ec70　·　DESF 0.3.1-preprod　·　未晋升、未部署<br>实验代码与实测数据单独存放，未改写 SIEVE 的正式仓库或历史实验。</footer>
<script>function openTask(){let node=document.getElementById(location.hash.slice(1));if(node&&node.tagName==='DETAILS'){node.open=true;node.scrollIntoView()}}addEventListener('hashchange',openTask);document.querySelectorAll('a[href^="#"]').forEach(a=>a.onclick=()=>{let v=document.getElementById(a.hash.slice(1));if(v.tagName==='DETAILS')v.open=true});openTask()</script></main></html>'''
(H/'SIEVE-F02.html').write_text(html)
with (H/'decisions.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('组 任务 名单 选择 路线 通过数 合格路线 首轮试跑 次轮试跑 选择依据'.split());w.writerows(cc)
(H/'summary.json').write_text(json.dumps(S,ensure_ascii=False,indent=1))
