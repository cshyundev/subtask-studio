'use strict'
const $=id=>document.getElementById(id)
const frame=$('report')
let html, observer
function clearReport(){
  $('error').hidden=frame.hidden=$('download').hidden=true
  $('compare').disabled=!$('reference').files.length||!$('prediction').files.length
  observer?.disconnect()
  frame.removeAttribute('srcdoc')
}
$('reference').onchange=$('prediction').onchange=clearReport
frame.onload=()=>{
  if(frame.hidden)return
  const main=frame.contentDocument.querySelector('main')
  if(!main)return
  observer=new ResizeObserver(()=>{frame.style.height=(main.offsetHeight+4)+'px'})
  observer.observe(main)
}
async function read(id){
  try{return JSON.parse(await $(id).files[0].text())}
  catch{throw Error('Choose a valid JSON file for '+(id==='reference'?'ground truth.':'the prediction.'))}
}
async function compare(){
  clearReport()
  const controls=['reference','prediction','compare'].map($)
  controls.forEach(el=>el.disabled=true)
  try{
    const doc={reference:await read('reference'),prediction:await read('prediction')}
    const response=await fetch('/api/evaluate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(doc)})
    if(!response.ok)throw Error((await response.json()).error)
    html=await response.text()
    frame.hidden=$('download').hidden=false
    frame.srcdoc=html
  }catch(err){
    $('error').textContent=err.message
    $('error').hidden=false
  }finally{
    controls.forEach(el=>el.disabled=false)
    $('compare').disabled=!$('reference').files.length||!$('prediction').files.length
  }
}
$('compare').onclick=compare
$('download').onclick=()=>{
  const link=document.createElement('a')
  link.download='comparison.html'
  link.href=URL.createObjectURL(new Blob([html],{type:'text/html'}))
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),30000)
}
