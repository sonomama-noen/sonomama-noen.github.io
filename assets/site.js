// 終わったイベントを一覧から隠す（開始日の翌日から）
document.querySelectorAll('.events').forEach(function(box){
  var left=0;
  box.querySelectorAll('.event').forEach(function(a){
    if(a.dataset.until&&Date.now()>Date.parse(a.dataset.until))a.hidden=true;else left++;
  });
  box.querySelector('.none').hidden=left>0;
});
