'use strict'
const $ = id => document.getElementById(id)
const video = $('video')
const colors = ['#6256ce','#168779','#bc7521','#3979bc','#b94c79','#3486a6','#7b8342','#854fb0']
const color = label => label==='Idle'?'#788190':colors[steps.findIndex(s=>s.name===label)%colors.length]
const time = ms => String(Math.floor(ms/60000)).padStart(2,'0')+':'+(ms%60000/1000).toFixed(3).padStart(6,'0')
let saved=[], steps=[], cuts=[], historyStack=[], filename='', duration=0, url, presets
function message(text=''){
  $('error').hidden=!text
  $('error').textContent=text
}
function button(text,fn,cls='outline'){
  const b=document.createElement('button')
  b.className=cls;b.textContent=text;b.onclick=fn
  return b
}
function jump(ms){
  if(!duration)return
  video.pause()
  video.currentTime=Math.max(0,Math.min(ms,duration-1))/1000
}
const now=()=>Math.max(0,Math.min(duration-1,Math.round(video.currentTime*1000)))
function sync(){
  const t=now(), i=cuts.findLastIndex(r=>r.start_ms<=t)
  $('clock').textContent=time(t)
  $('current').textContent=cuts[i]?.label || 'Unlabeled'
  Array.from($('list').children).forEach((row,j)=>row.classList.toggle('active',j===i))
  if($('playhead'))$('playhead').style.left=100*t/duration+'%'
}
function edit(next){
  historyStack.push(cuts)
  cuts=next
  render()
}
function mark(label){
  video.pause()
  const start_ms=now()
  if(!cuts.length && start_ms!==0){
    jump(0)
    return message('Start at 00:00. Choose the first category or Idle.')
  }
  edit([...cuts.filter(c=>c.start_ms!==start_ms),{start_ms,label}].sort((a,b)=>a.start_ms-b.start_ms))
}
function render(){
  message()
  $('undo').disabled=!historyStack.length
  $('run').disabled=!cuts.length
  $('names').disabled=$('preset').disabled=$('apply').disabled=!!cuts.length
  $('count').textContent=cuts.length+' segments'
  $('actions').replaceChildren()
  for(const label of [...steps.map(s=>s.name),'Idle']){
    const b=button(label,()=>mark(label),'tag')
    b.style.background=color(label);b.disabled=!duration||!steps.length
    $('actions').append(b)
  }
  $('timeline').replaceChildren()
  $('list').replaceChildren()
  for(const [i,c] of cuts.entries()){
    const bar=button('',()=>jump(c.start_ms),'')
    bar.title=c.label+' · '+time(c.start_ms)
    bar.setAttribute('aria-label',bar.title)
    bar.style.background=color(c.label)
    bar.style.width=100*((cuts[i+1]?.start_ms??duration)-c.start_ms)/duration+'%'
    $('timeline').append(bar)
    const row=document.createElement('div')
    row.className='row segment'
    const link=button(time(c.start_ms)+'  '+c.label,()=>jump(c.start_ms),'grow')
    row.append(link)
    if(i>0){
      row.append(button('Set here',()=>{
        const t=now()
        if(t<=cuts[i-1].start_ms || t>=(cuts[i+1]?.start_ms??duration))return message('Choose a point between neighboring cuts.')
        edit(cuts.map((item,j)=>i===j?{...item,start_ms:t}:item))
      },'link'))
    }
    if(i>0 || cuts.length===1)row.append(button('Remove',()=>edit(cuts.filter((_,j)=>i!==j)),'link'))
    $('list').append(row)
  }
  if(cuts.length){
    const head=document.createElement('div')
    head.id='playhead'
    $('timeline').append(head)
  }
  sync()
}
function setSteps(items){
  historyStack=[]
  steps=items
  $('names').value=items.map(x=>x.name).join('\n')
  render()
}
function preset(){
  const value=$('preset').value
  setSteps(value==='custom'?[]:presets.steps.get(value))
  if(value==='custom')$('names').focus()
}
$('preset').onchange=preset
$('names').oninput=()=>{steps=[];historyStack=[];$('undo').disabled=true;$('preset').value='custom';$('actions').replaceChildren()}
$('apply').onclick=()=>{
  const names=$('names').value.split('\n').map(x=>x.trim()).filter(Boolean)
  const seen=new Set(names.map(n=>n.toLowerCase()))
  if(!names.length||names.length>253||names.some(n=>n.length>128)||seen.size!==names.length||seen.has('idle'))
    return message('Choose distinct names of up to 128 characters. Idle is included automatically.')
  setSteps(names.map(name=>({name,description:''})))
}
function loadVideo(file){
  if(!file || (cuts.length && !confirm('Replace the video and clear these annotations?')))return
  if(url)URL.revokeObjectURL(url)
  saved=cuts=[];historyStack=[];duration=0
  filename=file==='sample'?presets.sample.filename:file.name
  $('filename').textContent=filename
  url=file==='sample'?null:URL.createObjectURL(file)
  video.src=url || '/sample.mp4'
  if(!url){$('preset').value=presets.sample.preset;preset()}
  render()
}
$('file').onchange=e=>{loadVideo(e.target.files[0]);e.target.value=''}
$('sample').onclick=()=>loadVideo('sample')
video.onloadedmetadata=()=>{
  if(!Number.isFinite(video.duration))return message('Choose a video with a known duration.')
  duration=Math.round(video.duration*1000)
  render()
}
video.onerror=()=>message('Cannot preview this video. Try H.264 MP4.')
video.ontimeupdate=video.onseeked=sync
$('forward').onclick=()=>jump(now()+100)
$('back').onclick=()=>jump(now()-100)
$('undo').onclick=()=>{cuts=historyStack.pop();render()}
async function checked(doc){
  const res=await fetch('/api/ground-truth',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(doc)})
  const result=await res.json()
  if(!res.ok)throw Error(result.error)
  return result
}
$('load').onchange=async e=>{
  const file=e.target.files[0];e.target.value=''
  if(!file)return
  try{
    const doc=JSON.parse(await file.text())
    if(doc.kind!=='ground_truth'||!duration||doc.duration_ms!==duration||doc.video!==filename)
      throw Error('Open the matching video first, then choose its ground-truth JSON.')
    const restored=await checked({video:filename,duration_ms:duration,categories:doc.categories,cuts:doc.segments})
    if(cuts.length&&!confirm('Replace the current annotations?'))return
    historyStack=[]
    saved=cuts=restored.segments.map(({start_ms,label})=>({start_ms,label}))
    $('preset').value='custom'
    setSteps(restored.categories)
  }catch(err){message(err.message)}
}
$('run').onclick=async()=>{
  try{
    const doc=await checked({video:filename,duration_ms:duration,categories:steps,cuts})
    const link=document.createElement('a')
    link.download=filename.replace(/\.[^.]+$/,'')+'-ground-truth.json'
    link.href=URL.createObjectURL(new Blob([JSON.stringify(doc,null,2)],{type:'application/json'}))
    link.click()
    saved=cuts
    setTimeout(()=>URL.revokeObjectURL(link.href),30000)
  }catch(err){message(err.message)}
}
render()
loadPresets().then(data=>{
  presets=data;$('sample').hidden=!data.sample
}).catch(()=>message('Cannot load categories. Restart the local app.'))

window.addEventListener('beforeunload',event=>{
  if(cuts!==saved&&cuts.length){
    event.preventDefault()
    event.returnValue=true
  }
})
