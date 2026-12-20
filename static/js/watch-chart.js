(()=>{
 'use strict';
 const canvas=document.querySelector('.chart-canvas');
 const tooltip=canvas?.querySelector('.chart-tooltip');
 if(!canvas||!tooltip)return;
 const name=tooltip.querySelector('.chart-tooltip-name');
 const count=tooltip.querySelector('.chart-tooltip-count');
 const amount=tooltip.querySelector('.chart-tooltip-amount');
 let active=null;
 function hide(){tooltip.hidden=true;active=null;}
 function show(month){
  active=month;name.textContent=month.dataset.name;count.textContent=month.dataset.count;amount.textContent=month.dataset.amount;
  tooltip.hidden=false;
  const svg=canvas.querySelector('.watch-svg');
  const svgBox=svg.getBoundingClientRect();
  const scaleX=svgBox.width/1420,scaleY=svgBox.height/290;
  const viewport=canvas.closest('.chart-scroll').getBoundingClientRect();
  const bounds=canvas.getBoundingClientRect();
  const visibleLeft=Math.max(0,viewport.left-bounds.left);
  const visibleRight=Math.min(canvas.clientWidth,viewport.right-bounds.left);
  const left=Math.max(visibleLeft+4,Math.min(visibleRight-tooltip.offsetWidth-4,Number(month.dataset.x)*scaleX-tooltip.offsetWidth/2));
  const top=Math.max(2,Number(month.dataset.y)*scaleY-tooltip.offsetHeight-10);
  tooltip.style.left=left+'px';tooltip.style.top=top+'px';
 }
 canvas.querySelectorAll('.chart-month').forEach(month=>{
  // Keep the SVG title as a no-JavaScript fallback, without duplicate browser tooltips.
  month.querySelector('title')?.remove();
  month.addEventListener('pointerenter',event=>{if(event.pointerType!=='touch')show(month);});
  month.addEventListener('pointerleave',event=>{if(event.pointerType!=='touch'&&document.activeElement!==month)hide();});
  month.addEventListener('focus',()=>show(month));
  month.addEventListener('blur',hide);
  month.addEventListener('click',()=>show(month));
  month.addEventListener('keydown',event=>{
   if(event.key==='Escape'){hide();month.blur();}
   if(event.key==='Enter'||event.key===' '){event.preventDefault();show(month);}
  });
 });
 document.addEventListener('pointerdown',event=>{if(active&&!event.target.closest('.chart-month'))hide();});
 window.addEventListener('resize',()=>{if(active)show(active);});
})();
