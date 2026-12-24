(() => {
 const select=document.getElementById('id_party_choice'), issuer=document.getElementById('id_issuer'), data=document.getElementById('party-names'), phoneField=document.getElementById('party-phone-field');
 if(!select||!issuer||!data)return;
 let names={};try{names=JSON.parse(data.textContent)}catch(e){}
 function update(fill){
  const value=select.value, known=Object.prototype.hasOwnProperty.call(names,value);
  if(fill&&known)issuer.value=names[value];
  issuer.readOnly=known;
  if(phoneField)phoneField.hidden=value!=='new';
 }
 select.addEventListener('change',()=>update(true));update(false);
})();
