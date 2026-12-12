const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert')
const board = fs.readFileSync(path.join(__dirname, '../plugins/feature-board/skills/feature-board/assets/board.html'), 'utf8')
const output = path.join(__dirname, '../docs/equipo')
fs.mkdirSync(output, {recursive: true})
const {buddy,BUDDIES,PALETTE,teamColours} = new Function(board.slice(board.indexOf('const PALETTE'),board.indexOf('function chip('))+';return {buddy,BUDDIES,PALETTE,teamColours}')()
const team = {
  developer:['Igor','Implementación'], planner:['Itxi','Planificación'], designer:['Ane','Diseño'],
  inspector:['Gotzon','Inspección'], photographer:['Gabi','Fotografía'], mechanic:['Endika','Mecánica'],
  robot:['Ura.bat','Operador'], conductor:['Jon','Dirección'], archivist:['Pablo','Archivo'],
  owner:['ProductOwner','Product Owner']
}
assert.deepStrictEqual(Object.keys(team).sort(),Object.keys(BUDDIES).sort())
const actions={edit:'Trabajo',read:'Lectura',run:'Ejecución',success:'Resultado',request:'Permiso',search:'Búsqueda',think:'Pensando',blocked:'Bloqueo',sleep:'Pausa'}
const decisions={plan:'Planificación',design:'Diseño',question:'Consulta',review:'Revisión',approve:'Visto bueno',changes:'Cambios'}
function page(title,body,individual=false){
  return `<!doctype html><html lang="es"><meta charset=utf-8><title>${title} · Workflow Board</title><meta name="viewport" content="width=device-width, initial-scale=1"><style>
${board.slice(board.indexOf('.buddy .f {'),board.indexOf('/* The operator:'))}
body{background:#0d0e1b;color:white;font:16px system-ui;margin:26px auto;max-width:980px;padding:0 12px}
h1{font-size:23px;margin:12px 0 18px}nav{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:18px;align-items:center}
button{background:#1b2034;color:#bec6df;border:1px solid #343953;border-radius:8px;font:inherit;padding:7px 12px;cursor:pointer}
button[aria-pressed=true],button:hover,a:hover{color:#2ef2ff;border-color:#2ef2ff}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%, ${individual&& !title.startsWith('Ura.bat')&& title!=='Product Owner'?205:260}px),1fr));gap:12px}
article{text-align:center;background:#151829;border:1px solid #292e47;border-radius:12px;padding:13px 0;color:#d6dbf4;position:relative}
a{color:inherit;text-decoration:none}article a:after{content:"";position:absolute;inset:0}
article:has(a:hover),article:focus-within{border-color:#2ef2ff}
h2{font-size:19px;color:white;margin:0}p{font-size:14px;color:#acb6da;margin:2px 0 0}
svg{display:block;width:${individual?title.startsWith('Ura.bat')?108:162:108}px;margin:10px auto;shape-rendering:crispEdges}
 .operator{display:inline-flex;align-items:center;gap:8px;font-size:14px;color:#90b3ff;border:1px solid #3d5afe;border-radius:8px;padding:4px 10px;margin-top:12px}.operator svg{width:26px;margin:0}small svg{width:36px;margin:8px auto 0}.buddy{display:block}.paused *{animation-play-state:paused!important}@media(prefers-reduced-motion:reduce){.buddy,.buddy *{animation:none!important}}button:last-child{margin-left:auto}
</style><body>${individual?'<a href="equipo.html">← Equipo</a>':''}<h1>Workflow Board · ${title}</h1>
<nav>${individual?'':Object.entries(actions).filter(([a])=>!['success','request'].includes(a)).map(([a,label])=>'<button data-act="'+a+'">'+label+'</button>').join('')}
${individual?'':'<a href="ProductOwner.html">Product Owner</a>'}<button id="pause">Pausar</button></nav><main>${body}</main>
<script>
const buttons=document.querySelectorAll('[data-act]')
function show(act){
 buttons.forEach(b=>b.setAttribute('aria-pressed',b.dataset.act===act))
 document.querySelectorAll('[data-frame]').forEach(d=>d.hidden=d.dataset.frame!==act)
}
buttons.forEach(b=>b.onclick=()=>show(b.dataset.act))
show(Array.from(buttons).some(b=>b.dataset.act===location.hash.slice(1))?location.hash.slice(1):'edit')
document.getElementById('pause').onclick=function(){this.textContent=document.body.classList.toggle('paused')?'Reanudar':'Pausar'}
</script></body></html>`
}
const choir=teamColours.map((c,i)=>[Object.keys(team)[i],c])
const legend='<article><h2>Notas de Jon</h2><div style="text-align:left;display:inline-block">'+choir.map(([role,c])=>
  '<div style="margin-top:7px"><span style="font-size:20px;color:'+PALETTE[c]+'">♫</span> '+team[role][0]+'</div>').join('')+'</div></article>'
let gallery=''
for(const [role,[name,label]] of Object.entries(team)){
  if(role==='owner'){
    const cards=Object.entries(decisions).map(([act,title])=>{
      const svg=buddy(role,act)
      return '<article><h2>'+title+'</h2>'+svg+'<small>'+svg+'</small></article>'
    }).join('')
    fs.writeFileSync(path.join(output,name+'.html'),page(label,cards,true))
    continue
  }
  let states=''
  gallery+='<article><h2><a href="'+name+'.html">'+name+'</a></h2><p>'+label+'</p>'
  for(const [act,title] of Object.entries(actions)){
    if(!BUDDIES[role].acts[act])continue
    const svg=buddy(role,act)
    assert(!svg.includes('undefined'))
    const art=svg+'<small>'+svg+'</small>'
    states+='<article><h2>'+title+'</h2>'+art+(role==='robot'?'<div class="operator">'+svg+'Operador</div>':'')+'</article>'
    if(!['success','request'].includes(act))gallery+='<div data-frame="'+act+'">'+art+'</div>'
  }
  if(role==='planner')states+=legend.replace('Notas de Jon','Pósits de Itxi').replaceAll('♫','■')
  if(role==='designer')states+=legend.replace('Notas de Jon','Colores de Ane').replaceAll('♫','♥')
  if(role==='conductor')states+=legend
  if(role==='archivist')states+=legend.replace('Notas de Jon','Carpetas de Pablo').replaceAll('♫','▰')
  gallery+='</article>'
  fs.writeFileSync(path.join(output,name+'.html'),page(name+' · '+label,states,true))
}
fs.writeFileSync(path.join(output,'equipo.html'),page('Equipo',gallery))
