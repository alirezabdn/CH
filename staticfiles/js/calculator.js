(()=>{
 const display=document.getElementById('calcDisplay');if(!display)return;
 // Before a calculator-only page navigation, make its previous history entry
 // the home destination. This also covers browsers that skip synthetic entries
 // installed on the new document before the user can interact with it.
 const config=document.getElementById('calculator-back-config');
 if(config){
  const home=new URL(config.dataset.home,location.href);
  const calculator=new URL(config.dataset.calculator,location.href);
  function prepareBack(){
   try{history.replaceState({__rascheck_back_home_v1:true},'',home.href)}catch(e){}
  }
  // A BFCache restore can restore the calculator document at the home URL.
  window.addEventListener('pageshow',()=>{
   if(location.pathname===home.pathname)location.replace(home.href);
  });
  document.addEventListener('submit',event=>{
   if(event.defaultPrevented)return;
   const form=event.target;
   if(!(form instanceof HTMLFormElement) || !(form.matches('.ras-search') || form.id==='selection-form'))return;
   const action=new URL(form.getAttribute('action') || location.href,location.href);
   if(action.origin!==location.origin || action.pathname!==calculator.pathname)return;
   const button=event.submitter;
   const isDownload=button && ['excel','pdf'].includes(button.value);
   // A successful file download leaves this document open. Don't change its URL.
   // With no selection, the server returns an HTML error instead of a file.
   if(isDownload && form.querySelector('input[name="selected"]:checked'))return;
   form.setAttribute('action',action.href);
   prepareBack();
  });
  document.addEventListener('click',event=>{
   if(event.defaultPrevented || event.button!==0 || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey)return;
   const link=event.target.closest && event.target.closest('.calculator-list a[href]');
   if(!link || link.hasAttribute('download') || (link.target && link.target!=='_self'))return;
   const next=new URL(link.href,location.href);
   if(next.origin!==location.origin || next.pathname!==calculator.pathname || (next.search===location.search && next.hash))return;
   // Relative links must still resolve to the calculator after replaceState.
   link.href=next.href;
   prepareBack();
  });
 }
 const fa=s=>String(s).replace(/[0-9]/g,c=>'۰۱۲۳۴۵۶۷۸۹'[Number(c)]).replace('.', '٫');
 const norm=s=>s.replace(/[۰-۹٠-٩]/g,c=>String('۰۱۲۳۴۵۶۷۸۹'.indexOf(c)>=0?'۰۱۲۳۴۵۶۷۸۹'.indexOf(c):'٠١٢٣٤٥٦٧٨٩'.indexOf(c))).replace('٫','.');
 const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){let t=a%b;a=b;b=t}return a||1n};
 function frac(n,d=1n){if(d===0n)throw Error('division');if(d<0n){n=-n;d=-d}const g=gcd(n,d);n/=g;d/=g;if(n.toString().length>150||d.toString().length>150)throw Error('overflow');return {n,d}}
 function parse(s){s=norm(String(s));const negative=s.startsWith('-');if(negative)s=s.slice(1);const [a,b='']=s.split('.');let n=BigInt((a||'0')+b),d=10n**BigInt(b.length);return frac(negative?-n:n,d)}
 function decimal(v){let neg=v.n<0n,n=neg?-v.n:v.n,scale=100000000n,scaled=(n*scale*2n+v.d)/(2n*v.d);let whole=scaled/scale,tail=String(scaled%scale).padStart(8,'0').replace(/0+$/,'');return (neg&&scaled!==0n?'-':'')+whole+(tail?'.'+tail:'')}
 function format(s){let [a,b]=s.split('.');a=a.replace(/\B(?=(\d{3})+(?!\d))/g,'٬');return fa(a+(b!==undefined?'.'+b:''))}
 function operate(a,b,op){if(op==='+')return frac(a.n*b.d+b.n*a.d,a.d*b.d);if(op==='-')return frac(a.n*b.d-b.n*a.d,a.d*b.d);if(op==='*')return frac(a.n*b.n,a.d*b.d);if(op==='/')return frac(a.n*b.d,a.d*b.n);return b}
 const initial=JSON.parse(document.getElementById('calculator-initial').textContent)||'0';let current=parse(initial),acc=null,op=null,entry=null,fresh=true,error=false;
 function render(){display.textContent=error?'خطا':format(entry!==null?entry:decimal(current))}
 function press(key){
  try{
   if(key==='clear'){current=frac(0n);acc=null;op=null;entry=null;fresh=true;error=false}
   else if(error){return}
   else if(/^\d$/.test(key)||key==='.'){
    if(fresh||entry===null){entry='0';fresh=false}
    if(key==='.'&&!entry.includes('.'))entry+='.';
    else if(key!=='.'&&entry.replace(/[^0-9]/g,'').length<30)entry=entry==='0'?key:entry+key;
    current=parse(entry)
   }else if(key==='back'){
    entry=entry===null?decimal(current):entry;entry=entry.slice(0,-1);if(!entry||entry==='-')entry='0';current=parse(entry);fresh=false
   }else if(key==='percent'){current=frac(current.n,current.d*100n);entry=null;fresh=false}
   else if(['+','-','*','/'].includes(key)){
    if(op&&!fresh) current=operate(acc,current,op);
    if(!op||!fresh) acc=current;
    op=key;entry=null;fresh=true
   }else if(key==='='){
    if(op&&acc!==null){current=operate(acc,current,op);acc=null;op=null;entry=null;fresh=true}
   }
  }catch(e){error=true;acc=null;op=null;entry=null;fresh=true}
  render()
 }
 document.querySelectorAll('[data-calc]').forEach(b=>b.addEventListener('click',()=>press(b.dataset.calc)));
 document.addEventListener('keydown',e=>{if(e.ctrlKey||e.metaKey||e.altKey||e.target.matches('input,textarea,select,[contenteditable="true"]'))return;let k=norm(e.key);if(k==='Enter')k='=';else if(k==='Backspace')k='back';else if(k==='Escape'||k==='Delete')k='clear';else if(k==='%')k='percent';else if(k==='x'||k==='X')k='*';if(/^\d$/.test(k)||['.','+','-','*','/','=','percent','back','clear'].includes(k)){e.preventDefault();press(k)}});
 render();
})();
