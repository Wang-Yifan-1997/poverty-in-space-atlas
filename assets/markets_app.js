/* Poverty in Space — Markets: layer × region selectors over per-country market maps. Data from window.MARKETS. */
(function () {
  "use strict";
  var M = window.MARKETS;
  if (!M) { document.getElementById("grid").innerHTML =
    "<p>Could not load manifest. Run <code>scripts/build_markets.py</code>.</p>"; return; }

  var lBy = {}; M.layers.forEach(function (l) { lBy[l.key] = l; });
  var state = { layer: M.layers[0].key, region: "all", sort: "name" };
  var S = M.summary;
  function fmt(n){ return n.toLocaleString("en-US"); }
  function set(id,v){ var el=document.getElementById(id); if(el) el.textContent=v; }
  function pct(v){ return v==null ? "–" : Math.round(v*100)+"%"; }
  function figPath(kind,c){ return "figures/markets/"+kind+"/"+state.layer+"/"+c.iso+".png"; }

  // ---- hero ----
  set("s-countries", M.countries.length);
  set("s-osm", fmt(S.osm_marketplaces));
  set("s-wfp", fmt(S.wfp_markets));

  // ---- validation table ----
  document.getElementById("val-table").innerHTML =
    "<tr><th>Test</th><th>Model</th><th>Building count</th></tr>"+
    "<tr><td>~1 km cell holds an OSM marketplace (AUC, pooled)</td><td>"+S.cell_auc.toFixed(3)+"</td><td>"+S.cell_auc_nb.toFixed(3)+"</td></tr>"+
    "<tr><td>~5 km hexagon holds an OSM marketplace (AUC, median country)</td><td>"+S.res7_auc.toFixed(3)+"</td><td>"+S.res7_auc_nb.toFixed(3)+"</td></tr>"+
    "<tr><td>WFP markets with a top-5% cell within 1 km ("+fmt(S.wfp_markets)+" markets)</td><td>"+pct(S.wfp_top5)+"</td><td>"+pct(S.wfp_top5_nb)+"</td></tr>"+
    "<tr><td>Countries where the hexagon score beats building count</td><td colspan=\"2\">"+S.res7_beats+"</td></tr>";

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
    ep: "Each ~5 km hexagon shows the number of ~1 km market cells the model expects inside it (sum of P(market)). Log scale, shared across countries. Grey = buildings but essentially no market signal.",
    rel: "Expected market cells per 1,000 buildings, for hexagons with 100+ buildings. High = more market-type buildings than the hexagon's size suggests (often small trading towns). Log scale, shared across countries.",
    cells: "Red: ~1 km cells in the top 1% of P(market) within the country, larger = higher P. Black: OSM marketplaces the model was trained on. Blue rings: WFP price-collection markets, which the model never saw. Grey shading: building density."
  };
  function updateLegend(){
    var l=lBy[state.layer], lg=document.getElementById("legend");
    if (l.kind==="cat"){
      lg.innerHTML = l.cats.map(function(c,i){
        var st = i===2 ? "background:transparent;border:2px solid "+c.color+";border-radius:50%" : "background:"+c.color+(i<2?";border-radius:50%":"");
        return '<span class="swatch" style="'+st+'"></span><span class="legend-cap">'+c.label+'</span>';
      }).join("");
    } else {
      lg.innerHTML =
        '<span class="legend-label">'+l.scale[0]+'</span>'+
        '<span class="legend-bar" style="background:linear-gradient(90deg,'+l.grad+')"></span>'+
        '<span class="legend-label">'+l.scale[1]+'</span>'+
        '<span class="legend-cap">'+l.low+' → '+l.high+' &nbsp;('+l.sub+', shared scale)</span>';
    }
    document.getElementById("layer-note").textContent = NOTES[l.key] || "";
  }

  // ---- grid ----
  var grid = document.getElementById("grid");
  var visible = [];
  function currentList(){
    var l = M.countries.filter(function(c){ return state.region==="all"||c.region===state.region; });
    if (state.sort==="ep") l.sort(function(a,b){ return b.ep-a.ep; });
    else if (state.sort==="n") l.sort(function(a,b){ return b.n-a.n; });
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
        '<div class="card-body"><span class="card-name">'+c.name+'</span><span class="card-meta">'+fmt(c.osm)+' OSM</span></div>';
      card.onclick=function(){ openLightbox(i); };
      grid.appendChild(card);
    });
  }

  // ---- lightbox ----
  var lb=document.getElementById("lightbox"), lbImg=document.getElementById("lb-img"),
      lbCap=document.getElementById("lb-cap"), lbDl=document.getElementById("lb-dl"), lbMap=document.getElementById("lb-map"), idx=0;
  function openLightbox(i){ idx=i; show(); lb.hidden=false; document.body.style.overflow="hidden"; }
  function pair(m,nb,f){ return m==null ? null : f(m)+" vs "+f(nb)+" for building count"; }
  function show(){
    var c=visible[idx], l=lBy[state.layer], full=figPath("full",c);
    lbImg.src=full; lbImg.alt=c.name+" "+l.label;
    var bits=[fmt(c.osm)+" OSM marketplaces", "≈ "+fmt(Math.round(c.ep))+" expected market cells"];
    var a7=pair(c.auc7,c.auc7_nb,function(v){ return v.toFixed(2); }); if(a7) bits.push("5 km AUC "+a7);
    var w=pair(c.wfp1,c.wfp1_nb,pct); if(w) bits.push("WFP within 1 km "+w+" ("+c.wfp+" markets)");
    if (c.iso==="BGD") bits.push("out-of-continent test: never trained on");
    lbCap.innerHTML="<strong>"+c.name+" — "+l.label+"</strong>"+bits.join(" · ");
    lbDl.href=full; lbDl.download="povertyinspace_markets_"+c.iso+"_"+state.layer+".png";
    lbMap.href="markets_map.html#"+c.iso;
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
