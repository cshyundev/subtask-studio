'use strict'
document.querySelector('header').innerHTML = `<div class="wrap bar">
  <svg width="35" height="35" viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="10" fill="#5145d5"/><path d="M9 10v16m12-11v11" stroke="#fff" stroke-width="4" stroke-linecap="round"/><path d="M15 10v10M27 10v16" stroke="#bdc6ff" stroke-width="4" stroke-linecap="round"/></svg>
  <strong>Subtask Studio</strong><nav aria-label="Workflows">
    <a href="/">Segment</a><a href="/annotate">Annotate</a><a href="/evaluate">Evaluate</a>
  </nav><span class="grow"></span>
  <span class="local"><i></i> Local processing</span>
</div>`
for(const link of document.querySelectorAll('nav a')){
  if(link.pathname===location.pathname)link.setAttribute('aria-current','page')
}

// Both editors use the same task menu and start with an empty custom sequence.
async function loadPresets(){
  const response=await fetch('/api/config')
  if(!response.ok)throw Error('Cannot load categories.')
  const {presets,sample}=await response.json()
  const menu=document.getElementById('preset')
  for(const task of presets)menu.add(new Option(task.title,task.key))
  menu.hidden=!presets.length
  return {steps:new Map(presets.map(task=>[task.key,task.categories])),sample}
}
