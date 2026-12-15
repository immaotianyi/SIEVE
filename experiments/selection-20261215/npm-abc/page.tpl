<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'"><title>SIEVE · 同预算选型实验</title>
<style>
:root{--ink:#162d36;--sub:#52676b;--pos:#006955;--neg:#af3927;--mid:#8c5400;--line:#d6dfdb;--bg:#f5f6f2;--accent:#e0eee8}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 system-ui,-apple-system,"PingFang SC",sans-serif}main{max-width:1160px;margin:auto;padding:26px 34px 60px}header,.flex{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}header{border-bottom:1px solid var(--ink);padding-bottom:15px;font:600 13px ui-monospace,monospace;letter-spacing:1px}header b{font-size:20px}h1{font-size:clamp(28px,4vw,46px);line-height:1.32;letter-spacing:-1.3px;margin:25px 0 12px}h2{font-size:24px;line-height:1.4;margin:32px 0 12px}h3{margin:0 0 8px;font-size:18px}p{margin:8px 0 14px}a{color:var(--pos);text-underline-offset:3px}small,.note{color:var(--sub);font-size:14px}.hero{font-size:18px;max-width:900px}.eyebrow{font:600 13px ui-monospace,monospace;color:var(--pos);margin:30px 0 6px}.summary{display:grid;grid-template-columns:repeat(3,1fr);border:1px solid var(--line);background:white;margin:22px 0 12px;border-radius:10px;overflow:hidden}.box{padding:20px 23px}.box+.box{border-left:1px solid var(--line)}.box strong{font-size:40px;line-height:1.3;letter-spacing:-1px;font-weight:650}.box span{font-size:19px;color:var(--sub)}.bar{height:9px;background:linear-gradient(90deg,var(--pos) 0 var(--a),#d68f70 var(--a) 91.666%,#d9dfdd 91.666%);margin:11px 0 12px;border-radius:2px}.scroll{overflow:auto;border:1px solid var(--line);background:#fff;border-radius:8px}table{border-collapse:collapse;width:100%;text-align:left;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:10px 14px}th{font-size:13px;color:#46605d;background:#e9efeb}td{border-top:1px solid #e4e9e5}td small{display:block;font-size:12px}td b{font-weight:530}button{font:inherit;color:inherit;cursor:pointer;background:none;border:none;padding:0;text-align:left}button:focus-visible{outline:2px solid var(--pos)}tr[data-id]{cursor:pointer}tr[data-id]:hover,tr.active{background:var(--accent)}tr.active td:first-child{box-shadow:inset 3px 0 var(--pos)}.filters{display:flex;gap:6px;flex-wrap:wrap;margin:4px 0 12px}.filters button{padding:5px 12px;border:1px solid #bbcac4;border-radius:6px;font-size:13px}.filters .on{color:white;background:var(--ink);border-color:var(--ink)}.optimal,.correct_empty,.good{color:var(--pos)}.false_positive,.miss,.bad{color:var(--neg)}.larger{color:var(--mid)}.detail{margin:14px 0 24px;background:#e6eee9;border-radius:8px;padding:19px}.detail table{font-size:13px}.detail td,.detail th{padding:8px 10px}.hint{display:inline-block;font-size:12px;background:#edf4ec;color:var(--pos);padding:1px 4px;margin-left:5px}.two{display:grid;grid-template-columns:1fr 1fr;gap:22px}.two article{border-top:2px solid var(--ink);padding-top:16px}article p{font-size:15px}.foot{padding-top:16px;border-top:1px solid var(--line);margin-top:28px;font-size:13px;color:var(--sub);overflow-wrap:anywhere}summary{cursor:pointer;font-weight:600}details{padding:12px 0;border-top:1px solid var(--line)}details p{font-size:15px}code{font-size:90%;overflow-wrap:anywhere}#jump{color:var(--pos);text-decoration:underline;font-size:13px}.never{display:none}@media(max-width:760px){main{padding:18px 15px 35px}body{font-size:15px}.hero{font-size:16px}.two,.summary{grid-template-columns:1fr}.box{padding:13px 16px}.box+.box{border-left:none;border-top:1px solid var(--line)}.box h3{display:inline-block;margin:0;font-size:16px}.box .number{float:right}.box strong{font-size:23px}.box span{font-size:14px}.box .bar{height:6px}.box p{margin:0}th,td{padding:8px}.detail{padding:12px}.detail h3{font-size:16px}header{font-size:11px}.box small{font-size:13px}h2{font-size:21px}.scroll table{font-size:13px}}@media print{body{background:white;font-size:12px}main{padding:0}.filters,#jump{display:none}.scroll{overflow:visible}.scroll table{font-size:10px;white-space:normal}.scroll td,.scroll th{padding:5px}h2{break-after:avoid}tr,.summary,article{break-inside:avoid}}
</style><main>
<header><b>SIEVE / ABC 01</b><span>技术选型实验　·　2026-12-15</span></header>
<div class="eyebrow">12 个场景　/　120 个 npm 包　/　每组 72 次清单读取</div>
<h1>覆盖了更多类别，选型结果没有变好</h1>
<p class="hero">按“选到最小合格包，或正确判断无合格包”计分，手写清单比现有 SIEVE 多答对两题。只看能否送出合格候选，SIEVE 多对一题。本轮 Inflection 没有提高主结果，还在模板题漏掉了合格选项。</p>
<div class="summary">
<div class="box"><h3>A　Agent 清单</h3><div class="number"><strong>8</strong><span> / 12</span></div><div class="bar" style="--a:66.6667%"></div><small>选中最小 5　正确留空 3　失败 3</small></div>
<div class="box"><h3>B　现有 SIEVE</h3><div class="number"><strong>6</strong><span> / 12</span></div><div class="bar" style="--a:50%"></div><small>选中最小 3　正确留空 3　失败 5</small></div>
<div class="box"><h3>C　SIEVE + Inflection</h3><div class="number"><strong>6</strong><span> / 12</span></div><div class="bar" style="--a:50%"></div><small>选中最小 3　正确留空 3　失败 5</small></div>
</div><p class="note">绿为通过，橙为失败，灰为未知。每组都有 1 题未知。真实发布包用于静态分发验收，场景由本轮拟定，未验证候选的实际业务功能。</p>
<h2>把找到好候选和选到最优分开看</h2>
<div class="scroll"><table><thead><tr><th>验收口径</th><th>A</th><th>B</th><th>C</th><th>怎么看</th></tr></thead>
<tbody><tr><td>正确送验或正确留空</td><td>8 / 12</td><td><b>9 / 12</b></td><td>8 / 12</td><td>合格但偏大的也算正确</td></tr>
<tr><td>有解时送出合格包</td><td>5 / 8</td><td>6 / 8</td><td>5 / 8</td><td>都低于预设的 80% 底线</td></tr>
<tr><td>误送不合格包</td><td>3</td><td>2</td><td>2</td><td>B、C 避开 CSV 的误送</td></tr>
<tr><td>有解却留空</td><td>0</td><td>0</td><td>1</td><td>C 漏选模板包</td></tr>
<tr><td>合格包进入前六</td><td>20 / 23</td><td>14 / 23</td><td>14 / 23</td><td>只含可判定的 11 题</td></tr>
<tr><td>各题入围类别数之和</td><td>36 / 53</td><td>50 / 53</td><td>52 / 53</td><td>按题求和，不计作正确率</td></tr></tbody></table></div>
<h2>逐题查看证据</h2><div class="flex"><div class="filters"><button class="on" data-filter="all">全部 12 题</button><button data-filter="diff">三组答案有差异</button><button data-filter="list">C 改变了名单</button></div><button id="jump">查看当前题的 10 个包 ↓</button></div>
<div class="scroll"><table id="matrix"><thead><tr><th>任务 · 点选展开</th><th>A 清单</th><th>B 现有</th><th>C 改动</th><th>全池验收</th></tr></thead><tbody>%%rows%%</tbody></table></div>
<section class="detail" id="detail"><h3 id="title"></h3><p class="note" id="sub"></p><div class="scroll"><table><thead><tr><th>包名 / 版本</th><th>技术类别</th><th>A</th><th>B</th><th>C</th><th>实包字节</th><th>归档核验</th></tr></thead><tbody id="items"></tbody></table></div><p class="note">按初始先验顺序排列。★ 为该组最后送验，— 表示未入围。包名链接到项目仓库。技术类别仅用于题内排序。</p></section>
<div class="two">
<article><h3>为什么 B 少误送一题</h3><p>CSV 题中，A 看到了 <code>csv-parser</code>，因清单显示它体积更小而送验。实包顶层声明字段未通过本轮严格检查。B 没抽到它，选了合格的 <code>csv-string</code>，但比全池最小的 <code>csv-reader</code> 多 5,379 字节。B 没有识别出 A 的错误，这次得益于名单不同。</p></article>
<article><h3>为什么 C 漏掉模板包</h3><p>探索位已有 Handlebars。C 把这个位置也算进类别名额，移出了同类的 Mustache，换进超过 128 KiB 的 EJS。另一个入围的 <code>string-template</code> 实包合格，清单却缺少解包大小。C 因此留空。A 直接命中 73,848 字节的 <code>dot</code>。</p></article>
<article><h3>真正的共同失误在证据核对</h3><p>三组都在颜色和 JSON 差异两题误送。<code>ansis</code>、<code>microdiff</code> 的注册表清单显示了类型路径，包内顶层 <code>types</code> 或 <code>typings</code> 却没有对应值。两题的最小合格包其实都已在三组名单中。排位无法修正这种误判。</p><p>这项严格规则适合只读顶层字段的内部工具。<a href="https://www.typescriptlang.org/docs/handbook/modules/reference.html#packagejson-exports">TypeScript 的模块解析</a>还支持条件导出等机制，不能用这里的误送来判断软件缺少类型或不可用。三组在这两题都选了同一包，改变共同判断也不会让 C 在这两题超过 B。</p></article>
<article><h3>换一个探索位，结论还在吗</h3><p>每题让每个项目各占一次探索位，保持其余逻辑一致。120 对复算中，C 改了 55 次名单、23 次增加类别、3 次改变最终选择。主结果 110 平、10 未知。按能否送出合格包或正确留空计算，C 比 B 多赢一次，也多输一次。</p><p>这些是同一批题的重复测量。默认种子下，C 只改动了 CSV、YAML、Markdown、模板四份名单，只有模板改变最终答案。新增的两类分别来自 YAML 和 Markdown。</p></article>
</div>
<h2>结论与研发建议</h2>
<p><b>保留现有版本，不合入 C。</b> 保留 SIEVE 记录行动、反证和未知项的能力。在下一批独立任务中，优先检验把六次读取改成“四份清单加两次实包复核”，看能否减少误送，同时控制漏选。复核会消耗更多字节，需另外限制总数据量。这个建议尚未试验。</p>
<details open><summary>判定门槛与不确定性</summary>
<p>主结果 B 对 A 为 0 胜、2 负、9 平、1 未知，差异来自路径匹配和模板。两侧精确符号检验 p = 0.50。C 对 B 为 0 胜、0 负、11 平、1 未知，没有可供检验的胜负样本。把合格偏大也算正确时，B 对 A 为 1 胜 0 负，C 对 B 为 0 胜 1 负，两次均 p = 1。任务由同一人设计且共用一套部署门槛，这些数值只描述样本的稀疏程度，不能证明等效。</p>
<p>预设实用门槛包括主结果净增至少两题、零新增误送、有合格包时覆盖至少 80%。正式换版还需至少 9/12 严格获胜。A 封卷后原生预检给出最多 4 胜，B 封卷后最多 6 胜。预检均阻止换版，只按预先约定跑完一次诊断。M1–M4 仍为 PARTIAL，M5 未获授权。</p></details>
<details><summary>怎么保证同样的预算</summary>
<p>同一执行者在读取结果前手工划分任务和技术类别，按用途与轻量化先验给每个池排序。A 看前六个，B 运行 DESF 的类别内优先级、四个社区位、一个相关性位与一个探索位。C 只改社区位计数，让它把此前预留的两个位置一并算入。B、C 使用与 A 相同的先验次序来设置相关性。未观察的维护度和采用度保留未知。星标、分叉和订阅只影响检索。</p>
<p>三组各做 12 × 6 次清单读取，用同一个脚本执行相同的检查并选最小值。一次 Codex 手排加三条固定流程，没有启用三个独立模型会话。B、C 真实调用了 DESF 和本地 Agent Exchange，共 24 个会话、576 项主张，全部完成诊断。通用 npm 获取、判据和最终选择由外部实验程序负责。SIEVE 自报证据未获得独立授权，安全与集成保持未知。未运行第三方包。</p>
<div class="scroll"><table><thead><tr><th>本轮实际计量</th><th>A</th><th>B</th><th>C</th></tr></thead><tbody>
<tr><td>所选清单原始字节之和</td><td>235,407</td><td>386,454</td><td>386,304</td></tr>
<tr><td>裁剪后脚本读取字节</td><td>57,170</td><td>200,197</td><td>200,411</td></tr>
<tr><td>本地计时，含各自记录开销</td><td>0.003 秒</td><td>3.765 秒</td><td>3.960 秒</td></tr>
</tbody></table></div>
<p>统一抓取了 120 份 npm 清单和 6 批 GitHub 元数据，验收侧另发 121 次制品请求，含一次诊断重取。采集只做一次。字节按名单归因，共享下载不重复计成独立网络开销。本地计时不含先验设计、网络、全池验收或模型生成。B、C 计时含逐题启动 Node、私有会话和检查。未测 token、货币和人工分钟，不能外推端到端效率。</p></details>
<details><summary>包级标准、验收独立性与例外</summary>
<p>候选来自同一生态的 12 类工程需求，功能归类是先验提名。按任务规定检查体积和声明路径，还要满足许可标识白名单、无运行依赖项、无可选和同伴依赖、无安装钩子、Node 24 根导入路径存在。实包按常规文件字节总和计，非压缩体积或打包器 tree shaking 后体积。许可标识匹配只是内部筛选规则。没有验证真实 API、引擎兼容性、等价功能或安全性。</p>
<p>验收程序与选择程序分开。同一作者按冻结规则编写二者，没有外部盲评。核对 npm 发布包完整性，读取包内清单和文件列表，用只含空白文件和精简清单的目录执行 <a href="https://nodejs.org/api/esm.html#importmetaresolvespecifier">Node 入口解析</a>，再检查目标文件是否存在。119 份形成完整判断。<code>loglevelnext</code> 在去掉首段目录后的路径检查有冲突，重取字节相同，原始路径没有重复。日志题按未知保留，三组都选了 <code>loglevel</code>，不以另外一份候选的异常推断项目有缺陷。</p>
<p>预试的一个合成负例遗漏了 Node 的 <code>index.js</code> 回退机制。只修正该样例，保存首次失败。正式运行前 31 项断言通过。项目历史验收与 28 项单测通过。<a href="https://docs.npmjs.com/cli/v11/configuring-npm/package-json/">npm 字段说明</a>和<a href="https://github.com/immaotianyi/SIEVE">项目仓库</a>可供交叉核对。锁定提交和完整记录见同目录复核包。</p></details>
<div class="foot">SIEVE　·　DESF 0.3.1-preprod　·　本地提交 d61af96cf6b64fa03fc82552c5b940b1e0e2ec70<br>仅限离线选型实验　/　未修改默认策略　/　未安装上游包　/　未部署或推送</div></main>
<script>
const data=%%data%%;
const el=s=>document.querySelector(s),tr=[...document.querySelectorAll('tr[data-id]')],filters=[...document.querySelectorAll('[data-filter]')];
const txt=(s)=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const lane={community:'社区',prior:'清单',relevance:'相关',explore:'探索','':'—'};
function show(i,scroll){
 const v=data[i];tr.forEach((x,j)=>x.classList.toggle('active',i===j));
 el('#title').textContent=v.title;
 el('#sub').textContent='解包上限 '+v.cap+' KiB　·　'+(v.types?'要求顶层声明路径':'声明文件可选')+'　·　'+(v.removed.length?'C 移出 '+v.removed.join('、')+'，换入 '+v.added.join('、'):'B、C 入围成员相同');
 el('#items').innerHTML=v.rows.map(r=>'<tr><td><a rel="noopener" target="_blank" href="https://github.com/'+txt(r.repo)+'">'+txt(r.name)+'</a><small>'+txt(r.version)+'</small></td><td>'+txt(r.category)+'</td>'+r.methods.map((x,j)=>'<td>'+lane[x]+(r.chosen.includes('ABC'[j])?' ★':'')+'</td>').join('')+'<td>'+(r.size==null?'—':r.size.toLocaleString('en-US'))+'</td><td class="'+(r.eligible==='合格'?'good':r.eligible==='未知'?'':'bad')+'">'+txt(r.eligible)+'</td></tr>').join('');
 if(scroll)el('#detail').scrollIntoView({block:'nearest'});
}
tr.forEach((x,i)=>x.onclick=()=>show(i,true));
filters.forEach(b=>b.onclick=()=>{filters.forEach(t=>t.classList.toggle('on',t===b));tr.forEach(x=>x.hidden=b.dataset.filter!=='all'&&x.dataset[b.dataset.filter]!=='1');show(tr.findIndex(x=>!x.hidden),false)});
el('#jump').onclick=()=>el('#detail').scrollIntoView({block:'start'});show(9,false);
</script></html>
