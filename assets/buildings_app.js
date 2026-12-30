/* Poverty in Space — Buildings: layer × region selectors over per-country density and growth maps. Data from window.BUILDINGS. */
(function () {
  "use strict";
  var M = window.BUILDINGS;
  if (!M) { document.getElementById("grid").innerHTML =
    "<p>Could not load manifest. Run <code>scripts/build_buildings.py</code>.</p>"; return; }

  var lBy = {}; M.layers.forEach(function (l) { lBy[l.key] = l; });
  var state = { layer: M.layers[0].key, region: "all", sort: "name" };
    function fmt(n){ return n.toLocaleString("en-US"); }
  function set(id,v){ var el=document.getElementById(id); if(el) el.textContent=v; }
  function pct(v){ return v==null ? "–" : Math.round(v*100)+"%"; }
  function figPath(kind,c){ return "figures/buildings/"+kind+"/"+state.layer+"/"+c.slug+".webp"; }

  function sum(k){ return M.countries.reduce(function(s,c){ return s+c[k]; },0); }
  function mil(v){ return v>=1e9 ? (v/1e9).toFixed(2)+" billion" : v>=1e6 ? (v/1e6).toFixed(1)+" million" : fmt(Math.round(v/100)*100); }
  function sgn(v){ return (v>0?"+":"")+v.toFixed(0)+"%"; }

  // ---- hero ----
  set("s-countries", M.countries.length); set("t-countries", M.countries.length);
  set("s-b23", mil(sum("b23")));
  set("s-n", (sum("n")/1e6).toFixed(1)+" million");

  // ---- layer tabs ----
  var tabs = document.getElementById("layer-tabs");
  M.layers.forEach(function(l){
    var b=document.createElement("button"); b.setAttribute("role","tab");
    b.innerHTML = l.label + "<small>" + l.sub + "</small>";
    b.className = l.key===state.layer ? "active" : ""; b._key=l.key;
    b.onclick=function(){ state.layer=l.key; syncTabs(); updateLegend(); render(); };
    tabs.appendChild(b);
  });
  function syncTabs(){ [].forEach.call(tabs.children,function(b){ b.className = b._key===state.layer ? "active":""; }); }

  // ---- region filter + sort ----
  var present = M.regions.filter(function(r){ return M.countries.some(function(c){ return c.region===r; }); });
  var rf = document.getElementById("region-filter");
  [["all","All regions"]].concat(present.map(function(r){ return [r,r]; })).forEach(function(p){
    var b=document.createElement("button"); b.textContent=p[1];
    b.className = p[0]===state.region ? "active":"";
    b.onclick=function(){ state.region=p[0]; syncSeg(rf,b); render(); };
    rf.appendChild(b);
  });
  var sb = document.getElementById("sort-by");
  [].forEach.call(sb.children,function(b){ b.onclick=function(){ state.sort=b.getAttribute("data-sort"); syncSeg(sb,b); render(); }; });
  function syncSeg(g,a){ [].forEach.call(g.children,function(b){ b.classList.toggle("active",b===a); }); }

  // ---- legend ----
  var NOTES = {
    dens23: "Buildings per square kilometre in 2023. The scale is logarithmic, so each step up is a multiple, not an addition.",
    dens16: "Buildings per square kilometre in 2016, on the same scale as 2023.",
    growth18: "Change in the number of buildings. Orange: more buildings in 2023 than in 2018. Purple: fewer.",
    growth16: "Change in the number of buildings since 2016. Use with care: the 2016 detections show stripes along satellite tracks, so the 2018–2023 map is more reliable."
  };
  function lab(l,i){ var v=l.scale[i]; return l.key.indexOf("growth")===0 ? (i?"+"+v+"% or more":"−"+Math.abs(v)+"% or less") : (i?fmt(v)+"+":v+" or fewer"); }
  function updateLegend(){
    var l=lBy[state.layer], lg=document.getElementById("legend");
    if (l.kind==="cat"){
      lg.innerHTML = l.cats.map(function(c,i){
        var st = i===2 ? "background:transparent;border:2px solid "+c.color+";border-radius:50%" : "background:"+c.color+(i<2?";border-radius:50%":"");
        return '<span class="swatch" style="'+st+'"></span><span class="legend-cap">'+c.label+'</span>';
      }).join("");
    } else {
      lg.innerHTML =
        '<span class="legend-label">'+lab(l,0)+'</span>'+
        '<span class="legend-bar" style="background:linear-gradient(90deg,'+l.grad+')"></span>'+
        '<span class="legend-label">'+lab(l,1)+'</span>'+
        '<span class="legend-cap">'+l.low+' → '+l.high+' &nbsp;('+l.sub+')</span>';
    }
    document.getElementById("layer-note").textContent = NOTES[l.key] || "";
  }

  // ---- grid ----
  var grid = document.getElementById("grid");
  var visible = [];
  function currentList(){
    var l = M.countries.filter(function(c){ return state.region==="all"||c.region===state.region; });
    if (state.sort!=="name") l.sort(function(a,b){ return b[state.sort]-a[state.sort]; });
    else l.sort(function(a,b){ return a.name.localeCompare(b.name); });
    return l;
  }
  function render(){
    visible = currentList();
    grid.innerHTML = "";
    if (!visible.length){ grid.innerHTML='<p class="empty">No countries at this selection.</p>'; return; }
    var l=lBy[state.layer];
    visible.forEach(function(c,i){
      var card=document.createElement("div"); card.className="card";
      card.innerHTML =
        '<div class="card-img"><img loading="lazy" alt="'+c.name+' '+l.label+'" src="'+figPath("thumb",c)+'"></div>'+
        '<div class="card-body"><span class="card-name">'+c.name+'</span></div>';
      card.onclick=function(){ openLightbox(i); };
      grid.appendChild(card);
    });
  }

  // ---- lightbox ----
  var lb=document.getElementById("lightbox"), lbImg=document.getElementById("lb-img"),
      lbCap=document.getElementById("lb-cap"), lbDl=document.getElementById("lb-dl"), idx=0;
  function openLightbox(i){ idx=i; show(); lb.hidden=false; document.body.style.overflow="hidden"; }
  function show(){
    var c=visible[idx], l=lBy[state.layer], full=figPath("full",c);
    lbImg.src=full; lbImg.alt=c.name+" "+l.label;
    var bits=[mil(c.b16)+" buildings in 2016", mil(c.b23)+" in 2023", sgn(c.growth18)+" since 2018"];
    if (c.disputed) bits.push("grey dashed areas are disputed and not counted");
    lbCap.innerHTML="<strong>"+c.name+" — "+l.label+"</strong>"+bits.join(" · ");
    lbDl.href=full; lbDl.download="povertyinspace_buildings_"+c.slug+"_"+state.layer+".webp";
  }
  function step(d){ idx=(idx+d+visible.length)%visible.length; show(); }
  function close(){ lb.hidden=true; document.body.style.overflow=""; }
  document.getElementById("lb-close").onclick=close;
  document.getElementById("lb-prev").onclick=function(e){ e.stopPropagation(); step(-1); };
  document.getElementById("lb-next").onclick=function(e){ e.stopPropagation(); step(1); };
  lb.onclick=function(e){ if(e.target===lb) close(); };
  document.addEventListener("keydown",function(e){
    if(lb.hidden) return;
    if(e.key==="Escape") close(); else if(e.key==="ArrowLeft") step(-1); else if(e.key==="ArrowRight") step(1);
  });

  updateLegend(); render();
})();
