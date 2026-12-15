const $ = s => document.querySelector(s)
const samples = JSON.parse($('#data').textContent)
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const tabs = ['仓库概览','文件分析','协作关系','实验对比']
let d = samples[0], tab = 0, sort = 'score', direction = -1, query = '', download
const short = p => p.startsWith(d.prefix+'/') ? p.slice(d.prefix.length+1) : p
const num = n => n.toLocaleString('zh-CN')
const sum = k => d.files.reduce((n,f)=>n+f[k],0)
const table = (head, rows) => `<div class="scroll"><table><thead><tr>${head.map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(v=>`<td>${v}</td>`).join('')}</tr>`).join('') || `<tr><td colspan="${head.length}">没有匹配记录</td></tr>`}</tbody></table></div>`
const panel = (name, hint, body) => `<section class="panel"><div class="bar"><h2>${name}</h2><small>${hint}</small></div>${body}</section>`
const fileButton = path => `<button class="plain mono" data-file="${d.files.findIndex(f=>f.path===path)}">${esc(short(path))}</button>`
const projects = [...new Set(samples.map(s=>s.project))]
$('#project').innerHTML = projects.map((p,i)=>`<option value="${i}">${esc(p)}</option>`).join('')
$('#project').onchange = e => {
  const list = samples.filter(s=>s.project===projects[e.target.value])
  d = list.find(s=>s.requested===d.requested) || list[0]
  query = ''
  render()
}
function show(title, body){
  $('#title').textContent = title
  $('#body').innerHTML = body
  $('dialog').showModal()
  $('dialog').scrollTop = 0
}
$('#close').onclick = ()=>$('dialog').close()
$('#guide').onclick = ()=>show('指标说明',`
<p>窗口按第一父提交回溯。合并提交与第一父版本比较，最早的快照仅作基线。图中按提交者日期统计，当月改动至少一个入选文件的提交各计一次。</p>
<p>仅统计终点版本中可解析的 Python 文件。文件改名后按新路径计数。代码行含空行和注释。</p>
<p>函数分支分数从 1 开始，遇到条件、循环、条件表达式、异常处理分支或布尔连接符加 1。嵌套函数单独计算。未计入模式匹配和推导式。</p>
<p>热点分 = 文件变更次数 × 文件内最高函数分支分数。分数用于安排审查顺序，不能预测缺陷。</p>
<p>Spearman ρ 衡量文件变更次数与最高分支分数的秩相关，并列取平均秩。常量序列显示为 —。协作页按作者署名聚合，可能包含机器人或同名者。</p>
<p>CSV 导出当前视图的文件、共同变更记录或实验结果。每次导出的内容以当前筛选条件为准。</p>`)
function details(f){
  const funcs = [...f.items].sort((a,b)=>b.complexity-a.complexity)
  const changes = d.active.filter(c=>c.paths.includes(f.path))
  show(f.path,`<div class="note">变更 ${f.edits} 次 × 最高分支分 ${f.peak} = 热点分 ${f.score}</div>
  <h2>函数与方法 · ${f.funcs}</h2>${table(['限定名','起始行','行数','分支分'],funcs.map(i=>[esc(i.qualified),i.line,i.lines,i.complexity]))}
  <h2>主线变更 · ${changes.length}</h2>${table(['提交','日期','作者'],changes.map(c=>[c.sha.slice(0,9),c.date,esc(c.author)]))}`)
}
function chart(){
  const box = $('#chart')
  if(!box) return
  const data = d.months
  if(!data.length){box.textContent='只有基线版本，暂无变更';return}
  const w = box.clientWidth, h = 184, gap = (w-44)/Math.max(1,data.length-1)
  const max = Math.max(4,Math.ceil(Math.max(...data.map(m=>m[1]))/4)*4)
  const x = i=>data.length===1?w/2:24+i*gap, y = v=>h-(h-10)*v/max
  const pts = data.map((m,i)=>[x(i),y(m[1])].join(',')).join(' ')
  const steps = Math.min(data.length-1, Math.floor(w/94))
  let svg = `<defs><linearGradient id="fade" x2="0" y2="1"><stop stop-color="#0da67a" stop-opacity=".26"/><stop offset="1" stop-color="#0da67a" stop-opacity=".02"/></linearGradient></defs>`
  for(let v=0;v<=max;v+=max/4)
    svg += `<path d="M24 ${y(v)} H${w-18}" stroke="#dbe6e4" stroke-dasharray="4 4"/><text x="0" y="${y(v)+4}">${v}</text>`
  for(let i=0;i<=steps;i++){
    const j = Math.round(i*(data.length-1)/(steps||1))
    svg += `<text x="${x(j)}" y="209" text-anchor="middle">${data[j][0]}</text>`
  }
  svg += `<polygon points="${x(0)},${h} ${pts} ${x(data.length-1)},${h}" fill="url(#fade)"/><polyline points="${pts}" stroke="#008462" stroke-width="2.5" stroke-linejoin="round" fill="none"/>`
  data.forEach(([month,v],i)=>svg+=`<circle cx="${x(i)}" cy="${y(v)}" r="${v===max||v===Math.max(...data.map(m=>m[1]))?4:2}" stroke="#008462" stroke-width="1.6" fill="white"/>`)
  box.innerHTML = `<svg role="img" aria-label="每月触及入选文件的提交次数">${svg}</svg><span id="tip" hidden></span>`
  box.onpointermove = e=>{
    const i = Math.max(0,Math.min(data.length-1,Math.round((e.clientX-box.getBoundingClientRect().left-24)/gap)))
    const tip = $('#tip')
    tip.textContent = data[i][0]+' · '+data[i][1]+' 次'
    tip.hidden = false
    tip.style.left = Math.max(0,Math.min(w-tip.offsetWidth,x(i)-55))+'px'
  }
  box.onpointerleave = ()=>$('#tip').hidden=true
}
window.addEventListener('resize',chart)
function overview(){
  const stats = [['有效提交',d.active.length,'共 '+d.transitions+' 次变更'],['Python 文件',d.files.length,num(sum('lines'))+' 行'],['函数与方法',sum('funcs'),'最高分支分 '+Math.max(...d.files.map(f=>f.peak))],['贡献者署名',d.authors.length,'按作者名去重']]
  const rank = d.files.slice(0,5).map((f,i)=>`<button class="rank plain" data-file="${i}"><span class="mono">${esc(short(f.path))}</span><span class="track"><i style="width:${100*f.score/(d.files[0].score||1)}%"></i></span><b>${f.score}</b></button>`).join('')
  return `<div class="stats">${stats.map(([key,n,label])=>`<div class="stat"><div>${key}</div><b>${num(n)}</b><small>${label}</small></div>`).join('')}</div>
  <div class="grid">${panel('月度变更趋势','触及源码的提交数','<div id="chart"></div>')}${panel('维护热点','前 5 名 · 热点分',rank)}</div>`
}
function files(){
  const columns = {path:'文件路径',edits:'变更次数',lines:'代码行',funcs:'函数数',peak:'最高分支分',score:'热点分'}
  const filtered = d.files.filter(f=>f.path.toLowerCase().includes(query.toLowerCase())).sort((a,b)=>direction*(sort==='path'?a.path.localeCompare(b.path):a[sort]-b[sort]))
  const head = Object.entries(columns).map(([k,v])=>`<button class="plain" data-sort="${k}">${v} ${sort===k?(direction===1?'↑':'↓'):''}</button>`)
  download = [Object.values(columns),...filtered.map(f=>Object.keys(columns).map(k=>f[k]))]
  $('#files').innerHTML = table(head,filtered.map(f=>[fileButton(f.path),f.edits,f.lines,f.funcs,f.peak,f.score]))
}
function collaboration(){
  const pairs = d.pairs.map(p=>[p.left,p.right,p.count,p.cosine])
  const head = ['文件 A','文件 B','共同提交','余弦相似度']
  download = [head,...pairs]
  return `<div class="note">同一提交同时改动的文件计为一对。相似度等于共同提交次数除以两个文件变更次数乘积的平方根。</div><div class="grid">${panel('共同变更','按次数取前 20 对',table(head,pairs.map(([a,b,n,s])=>[fileButton(a),fileButton(b),n,s])))}${panel('贡献者','按署名统计',table(['作者','有效提交'],d.authors.map(([a,n])=>[esc(a),n])))}</div>`
}
function compare(){
  const head = ['仓库','主线窗口','有效提交','Spearman ρ','热点首位','与最长窗口前五重合']
  const rows = samples.map(s=>{
    const base = samples.find(t=>t.project===s.project).files.slice(0,5)
    const overlap = s.files.slice(0,5).filter(f=>base.some(b=>b.path===f.path)).length
    return [s.project,s.transitions,s.active.length,s.rho??'—',s.files[0].path,overlap+' / '+base.length]
  })
  download = [head,...rows]
  return panel('跨窗口实验','全部仓库 · 各窗口终点固定',table(head,rows.map(r=>r.map(esc))))+
    `<div class="grid">${panel('当前窗口排名','热点分',table(['文件','得分'],d.files.slice(0,5).map(f=>[fileButton(f.path),f.score])))}${panel('相关性','变更次数与最高分支分',`<h2>ρ = ${d.rho??'—'}</h2><p>样本包含 ${d.files.length} 个文件。各窗口共享历史，不能视为独立样本。重合数只比较文件集合，忽略名次变化。</p>`)}</div>`
}
function render(){
  $('nav').innerHTML = tabs.map((label,i)=>`<button data-tab="${i}" class="${i===tab?'on':''}" aria-pressed="${i===tab}">${label}</button>`).join('')
  $('#version').textContent = '⑂  '+d.head.slice(0,8)
  $('#windows').innerHTML = samples.map((s,i)=>s.project===d.project?`<button class="${s===d?'on':''}" aria-pressed="${s===d}" data-window="${i}">${s.requested} 次</button>`:'').join('')
  $('#notice').textContent = [d.errors.length?'跳过 '+d.errors.length+' 个解析失败文件，详见 errors.csv':'', d.transitions<d.requested?'历史不足，实际比较 '+d.transitions+' 次':''].filter(Boolean).join(' · ')
  $('#content').innerHTML = tab<2?(tab===0?overview():'')+`<section class="panel"><div class="bar"><h2>文件明细</h2><input type="search" aria-label="筛选文件路径" placeholder="筛选文件路径" value="${esc(query)}"></div><div id="files"></div></section>`:tab===2?collaboration():compare()
  if(tab<2){
    files()
    $('input').oninput = e=>{query=e.target.value;files()}
    chart()
  }
  $('footer').textContent = d.prefix+'  ·  '+d.base.slice(0,9)+' → '+d.head.slice(0,9)+'  ·  第一父提交历史'
}
document.addEventListener('click',e=>{
  const b = e.target.closest('button')
  if(!b)return
  const a = b.dataset
  if('file' in a) details(d.files[a.file])
  if('tab' in a){tab=Number(a.tab);query='';render()}
  if('window' in a){d=samples[a.window];render()}
  if('sort' in a){direction=sort===a.sort?-direction:-1;sort=a.sort;files()}
})
$('#export').onclick = ()=>{
  const cell = v=>'"'+(/^\s*[=+@-]/.test(v)&&typeof v==='string'?"'":'')+String(v).replaceAll('"','""')+'"'
  const text = download.map(row=>row.map(cell).join(',')).join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob(['\ufeff',text],{type:'text/csv'}))
  a.download = d.project+'-'+d.requested+'-'+tabs[tab]+'.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
render()
