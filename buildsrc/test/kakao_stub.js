// 시험용 가짜 카카오 지도: 좌표 변환·클릭·도형만 흉내 낸다 (바탕 지도 그림은 없음)
(function(){
function LatLng(a,b){this.a=+a;this.b=+b;} LatLng.prototype={getLat:function(){return this.a},getLng:function(){return this.b}};
function Bounds(){this.s=90;this.w=180;this.n=-90;this.e=-180;}
Bounds.prototype={extend:function(p){this.s=Math.min(this.s,p.a);this.n=Math.max(this.n,p.a);this.w=Math.min(this.w,p.b);this.e=Math.max(this.e,p.b);},
 getSouthWest:function(){return new LatLng(this.s,this.w)},getNorthEast:function(){return new LatLng(this.n,this.e)},contain:function(p){return p.a>=this.s&&p.a<=this.n&&p.b>=this.w&&p.b<=this.e}};
function Map(el,o){this.el=el;this.c=o.center;this.z=o.level||9;this.L={};this.ov=[];el.style.background='repeating-linear-gradient(0deg,#e9eef4 0 1px,transparent 1px 40px),repeating-linear-gradient(90deg,#e9eef4 0 1px,#f4f7fa 1px 40px)';
 this.svg=document.createElementNS('http://www.w3.org/2000/svg','svg');this.svg.setAttribute('style','position:absolute;inset:0;width:100%;height:100%');el.appendChild(this.svg);var me=this;
 el.addEventListener('click',function(e){var r=el.getBoundingClientRect();me._f('click',{latLng:me.inv(e.clientX-r.left,e.clientY-r.top)});});setTimeout(function(){me._f('idle')},0);}
Map.prototype={s:function(){return 0.0000115*Math.pow(2,this.z-3)/ (1)},
 pt:function(p){var w=this.el.clientWidth,h=this.el.clientHeight,k=this.s();return{x:w/2+(p.b-this.c.b)/k,y:h/2-(p.a-this.c.a)/(k*0.8)}},
 inv:function(x,y){var w=this.el.clientWidth,h=this.el.clientHeight,k=this.s();return new LatLng(this.c.a-(y-h/2)*k*0.8,this.c.b+(x-w/2)*k)},
 _f:function(n,a){(this.L[n]||[]).forEach(function(f){f(a)});if(n!=='click')this.draw();},
 getBounds:function(){var b=new Bounds();b.extend(this.inv(0,this.el.clientHeight));b.extend(this.inv(this.el.clientWidth,0));return b},
 getProjection:function(){var m=this;return{containerPointFromCoords:function(p){return m.pt(p)}}},
 setBounds:function(b){this.c=new LatLng((b.s+b.n)/2,(b.w+b.e)/2);for(this.z=1;this.z<14;this.z++){var k=this.s();if((b.e-b.w)/k<this.el.clientWidth*0.9&&(b.n-b.s)/(k*0.8)<this.el.clientHeight*0.9)break;}this._f('bounds_changed');this._f('idle')},
 setLevel:function(z){this.z=z;this._f('bounds_changed')},getLevel:function(){return this.z},setCenter:function(c){this.c=c;this._f('bounds_changed')},getCenter:function(){return this.c},panTo:function(c){this.setCenter(c)},relayout:function(){this.draw()},addControl:function(){},
 draw:function(){var m=this;m.svg.innerHTML='';m.ov.forEach(function(o){if(o.poly){o.o.path.forEach(function(){});var d=o.o.path.map(function(r){return'M'+r.map(function(p){var q=m.pt(p);return q.x.toFixed(1)+' '+q.y.toFixed(1)}).join('L')+'Z'}).join('');var e=document.createElementNS('http://www.w3.org/2000/svg','path');e.setAttribute('d',d);e.setAttribute('fill',o.o.fillColor);e.setAttribute('fill-opacity',o.o.fillOpacity);e.setAttribute('stroke',o.o.strokeColor);e.setAttribute('stroke-width',o.o.strokeWeight);e.onclick=function(ev){(o.L||[]).forEach(function(f){f({latLng:m.inv(ev.offsetX,ev.offsetY)})})};m.svg.appendChild(e);}
  else{var q=m.pt(o.o.position);o.w.style.cssText='position:absolute;transform:translate(-50%,-50%);left:'+q.x+'px;top:'+q.y+'px;z-index:'+(o.o.zIndex||1);}})}};
function Overlay(o){this.o=o;this.w=document.createElement('div');if(typeof o.content==='string')this.w.innerHTML=o.content;else this.w.appendChild(o.content);if(o.map)this.setMap(o.map);}
Overlay.prototype.setMap=function(m){if(this.m){var i=this.m.ov.indexOf(this);if(i>=0)this.m.ov.splice(i,1);this.w.remove();}this.m=m;if(m){m.ov.push(this);m.el.appendChild(this.w);m.draw();}};
function Polygon(o){this.o=o;this.poly=1;if(o.map){o.map.ov.push(this);}}Polygon.prototype.setMap=function(){};
function Circle(o){this.o=o;}Circle.prototype.setMap=function(){};
var P={'청원구청':[36.6582,127.4884],'청주시청':[36.6424,127.489],'충주시청':[36.991,127.9259]};
window.kakao={maps:{load:function(f){setTimeout(f,0)},LatLng:LatLng,LatLngBounds:Bounds,Map:Map,CustomOverlay:Overlay,Polygon:Polygon,Circle:Circle,ZoomControl:function(){},ControlPosition:{RIGHT:1},
 event:{addListener:function(t,n,f){if(t.poly){(t.L=t.L||[]).push(f)}else{(t.L[n]=t.L[n]||[]).push(f)}}},
 services:{Status:{OK:'OK',ZERO_RESULT:'ZERO',ERROR:'ERROR'},SortBy:{DISTANCE:'d'},Geocoder:function(){this.addressSearch=function(q,cb){setTimeout(function(){if(/시 .*[동읍면]$/.test(q))cb([{x:'127.4895',y:'36.6700',address_name:q}],'OK');else cb([],'ZERO')},5)}},
 Places:function(){this.keywordSearch=function(q,cb){setTimeout(function(){var p=P[q];p?cb([{place_name:q,y:''+p[0],x:''+p[1],id:'1',distance:'300',place_url:'#'}],'OK',{hasNextPage:false}):cb([],'ZERO',{hasNextPage:false})},5)};this.categorySearch=function(c,cb){setTimeout(function(){cb([],'ZERO',{hasNextPage:false})},5)}}}}};
})();
