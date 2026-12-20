(()=>{
 const received=document.querySelector('#id_receiving_type'), spending=document.querySelector('#id_spending_type');
 const receivingDetails=document.querySelector('#receiving-details'), spendingDetails=document.querySelector('#spending-details'), undecidedPhone=document.querySelector('#undecided-phone');
 if(!received||!spending)return;
 const syncRequired=()=>{
  const active=received.value==='received', source=document.querySelector('input[name="receiving_source"]:checked')?.value;
  const self=document.getElementById('id_self_phone');if(self)self.required=active&&source==='self';
  document.querySelectorAll('.phone-row').forEach(row=>{const input=row.querySelector('input');if(input)input.required=active&&source==='other'&&!row.hidden;});
 };
 const show=()=>{receivingDetails.hidden=received.value!=='received';spendingDetails.hidden=spending.value!=='payment';if(undecidedPhone)undecidedPhone.hidden=spending.value!=='undecided';const phone=document.getElementById('id_spending_owner_phone');if(phone)phone.required=spending.value==='undecided';syncRequired()};
 document.querySelectorAll('input[name="receiving_source"]').forEach(r=>r.addEventListener('change',syncRequired));
 received.addEventListener('change',show);spending.addEventListener('change',show);show();
 // Entering a value in an unselected card makes that card the explicit choice.
 const selectWhenFocused=(ids,name,value)=>ids.forEach(id=>document.getElementById(id)?.addEventListener('input',()=>{
   const radio=document.querySelector(`input[name="${name}"][value="${value}"]`);if(radio){radio.checked=true;syncRequired();}
 }));
 selectWhenFocused(['id_self_phone'],'receiving_source','self');
 selectWhenFocused(['id_issuer',...Array.from({length:10},(_,i)=>`id_other_phone_${i+1}`)],'receiving_source','other');
 selectWhenFocused(['id_beneficiary'],'spending_destination','other');
 const rows=[...document.querySelectorAll('.phone-row')], add=document.querySelector('.add-phone');
 const syncAdd=()=>{if(add)add.disabled=rows.every(row=>!row.hidden)};
 add?.addEventListener('click',()=>{const next=rows.find(row=>row.hidden);if(next){next.hidden=false;next.querySelector('input').focus();document.querySelector('input[name="receiving_source"][value="other"]').checked=true;}syncAdd();syncRequired();});
 rows.forEach(row=>row.querySelector('.remove-phone')?.addEventListener('click',()=>{row.querySelector('input').value='';row.querySelectorAll('.field-error').forEach(e=>e.remove());row.hidden=true;syncAdd();syncRequired();}));
 syncAdd();syncRequired();
 const sayad=document.querySelector('#id_sayad_id');
 if(sayad){
   const digits=s=>s.replace(/[^0-9۰-۹٠-٩]/g,'').slice(0,16);
   const format=s=>digits(s).replace(/(.{4})(?=.)/g,'$1 ');
   const update=()=>{const old=sayad.value, pos=sayad.selectionStart ?? old.length, count=digits(old.slice(0,pos)).length; sayad.value=format(old); let caret=0,n=0;while(caret<sayad.value.length&&n<count){if(sayad.value[caret]!==' ')n++;caret++;}sayad.setSelectionRange(caret,caret);};
   sayad.setAttribute('dir','ltr');sayad.addEventListener('input',update);if(sayad.value)update();
 }
})();
