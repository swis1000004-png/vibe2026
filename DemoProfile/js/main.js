document.addEventListener('DOMContentLoaded',function(){
  // nav active link highlight already set by server-side (static), add form handling
  const form = document.getElementById('contactForm');
  if(form){
    form.addEventListener('submit',function(e){
      e.preventDefault();
      const msg = document.getElementById('formMsg');
      msg.textContent = '메시지를 받았습니다. 감사합니다 — (데모용, 실제 전송 없음)';
      msg.style.color = '#1b7f3a';
      form.reset();
    });
  }
});
