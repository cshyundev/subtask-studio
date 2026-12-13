'use strict'
const $ = id => document.getElementById(id)
const video = $('video')
const colors = ['#6256ce','#168779','#bc7521','#3979bc','#b94c79','#3486a6','#7b8342','#854fb0']
const color = i => i<0?'#788190':colors[i%colors.length]
const icons = {expand:'M4 5h16v12H9l-5 4z M8 9h8 M8 13h5',up:'M6 15l6-6 6 6',down:'M6 9l6 6 6-6',remove:'M6 6l12 12M18 6L6 18'}
const stamp = ms => {
  const s = Math.floor(ms/1000)
  return String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')
}
let presets={steps:new Map()}, steps=[], source=null, url, data, controller, previous=-1
const blank = () => ({name:'',description:''})
function message(text=''){
  $('error').textContent=text
  $('error').hidden=!text
}
function clearResults(){
  data=null
  previous=-1
  $('result').hidden=$('live').hidden=true
  $('skip').checked=false
  message()
}
function ready(){
  $('run').disabled=!!controller || !source || !steps.length
}
function invalidate(){
  $('preset').value='custom'
  clearResults()
  ready()
}
function choosePreset(key){
  steps=key==='custom'?[blank(),blank()]:presets.steps.get(key).map(s=>({...s}))
  $('preset').value=key
  clearResults()
  drawSteps()
}
function action(type,title,fn){
  const b=document.createElement('button')
  b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[type]+'"/></svg>'
  b.title=title
  b.setAttribute('aria-label',title)
  b.onclick=fn
  return b
}
function drawSteps(){
  $('steps').replaceChildren()
  steps.forEach((step,i)=>{
    const el=document.createElement('div')
    el.className='step'
    const row=document.createElement('div')
    row.className='row'
    const n=document.createElement('span')
    n.className='number'
    n.textContent=i+1
    n.style.background=color(i)
    const input=document.createElement('input')
    input.setAttribute('aria-label','Category '+(i+1))
    input.maxLength=128
    input.value=step.name
    input.placeholder='Step name'
    input.oninput=()=>{
      // A hidden preset description for a different action would bias the new category.
      if(step.description && [...presets.steps.values()].some(list=>
        list.some(x=>x.name===step.name && x.description===step.description))){
        step.description=cue.value=''
      }
      step.name=input.value
      invalidate()
    }
    const cue=document.createElement('textarea')
    cue.hidden=true
    cue.rows=2
    cue.maxLength=1000
    cue.setAttribute('aria-label','Visual details for category '+(i+1))
    cue.placeholder='Optional · What can you see when this step happens?'
    cue.value=step.description
    cue.oninput=()=>{step.description=cue.value;invalidate()}
    const expand=action('expand','Visual details for step '+(i+1),()=>{
      cue.hidden=!cue.hidden
      expand.setAttribute('aria-expanded',String(!cue.hidden))
      expand.style.color=cue.hidden?'':'var(--accent)'
      if(!cue.hidden)cue.focus()
    })
    expand.setAttribute('aria-expanded','false')
    function move(j){
      ;[steps[i],steps[j]]=[steps[j],steps[i]]
      invalidate()
      drawSteps()
      $('steps').children[j].querySelector('input').focus()
    }
    const up=action('up','Move step '+(i+1)+' up',()=>move(i-1))
    const down=action('down','Move step '+(i+1)+' down',()=>move(i+1))
    const remove=action('remove','Remove step '+(i+1),()=>{
      steps.splice(i,1)
      invalidate()
      drawSteps()
    })
    up.disabled=i===0
    down.disabled=i===steps.length-1
    remove.disabled=steps.length===1
    row.append(n,input,expand,up,down,remove)
    el.append(row,cue)
    $('steps').append(el)
  })
  $('add').disabled=steps.length>=253
  ready()
}
$('add').onclick=()=>{
  steps.push(blank())
  invalidate()
  drawSteps()
  $('steps').lastChild.querySelector('input').focus()
}
$('partial').onchange=()=>clearResults()
$('preset').onchange=()=>choosePreset($('preset').value)
function setSource(file){
  if(controller)return
  clearResults()
  if(url)URL.revokeObjectURL(url)
  video.pause()
  video.removeAttribute('src')
  video.load()
  source=file
  $('file').value=''
  $('meta').textContent=''
  $('codec').hidden=true
  $('stage').hidden=$('fileline').hidden=$('remove').hidden=!file
  $('browse').hidden=!!file
  $('sample').hidden=!!file || !presets?.sample
  if(file){
    const sample=file==='sample'
    if(sample){
      choosePreset(presets.sample.preset)
      $('partial').checked=false
    }
    url=sample?null:URL.createObjectURL(file)
    $('filename').textContent=sample?presets.sample.filename:file.name
    video.src=sample?'/sample.mp4':url
  }
  ready()
}
video.onloadedmetadata=()=>{
  if(Number.isFinite(video.duration))$('meta').textContent=stamp(video.duration*1000)+' · '+video.videoWidth+' × '+video.videoHeight
}
video.onerror=()=>{$('codec').hidden=!source}
$('browse').onclick=$('replace').onclick=()=>$('file').click()
$('remove').onclick=()=>setSource(null)
$('sample').onclick=()=>setSource('sample')
function accept(files){
  if(!files.length)return
  if(files.length!==1)return message('Choose just one video at a time.')
  if(!/\.(mp4|m4v|mov|webm|mkv|avi)$/i.test(files[0].name) || !files[0].size)
    return message('Choose a nonempty MP4, MOV, M4V, WebM, MKV or AVI file.')
  setSource(files[0])
}
$('file').onchange=()=>accept($('file').files)
window.addEventListener('dragover',e=>{
  e.preventDefault()
  if(!controller)document.body.classList.add('dragging')
})
window.addEventListener('dragleave',e=>{
  if(!e.relatedTarget)document.body.classList.remove('dragging')
})
window.addEventListener('drop',e=>{
  e.preventDefault()
  document.body.classList.remove('dragging')
  if(!controller)accept(e.dataTransfer.files)
})

function progress(update){
  if(update.error)throw new Error(update.error)
  if(update.result){showResults(update.result);return}
  const t=update.time || 0, duration=update.duration || 0
  $('status').textContent=update.status+(duration?' · '+stamp(t*1000)+' / '+stamp(duration*1000):'')
  if(duration)$('meter').value=Math.min(1,t/duration)
  else $('meter').removeAttribute('value')
}
async function run(){
  const names=steps.map(s=>s.name.trim().toLowerCase())
  if(names.includes(''))return message('Give every category a name.')
  if(new Set(names).size!==names.length || names.includes('idle'))
    return message('Use different names for each category. Idle is already included.')
  const form=new FormData()
  form.set('steps',JSON.stringify(steps))
  form.set('partial',String($('partial').checked))
  if(source==='sample')form.set('sample','true')
  else form.set('video',source)
  clearResults()
  controller=new AbortController()
  $('controls').disabled=$('remove').disabled=$('replace').disabled=true
  $('progress').hidden=false
  progress({status:'Reading video locally'})
  ready()
  try{
    const response=await fetch('/api/analyze',{method:'POST',body:form,signal:controller.signal})
    if(!response.ok)throw new Error((await response.json()).error)
    const reader=response.body.pipeThrough(new TextDecoderStream()).getReader()
    let pending=''
    for(;;){
      const {value,done}=await reader.read()
      if(done)break
      const lines=(pending+value).split('\n')
      pending=lines.pop()
      for(const line of lines)if(line)progress(JSON.parse(line))
    }
    if(!data)throw new Error('No result received. Try again.')
  }catch(err){
    message(err.name==='AbortError'?'Analysis canceled.':err.message)
  }finally{
    controller=null
    $('controls').disabled=$('remove').disabled=$('replace').disabled=false
    $('progress').hidden=true
    ready()
  }
}
$('run').onclick=run
$('cancel').onclick=()=>controller?.abort()
function seek(ms){
  if(!video.error)video.currentTime=ms/1000
}
function jumpTo(ms){
  seek(ms)
  if($('stage').getBoundingClientRect().top<0)
    $('stage').scrollIntoView({block:'start',behavior:'smooth'})
}
function precise(ms){
  return stamp(ms)+'.'+String(ms%1000).padStart(3,'0')
}
function sync(){
  if(!data)return
  const ms=Math.min(data.duration_ms-1,Math.round(video.currentTime*1000))
  const i=data.segments.findLastIndex(r=>r.start_ms<=ms)
  if(i<0)return
  const r=data.segments[i]
  if(!r.keep && $('skip').checked && !video.paused){
    if(r.end_ms>=data.duration_ms){video.pause();seek(data.duration_ms)}
    else seek(r.end_ms)
    return
  }
  $('playhead').style.left=100*ms/data.duration_ms+'%'
  if(i===previous)return
  previous=i
  const row=$('list').children[i]
  for(const child of $('list').children)child.classList.toggle('active',child===row)
  if(row.offsetTop<$('list').scrollTop || row.offsetTop+row.offsetHeight>$('list').scrollTop+$('list').clientHeight)
    $('list').scrollTop=row.offsetTop
  $('live').hidden=!!video.error
  $('live').textContent=(r.cycle?'Cycle '+r.cycle+' · ':'')+r.label
  $('live').style.setProperty('--step',row.firstChild.style.backgroundColor)
}
video.ontimeupdate=video.onseeked=video.onplay=$('skip').onchange=sync
function showResults(result){
  data=result
  $('result').hidden=false
  const {duration_ms:total,segments}=result
  $('timeline').replaceChildren()
  $('list').replaceChildren()
  $('duration').textContent=precise(total)
  $('count').textContent=segments.length
  const idle=segments.reduce((v,r)=>v+(r.keep?0:r.end_ms-r.start_ms),0)
  const cycles=new Set(segments.map(r=>r.cycle).filter(Boolean)).size
  $('summary').textContent=cycles+' cycle'+(cycles===1?'':'s')+' observed'+' · '+(idle/1000).toFixed(1)+' s idle'
  $('skip').disabled=!idle
  for(const r of segments){
    const c=color(result.categories.findIndex(s=>s.name===r.label))
    const bar=document.createElement('button')
    const times=precise(r.start_ms)+' – '+precise(r.end_ms)
    bar.title=r.label+' · '+times
    bar.setAttribute('aria-label',bar.title)
    bar.style.width=100*(r.end_ms-r.start_ms)/total+'%'
    bar.style.backgroundColor=c
    const row=document.createElement('button')
    row.className='segment'
    row.innerHTML='<span class="dot"></span><small></small><b></b><time></time>'
    row.children[0].style.backgroundColor=c
    row.children[1].textContent=r.cycle?'C'+r.cycle:'—'
    row.children[2].textContent=r.label
    row.children[3].textContent=times
    row.title=(r.start_ms/1000).toFixed(3)+' – '+(r.end_ms/1000).toFixed(3)+' s'
    row.onclick=bar.onclick=()=>jumpTo(r.start_ms)
    $('list').append(row)
    $('timeline').append(bar)
  }
  const head=document.createElement('div')
  head.id='playhead'
  $('timeline').append(head)
  sync()
  $('stage').scrollIntoView({block:'start',behavior:'smooth'})
}
function download(ext){
  const a=document.createElement('a')
  const name=data.video.replace(/\.[^.]+$/,'')
  const isCSV=ext==='csv'
  const quote=s=>'"'+s.replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"'
  const content=isCSV?['cycle,label,start_ms,end_ms,keep',...data.segments.map(
    r=>[r.cycle,quote(r.label),r.start_ms,r.end_ms,r.keep].join(','))].join('\r\n'):JSON.stringify(data,null,2)
  a.href=URL.createObjectURL(new Blob([content],{type:isCSV?'text/csv':'application/json'}))
  a.download=name+'-prediction.'+ext
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
$('csv').onclick=()=>download('csv')
$('json').onclick=()=>download('json')
choosePreset('custom')
loadPresets().then(config=>{
  presets=config
  if(config.sample){
    $('sample').hidden=!!source
    $('sampleName').textContent=config.sample.filename
    $('thumb').src='/sample.mp4#t=15'
  }
}).catch(()=>message('Could not load presets. You can still enter categories manually.'))
