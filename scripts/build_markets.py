#!/usr/bin/env python3
r"""Poverty-in-Space Atlas: Markets page figures (markets.html) + interactive map data (markets_map.html).

Source = research repo task12_firms_markets: 52 (res-8 market-cell model) -> 53 (res-7 sums) -> 54 (WFP check)
-> 55 (interactive map data). Score = p_fp_v3: P(an H3 res-8 cell, ~0.74 km2, holds an OSM marketplace) from Google
Open Buildings v3 footprints, LightGBM trained on OSM amenity=marketplace across Africa.

Layers (figures/markets/{full,thumb}/{layer}/{ISO}.png):
  ep     expected market cells per res-7 hexagon (~5 km) = sum of child-cell P, log scale, shared across countries
  rel    expected market cells per 1,000 buildings (hexagons with >= 100 buildings): market-like for its size
  cells  top-1 % res-8 cells within the country (red, size ~ P) over building density (grey),
         OSM marketplaces (black) and WFP price-collection markets (blue rings, never seen by the model)
Writes data/markets.json + assets/markets_manifest.js (window.MARKETS) and copies data/markets_map.json.
Optional argv = restrict to given ISO3 codes (quick test, no manifest).
"""
import os, sys, json, shutil, getpass, time, warnings
import numpy as np, pandas as pd, h3
from PIL import Image
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import LogNorm, to_hex
warnings.filterwarnings("ignore")
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_maps import NAMES, REGION, REG_ORDER, MIN_HEX

U = getpass.getuser().lower()
DROP = {"wangy390": r"D:\Dropbox", "wyf19": r"C:\Users\wyf19\Dropbox"}.get(U, r"C:\Users\wangy390\Dropbox")
EXT = os.environ.get("GB_DRIVE", "E:" if U == "wangy390" else "D:")
RES = os.path.join(DROP, "phd general", "poverty in space")
ATLAS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GB = os.path.join(EXT + os.sep, "Global Spatial Data", "Google Building", "data")
TA = os.path.join(GB, "temp", "market_cells_africa"); WFPD = os.path.join(GB, "raw", "wfp_food_prices")
BND = os.path.join(GB, "raw", "open building v3", "boundaries")
AFR = os.path.join(RES, "output", "figures", "firms_markets", "africa")
FIGD = os.path.join(ATLAS, "figures", "markets"); DATAD = os.path.join(ATLAS, "data")
TOP = 0.01

LAYERS = [
 dict(key="ep", label="Expected market cells", sub="per ~5 km hexagon, log scale", kind="log", cmap="YlOrBr", low="none", high="many"),
 dict(key="rel", label="Market-like for its size", sub="market cells per 1,000 buildings", kind="log", cmap="PuBuGn", low="residential", high="market-like"),
 dict(key="cells", label="Top market cells", sub="top 1% of ~1 km cells + OSM & WFP markets", kind="cat", low="", high=""),
]
CAT = [("#c0392b", "top-1% market cell (model)"), ("#16232e", "OSM marketplace (training label)"), ("#2a7fb8", "WFP market (never seen)"),
       ("#c9d0d4", "buildings (density)")]

def grad(cmap, n=9): return ",".join(to_hex(plt.get_cmap(cmap)(t)) for t in np.linspace(0, 1, n))

_SEG = {}
def bsegs(iso):
    if iso in _SEG: return _SEG[iso]
    p = os.path.join(BND, f"{iso}_ADM0.geojson"); segs = []
    if os.path.exists(p):
        gj = json.load(open(p))
        def add(cc):
            for r in cc:
                a = np.asarray(r)
                if a.ndim == 2 and len(a) > 1: segs.append(a[:, :2])
        for f in gj.get("features", [gj]):
            g = f.get("geometry", f); t = g.get("type"); c = g.get("coordinates")
            if t == "Polygon": add(c)
            elif t == "MultiPolygon":
                for poly in c: add(poly)
    _SEG[iso] = segs; return segs

def frame(a, segs, asp, lw):
    if segs: a.add_collection(LineCollection(segs, colors="#33383d", linewidths=lw, alpha=.85))
    a.set_aspect(asp); a.set_xticks([]); a.set_yticks([])
    for sp in a.spines.values(): sp.set_visible(False)

def logticks(cb, lo, hi):
    t = [v for v in [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100] if lo <= v <= hi]
    cb.set_ticks(t); cb.set_ticklabels([f"{v:g}" for v in t]); cb.minorticks_off()

def main():
    only = set(a.upper() for a in sys.argv[1:])
    t0 = time.time()
    H = pd.read_csv(os.path.join(TA, "hex_market_africa_res7.csv"), usecols=["h3", "iso3", "n_bld_v3", "EP_fp_v3", "osm_cells"])
    H = H[H.n_bld_v3 >= 1].copy()
    ll = np.array([h3.cell_to_latlng(x) for x in H.h3.values]); H["lat"], H["lon"] = ll[:, 0], ll[:, 1]
    H["ep"] = H.EP_fp_v3; H["rel"] = np.where(H.n_bld_v3 >= 100, H.EP_fp_v3 / H.n_bld_v3 * 1e3, np.nan)
    C = pd.read_parquet(os.path.join(TA, "market_cells_africa_res8.parquet"), columns=["iso3", "p_fp_v3", "lat", "lon"])
    C = C[C.groupby("iso3").p_fp_v3.rank(pct=True) >= 1 - TOP]
    O = pd.read_csv(os.path.join(RES, "data", "osm_marketplaces", "osm_marketplaces_africa.csv"), usecols=["iso3", "lon", "lat"])
    W = []
    for iso in sorted(H.iso3.dropna().unique()):
        fp = os.path.join(WFPD, f"wfp_food_prices_{iso.lower()}.csv")
        if os.path.exists(fp):
            d = pd.read_csv(fp, skiprows=[1], usecols=["market", "latitude", "longitude"]).drop_duplicates()
            W.append(d.assign(iso3=iso))
    W = pd.concat(W); W = W[(W.latitude != 0) | (W.longitude != 0)]
    print(f"loaded {len(H):,} hexes, {len(C):,} top cells, {len(O):,} OSM, {len(W):,} WFP ({time.time() - t0:.0f}s)", flush=True)

    S = H[H.n_bld_v3 >= 10]
    scales = {"ep": [0.001, max(0.5, float(np.nanpercentile(S.ep, 99.5)))],
              "rel": [float(np.nanpercentile(S.rel.dropna(), 2)), float(np.nanpercentile(S.rel.dropna(), 99.5))]}
    scales = {k: [float(f"{v[0]:.2g}"), float(f"{v[1]:.2g}")] for k, v in scales.items()}

    # per-country validation numbers
    B = pd.read_csv(os.path.join(AFR, "market_cells_africa_by_country.csv")).query("model == 'fp_v3'").set_index("iso3")
    A7 = pd.read_csv(os.path.join(AFR, "hex_market_africa_res7_auc.csv")).set_index("iso3")
    WF = pd.read_csv(os.path.join(AFR, "wfp_check_africa_by_country.csv")).query("score == 'oof_fp_v3' and R_km == 1").set_index("iso3")
    nn = lambda v: None if v is None or pd.isna(v) else round(float(v), 3)

    isos = [i for i in sorted(H.iso3.dropna().unique()) if (H.iso3 == i).sum() >= MIN_HEX]
    if not only:
        if os.path.exists(FIGD): shutil.rmtree(FIGD, ignore_errors=True)
    for L in LAYERS:
        for k in ("full", "thumb"): os.makedirs(os.path.join(FIGD, k, L["key"]), exist_ok=True)

    countries = []
    for iso in isos:
        s = H[H.iso3 == iso]; c = C[C.iso3 == iso]; o = O[O.iso3 == iso]; w = W[W.iso3 == iso]
        countries.append(dict(iso=iso, name=NAMES.get(iso, iso), region=REGION.get(iso, "Africa"), n=int(len(s)),
                              osm=int(len(o)), wfp=int(len(w)), ep=round(float(s.ep.sum()), 1),
                              auc8=nn(B.auc_loco.get(iso)), auc8_nb=nn(B.auc_n_bld.get(iso)),
                              auc7=nn(A7.auc_EP_oof.get(iso)), auc7_nb=nn(A7.auc_n_bld.get(iso)),
                              wfp1=nn(WF.model_share_top5.get(iso)), wfp1_nb=nn(WF.n_bld_share_top5.get(iso))))
        if only and iso not in only: continue
        asp = 1 / np.cos(np.radians(float(s.lat.mean()))); segs = bsegs(iso)
        ms = 1.6 if len(s) > 80000 else (3.0 if len(s) > 20000 else 6.0)
        name = NAMES.get(iso, iso)
        for L in LAYERS:
            pf = os.path.join(FIGD, "full", L["key"], f"{iso}.png"); pt = os.path.join(FIGD, "thumb", L["key"], f"{iso}.png")
            for kind in ("full", "thumb"):
                big = kind == "full"
                fig, a = plt.subplots(figsize=(6.6, 6.4) if big else (3.2, 3.2))
                m = ms if big else max(ms * 0.5, 1.0)
                if L["kind"] == "log":
                    v = s[L["key"]]; ok = v.notna() & (v > 0)
                    a.scatter(s.lon[~ok], s.lat[~ok], c="#eceff1", s=m, marker="h", linewidths=0, rasterized=True)
                    sc = a.scatter(s.lon[ok], s.lat[ok], c=v[ok], s=m, marker="h", linewidths=0, cmap=L["cmap"],
                                   norm=LogNorm(*scales[L["key"]]), rasterized=True)
                else:
                    d = np.log10(s.n_bld_v3.clip(lower=1))
                    a.scatter(s.lon, s.lat, c=d, s=m, marker="h", linewidths=0, cmap="Greys", vmin=-2, vmax=8, rasterized=True)
                    a.scatter(o.lon, o.lat, s=1.4 if big else 0.6, c=CAT[1][0], linewidths=0, rasterized=True)
                    a.scatter(c.lon, c.lat, s=(1.5 + 30 * c.p_fp_v3) * (1 if big else 0.5), c=CAT[0][0], linewidths=0, alpha=.85, rasterized=True)
                    if len(w): a.scatter(w.longitude, w.latitude, s=14 if big else 6, facecolors="none", edgecolors=CAT[2][0],
                                         linewidths=.8 if big else .5, rasterized=True)
                frame(a, segs, asp, .55 if big else .45)
                if big:
                    if L["kind"] == "log":
                        cb = fig.colorbar(sc, ax=a, shrink=.74, pad=.02); cb.ax.tick_params(labelsize=8.5); cb.outline.set_visible(False)
                        logticks(cb, *scales[L["key"]])
                    fig.suptitle(name, fontweight="bold", fontsize=15, y=0.96); fig.tight_layout(rect=[0, 0, 1, 0.95])
                    fig.savefig(pf, dpi=150, bbox_inches="tight")
                    Image.open(pf).convert("RGB").quantize(256, dither=Image.Dither.NONE).save(pf, optimize=True)   # ~3x smaller
                else:
                    a.axis("off"); fig.savefig(pt, dpi=72, bbox_inches="tight", transparent=True)
                plt.close(fig)
        print(f"  {iso} {name:24s} {len(s):>7,} hexes, {len(c):>5,} top cells ({time.time() - t0:.0f}s)", flush=True)

    if only:
        print("TEST render done"); return
    countries.sort(key=lambda r: (REG_ORDER.index(r["region"]) if r["region"] in REG_ORDER else 9, r["name"]))
    lmeta = []
    for L in LAYERS:
        e = {k: L[k] for k in ("key", "label", "sub", "kind", "low", "high")}
        if L["kind"] == "log": e["scale"] = scales[L["key"]]; e["grad"] = grad(L["cmap"])
        else: e["cats"] = [{"color": col, "label": lab} for col, lab in CAT]
        lmeta.append(e)
    head = json.load(open(os.path.join(AFR, "market_cells_africa.json")))
    wfp = json.load(open(os.path.join(AFR, "wfp_check_africa.json"))); r7 = json.load(open(os.path.join(AFR, "hex_market_africa_res7.json")))
    meta = {"layers": lmeta, "regions": REG_ORDER, "countries": countries,
            "summary": {"osm_marketplaces": head["labels"]["marketplaces"], "osm_cells": head["labels"]["positive_cells_with_v3_buildings"],
                        "cell_auc": head["cv_fp_v3"]["pooled_loco_auc"], "cell_auc_nb": head["cv_fp_v3"]["pooled_n_bld_auc"],
                        "res7_auc": r7["auc_by_country_median"]["auc_EP_oof"], "res7_auc_nb": r7["auc_by_country_median"]["auc_n_bld"],
                        "res7_beats": r7["countries_EP_beats_n_bld"], "wfp_markets": wfp["wfp_markets"],
                        "wfp_top5": wfp["oof_fp_v3_R1"]["model_share_top5"], "wfp_top5_nb": wfp["oof_fp_v3_R1"]["n_bld_share_top5"],
                        "hexes": int(len(H)), "top": TOP}}
    json.dump(meta, open(os.path.join(DATAD, "markets.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(ATLAS, "assets", "markets_manifest.js"), "w", encoding="utf-8").write("window.MARKETS = " + json.dumps(meta, ensure_ascii=False) + ";\n")
    shutil.copyfile(os.path.join(AFR, "market_map_africa_data.json"), os.path.join(DATAD, "markets_map.json"))
    print(f"DONE: {len(countries)} countries ({time.time() - t0:.0f}s)")

if __name__ == "__main__": main()
