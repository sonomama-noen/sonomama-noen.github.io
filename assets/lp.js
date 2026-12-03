(function(){
  var DAY=864e5;
  document.querySelectorAll('.count[data-deadline]').forEach(function(el){
    var left=new Date(el.dataset.deadline)-Date.now();
    if(left<0){el.textContent='受付終了';return}
    var d=Math.floor(left/DAY);
    el.textContent=d>=1?'締切まであと'+d+'日':'本日締切';
  });
  var f=document.querySelector('.float');
  var targets=document.querySelectorAll('.herotext .btn,#apply .btn,.midcta .btn');
  if(!f||!('IntersectionObserver' in window)){if(f)f.classList.remove('hide');return}
  var vis=new Set();var hero=document.querySelector('header');var heroVis=true;
  var io=new IntersectionObserver(function(es){es.forEach(function(e){
    if(e.target===hero){heroVis=e.isIntersecting}else{e.isIntersecting?vis.add(e.target):vis.delete(e.target)}
  });f.classList.toggle('hide',heroVis||vis.size>0)});
  io.observe(hero);targets.forEach(function(t){io.observe(t)});
})();
