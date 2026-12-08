/* StartSail: Yandex Metrica, analytics only after consent. */
(function(){
  'use strict';
  const id=114961063,key='startsail-metrika-consent-v1';
  let started=false,panel=null,choice=null;
  try{const v=JSON.parse(localStorage.getItem(key)||'null');if(v&&v.expires>Date.now()&&['yes','no'].includes(v.value))choice=v.value;}catch(e){}
  function goal(name){if(choice==='yes'&&started&&typeof window.ym==='function'){try{window.ym(id,'reachGoal',name);}catch(e){}}}
  function start(){
    if(started||choice!=='yes')return;
    started=true;
    window.ym=window.ym||function(){(window.ym.a=window.ym.a||[]).push(arguments);};
    window.ym.l=Date.now();
    const script=document.createElement('script');
    script.async=true;script.src='https://mc.yandex.ru/metrika/tag.js?id='+id;
    window.ym(id,'init',{ssr:true,clickmap:true,accurateTrackBounce:true,trackLinks:true,webvisor:false,referrer:document.referrer,url:location.href});
    document.head.appendChild(script);
    const path=location.pathname.replace(/\/$/,'');
    if(path==='/events.html'||path==='/events')goal('calendar_view');
    if(path==='/iyt.html'||path==='/iyt')goal('course_interest');
  }
  function save(value){
    const wasStarted=started;choice=value;
    try{localStorage.setItem(key,JSON.stringify({value,expires:Date.now()+180*86400000}));}catch(e){}
    if(panel){panel.remove();panel=null;}
    if(value==='yes'){start();return;}
    if(wasStarted){
      for(const part of document.cookie.split(';')){
        const name=part.split('=')[0].trim();
        if(!name.startsWith('_ym'))continue;
        for(const domain of ['',location.hostname,'.startsail.ru'])document.cookie=name+'=; Max-Age=0; Path=/'+(domain?'; Domain='+domain:'')+'; SameSite=Lax';
      }
      location.reload();
    }
  }
  function button(label,action){
    const b=document.createElement('button');b.type='button';b.textContent=label;
    b.style.cssText='font:inherit;cursor:pointer;border:1px solid #8f2726;border-radius:8px;background:white;color:#8f2726;padding:8px 12px;flex:1 1 auto;';
    b.addEventListener('click',action);return b;
  }
  function show(){
    if(panel)return;
    panel=document.createElement('aside');panel.setAttribute('role','region');panel.setAttribute('aria-label','Настройки аналитики');
    panel.style.cssText='position:fixed;bottom:16px;right:16px;width:calc(100% - 32px);max-width:420px;box-sizing:border-box;z-index:10000;background:#fff;color:#20282b;padding:16px;border:1px solid #b6b6b6;border-radius:12px;box-shadow:0 4px 24px #0003;line-height:1.45;';
    const heading=document.createElement('strong');heading.textContent='Аналитические файлы cookie';
    const p=document.createElement('p');p.style.cssText='font-size:14px;margin:8px 0 12px;';
    p.textContent='Мы используем Яндекс Метрику для статистики посещений и улучшения сайта. Аналитика включается только с вашего согласия. Вы можете изменить выбор в любое время.';
    const actions=document.createElement('div');actions.style.cssText='display:flex;gap:8px;flex-wrap:wrap;';
    actions.append(button('Разрешить аналитику',()=>save('yes')),button('Отклонить',()=>save('no')));
    if(choice)actions.append(button('Закрыть',()=>{panel.remove();panel=null;}));
    panel.append(heading,p,actions);document.body.append(panel);
  }
  function init(){
    const settings=document.createElement('button');settings.type='button';settings.textContent='Настройки аналитики';
    settings.style.cssText='font:inherit;font-size:12px;background:none;border:0;color:inherit;text-decoration:underline;cursor:pointer;display:block;margin:8px auto;padding:6px;';
    settings.addEventListener('click',show);(document.querySelector('footer')||document.body).append(settings);
    document.addEventListener('click',function(e){
      if(e.defaultPrevented)return;
      const a=e.target instanceof Element?e.target.closest('a[href]'):null;
      if(!a)return;
      const href=(a.getAttribute('href')||'').trim();
      if(/^mailto:/i.test(href)){
        goal('email_click');
        if(a.textContent.trim()==='Записаться')goal('booking_click');
        return;
      }
      if(/^tel:/i.test(href)){goal('phone_click');return;}
      let url;try{url=new URL(href,location.href);}catch(e){return;}
      if(['http:','https:'].includes(url.protocol)&&['t.me','telegram.me','www.t.me'].includes(url.hostname.toLowerCase()))goal('telegram_click');
    });
    if(choice==='yes')start();else if(!choice)show();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();
