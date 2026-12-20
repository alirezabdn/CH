(()=>{
 const dialog=document.getElementById('color-warning-dialog'),form=document.getElementById('color-warning-form');
 if(!dialog)return;
 // HTML open is the no-JavaScript fallback; make it a true modal where supported.
 if(typeof dialog.showModal==='function'){
   dialog.close();
   dialog.showModal();
 }
 const returnFocus=()=>document.querySelector('.choice-card.negative')?.focus();
 dialog.querySelector('#color-warning-confirm')?.focus();
 form?.addEventListener('submit',event=>{event.preventDefault();dialog.close();returnFocus()});
 dialog.addEventListener('close',returnFocus);
})();
