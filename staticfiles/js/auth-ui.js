/* Visual OTP inputs only: the existing server endpoint remains authoritative. */
(() => {
  'use strict';
  const cooldownKey = 'rascheck-otp-ui-last-request';
  const now = () => Date.now();
  const putTime = () => { try { sessionStorage.setItem(cooldownKey, String(now())); } catch (_) {} };
  const phoneForm = document.querySelector('[data-auth-phone-form]');
  phoneForm?.addEventListener('submit', putTime);
  const form = document.querySelector('[data-otp-form]');
  if (!form) return;
  const original = form.querySelector('[name=code]');
  const box = form.querySelector('[data-otp-boxes]');
  const normalize = text => String(text || '').replace(/[۰-۹٠-٩]/g, c => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(c) >= 0 ? '۰۱۲۳۴۵۶۷۸۹'.indexOf(c) : '٠١٢٣٤٥٦٧٨٩'.indexOf(c))).replace(/[^0-9]/g, '');
  const inputs = Array.from({length:6}, (_, index) => {
    const field = document.createElement('input');
    field.type = 'text'; field.inputMode = 'numeric'; field.maxLength = 1;
    field.className = 'form-input otp-input'; field.setAttribute('aria-label', `رقم ${index + 1} کد تأیید`);
    if (index === 0) field.autocomplete = 'one-time-code';
    box.append(field); return field;
  });
  const sync = () => { original.value = inputs.map(x => x.value).join(''); inputs[0].setCustomValidity(''); };
  const distribute = (text, start = 0) => {
    const digits = normalize(text).slice(0, 6 - start);
    for (let i=0; i<digits.length; i++) inputs[start+i].value = digits[i];
    sync(); if (digits.length) inputs[Math.min(start+digits.length, 5)].focus();
  };
  inputs.forEach((field, i) => {
    field.addEventListener('input', () => {
      const digit = normalize(field.value).slice(-1); field.value = digit; sync();
      if (digit && i < 5) inputs[i+1].focus();
    });
    field.addEventListener('paste', event => { event.preventDefault(); distribute(event.clipboardData?.getData('text'), i); });
    field.addEventListener('keydown', event => {
      if (event.key === 'Backspace' && !field.value && i) { inputs[i-1].focus(); inputs[i-1].value=''; sync(); event.preventDefault(); }
      else if (event.key === 'ArrowLeft' && i) { inputs[i-1].focus(); event.preventDefault(); }
      else if (event.key === 'ArrowRight' && i<5) { inputs[i+1].focus(); event.preventDefault(); }
    });
  });
  distribute(original.value); original.required=false; original.hidden=true; box.hidden=false; inputs[0].focus();
  form.addEventListener('submit', event => {
    sync(); if (original.value.length !== 6) { event.preventDefault(); inputs[0].setCustomValidity('کد شش‌رقمی را کامل وارد کنید.'); inputs[0].reportValidity(); }
  });
  const resendForm = document.querySelector('[data-resend-form]');
  const resendButton = document.querySelector('[data-resend-button]');
  if (resendForm && resendButton) {
    let sent; try { sent = Number(sessionStorage.getItem(cooldownKey)) || 0; } catch (_) { sent = 0; }
    if (!sent || sent > now()) { sent=now(); try { sessionStorage.setItem(cooldownKey,String(sent)); } catch (_) {} }
    const tick = () => {
      const remaining=Math.max(0, Math.ceil((sent+60000-now())/1000));
      resendButton.disabled=remaining>0;
      resendButton.textContent=remaining ? `ارسال مجدد (${remaining} ثانیه)` : 'ارسال مجدد';
      if (remaining) window.setTimeout(tick, 1000);
    };
    tick(); resendForm.addEventListener('submit',putTime);
  }
})();
