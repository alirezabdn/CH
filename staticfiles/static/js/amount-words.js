(()=>{
 'use strict';
 const input=document.getElementById('id_amount');
 const output=document.getElementById('amount-in-words');
 if(!input||!output)return;
 const ones=['','یک','دو','سه','چهار','پنج','شش','هفت','هشت','نه'];
 const teens=['ده','یازده','دوازده','سیزده','چهارده','پانزده','شانزده','هفده','هجده','نوزده'];
 const tens=['','','بیست','سی','چهل','پنجاه','شصت','هفتاد','هشتاد','نود'];
 const hundreds=['','صد','دویست','سیصد','چهارصد','پانصد','ششصد','هفتصد','هشتصد','نهصد'];
 const scales=['','هزار','میلیون','میلیارد','تریلیون','کوادریلیون','کوینتیلیون','سکستیلیون','سپتیلیون','اکتیلیون'];
 function group(n){
  const parts=[];const h=Math.floor(n/100),r=n%100;
  if(h)parts.push(hundreds[h]);
  if(r>=10&&r<20)parts.push(teens[r-10]);
  else {if(r>=20)parts.push(tens[Math.floor(r/10)]);if(r%10)parts.push(ones[r%10]);}
  return parts.join(' و ');
 }
 function convert(digits){
  digits=digits.replace(/^0+/,'')||'0';if(digits==='0')return 'صفر';
  const groups=[];let scale=0;
  while(digits.length){
   const chunk=digits.slice(-3);digits=digits.slice(0,-3);
   const value=Number(chunk);if(value)groups.unshift(group(value)+(scales[scale]?' '+scales[scale]:''));
   scale++;
  }
  return groups.join(' و ');
 }
 function formatInput(){
  const original=input.value;
  if(!/^[0-9۰-۹٠-٩,٬ ]*$/.test(original))return;
  const before=typeof input.selectionStart==='number'?input.selectionStart:original.length;
  const countDigits=str=>(str.match(/[0-9۰-۹٠-٩]/g)||[]).length;
  const digitsBefore=countDigits(original.slice(0,before));
  const digits=original.replace(/[,٬ ]/g,'');
  const formatted=digits.replace(/\B(?=(?:[0-9۰-۹٠-٩]{3})+(?![0-9۰-۹٠-٩]))/g,'٬');
  if(formatted===original)return;
  input.value=formatted;
  let caret=0,seen=0;
  while(caret<formatted.length&&seen<digitsBefore){if(/[0-9۰-۹٠-٩]/.test(formatted[caret]))seen++;caret++;}
  if(typeof input.setSelectionRange==='function')input.setSelectionRange(caret,caret);
 }
 function update(){
  formatInput();
  let raw=input.value.trim().replace(/[۰-۹٠-٩]/g,c=>String('۰۱۲۳۴۵۶۷۸۹'.indexOf(c)>=0?'۰۱۲۳۴۵۶۷۸۹'.indexOf(c):'٠١٢٣٤٥٦٧٨٩'.indexOf(c)));
  if(!raw){output.textContent='';return;}
  raw=raw.replace(/[ ,٬]/g,'');
  if(!/^[0-9]+$/.test(raw)){output.textContent='برای نمایش مبلغ به حروف، فقط رقم و جداکننده مجاز وارد کنید.';return;}
  const digits=raw.replace(/^0+/,'')||'0';
  if(digits.length>30){output.textContent='مبلغ واردشده بیش از محدوده قابل نمایش است.';return;}
  output.textContent=convert(digits)+' تومان'+(digits==='0'?' — مبلغ باید بزرگ‌تر از صفر باشد.':(digits.length>16 || (digits.length===16 && digits>'9000000000000000')?' — مبلغ بیش از سقف مجاز ثبت چک است.':''));
 }
 input.addEventListener('keydown',event=>{
  const pos=input.selectionStart;
  if(event.key==='Backspace' && pos>0 && pos===input.selectionEnd && /[,٬ ]/.test(input.value[pos-1])){
   event.preventDefault();input.value=input.value.slice(0,pos-2)+input.value.slice(pos);input.setSelectionRange(pos-2,pos-2);update();
  }
 });
 input.addEventListener('input',update);update();
})();
