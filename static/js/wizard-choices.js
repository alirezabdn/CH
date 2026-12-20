(()=>{
 const shell=document.querySelector('.wizard-shell');if(!shell)return;
 function popup(){
  const dialog=document.getElementById('color-warning-dialog');if(!dialog)return;
  if(typeof dialog.showModal==='function'&&!dialog.matches(':modal')){if(dialog.open)dialog.close();dialog.showModal();}
  const btn=dialog.querySelector('#color-warning-confirm');btn?.focus({preventScroll:true});
  dialog.querySelector('form')?.addEventListener('submit',e=>{e.preventDefault();dialog.close();document.querySelector('.choice-card.negative')?.focus({preventScroll:true})});
 }
 shell.addEventListener('submit',async e=>{
  const form=e.target, button=e.submitter;if(!button?.matches('.choice-card'))return;
  e.preventDefault();const top=window.scrollY;let data=new FormData(form);data.set('choice',button.value);
  document.querySelectorAll('.choice-card').forEach(x=>x.disabled=true);
  try{
   const response=await fetch(form.getAttribute('action')||window.location.href,{method:'POST',body:data,credentials:'same-origin'});
   if(!response.ok||!response.url.includes('/panel/cheques/create/'))throw Error('request failed');
   const html=await response.text(),doc=new DOMParser().parseFromString(html,'text/html');
   const fresh=doc.querySelector('.wizard-card'),current=document.querySelector('.wizard-card');if(!fresh||!current)throw Error('invalid response');
   current.innerHTML=fresh.innerHTML;window.scrollTo(0,top);popup();
  }catch(err){document.querySelectorAll('.choice-card').forEach(x=>x.disabled=false);alert('ثبت انتخاب انجام نشد؛ لطفاً دوباره تلاش کنید.');}
 });
})();
