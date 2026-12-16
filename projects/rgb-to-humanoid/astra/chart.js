(async function(){
 const el=id=>document.getElementById(id)
 const response=await fetch('./traces.json')
 if(!response.ok)return
 const data=await response.json()
 const slider=el('moment'),names={dex3:'Dex3',brainco:'BrainCo',dex1:'Dex1'}
 for(const id of Object.keys(names)){
  const path=data[id].map(([mm],i)=>(i?'L':'M')+(56+2.72*(i+1))+' '+(198-1.12*mm)).join(' ')
  el('line-'+id).setAttribute('d',path)
 }
 function update(){
  const k=Number(slider.value)
  el('probe').setAttribute('transform','translate('+(56+2.72*k)+' 0)')
  el('seconds').textContent=(k*.04).toFixed(2)+' s'
  slider.setAttribute('aria-valuetext',el('seconds').textContent)
  el('values').replaceChildren(...Object.entries(names).map(([id,name])=>{
   const [mm,pads]=data[id][k-1],line=document.createElement('span')
   line.textContent=name+' · '+(mm/10).toFixed(1)+' cm · '+pads+(pads===1?' pad':' pads')
   return line
  }))
 }
 slider.oninput=update
 update()
 el('trace-plot').hidden=false
})().catch(error=>console.warn('Lift chart unavailable',error))
