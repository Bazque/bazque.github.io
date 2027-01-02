/* Скидка на боксы и распивы. Меняется только здесь: процент и последний день.
   После даты end сайт сам показывает обычные цены и прячет всё с пометкой data-sale.
   Обычная цена лежит в data-p (боксы) и в p2/p5 полки распивов. */
window.SALE=(()=>{
  const pct=10,end='2027-01-31T23:59:59+03:00';
  const on=Date.now()<=Date.parse(end);
  const cut=p=>on&&p?Math.floor(p*(100-pct)/1000)*10:p;
  const fmt=n=>String(n).replace(/\B(?=(\d{3})+(?!\d))/g,'\u00a0')+'\u00a0₽';
  const both=p=>on&&p?fmt(cut(p))+'<s>'+fmt(p)+'</s>':fmt(p);
  const apply=()=>{
    document.querySelectorAll('[data-sale]').forEach(e=>e.hidden=!on);
    document.querySelectorAll('[data-p]').forEach(e=>{const p=+e.dataset.p,pre=e.dataset.pre||'';
      e.innerHTML=pre+(e.hasAttribute('data-one')?fmt(cut(p)):both(p))});
    document.querySelectorAll('[data-msg*="{p}"]').forEach(e=>e.dataset.msg=e.dataset.msg.replace('{p}',fmt(cut(+e.dataset.mp))));
  };
  return{on,pct,cut,fmt,both,apply};
})();
