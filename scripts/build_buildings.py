#!/usr/bin/env python3
r"""Buildings page: density 2016 and 2023, growth 2018-2023 and 2016-2023 for 119 countries, from the Google Open Buildings 2.5D
hexagon panel (Earth Engine export, poverty in space/new_code/gee_handover; features file and borders from task16_atlas_global).

Per country: figures/buildings/{full,thumb}/{dens16,dens23,growth18,growth16}/{slug}.webp ; data for the page: assets/buildings_manifest.js
Hexagons: H3 resolution 7 (~5 km2). Shown when they hold >= 10 buildings that year (growth: >= 10 in the first year).
Usage: python scripts/build_buildings.py [slug ...]        (with slugs: renders only those, no manifest)"""
import os, sys, json, numpy as np, pandas as pd, geopandas as gpd, h3
from concurrent.futures import ProcessPoolExecutor
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, TwoSlopeNorm, to_hex
from PIL import Image
import io
ATLAS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); PROJ = os.path.join(ATLAS, "..", "poverty in space")
G = os.path.join(PROJ, "data", "atlas_global"); FIG = os.path.join(ATLAS, "figures", "buildings"); MINB = 10
DSC, GSC = (2, 1000), (-50, 0, 100)                                      # buildings per km2 (log); % growth
SHORT = {"Swaziland": "Eswatini", "United Republic of Tanzania": "Tanzania", "Democratic Republic of the Congo": "DR Congo", "Congo": "Congo (Brazzaville)",
         "Lao People's Democratic Republic": "Laos", "Viet Nam": "Vietnam", "Brunei Darussalam": "Brunei", "Turks and Caicos islands": "Turks and Caicos Islands",
         "Netherlands Antilles": "Former Netherlands Antilles", "United States Virgin Islands": "US Virgin Islands", "Falkland Islands (Malvinas)": "Falkland Islands / Malvinas"}
DISP = {"India": ["Jammu and Kashmir", "Arunachal Pradesh", "Aksai Chin"], "Pakistan": ["Jammu and Kashmir"], "Sudan": ["Abyei", "Hala'ib triangle"], "South Sudan": ["Abyei", "Ilemi triangle"],
        "Egypt": ["Hala'ib triangle"], "Kenya": ["Ilemi triangle"], "Ethiopia": ["Ilemi triangle"], "Chad": ["Ma'tan al-Sarra"]}
LAYERS = [dict(key="dens23", label="Building density 2023", sub="buildings per km², log scale", low="sparse", high="dense", scale=DSC, cmap="viridis"),
          dict(key="dens16", label="Building density 2016", sub="buildings per km², log scale", low="sparse", high="dense", scale=DSC, cmap="viridis"),
          dict(key="growth18", label="Growth 2018–2023", sub="% change in buildings", low="fewer", high="more", scale=(-50, 100), cmap="PuOr_r"),
          dict(key="growth16", label="Growth 2016–2023", sub="% change in buildings", low="fewer", high="more", scale=(-50, 100), cmap="PuOr_r")]
# frame: leave far-off islands outside the picture (lon0, lon1)
FRAME = {"Chile": (-76.2, -66.2), "Colombia": (-79.3, -66.6), "Ecuador": (-81.3, -75), "Honduras": (-89.5, -83), "Costa Rica": (-86.1, -82.4), "Venezuela": (-73.5, -59.5), "Mauritius": (57.2, 57.9),
         "Guadeloupe": (-61.9, -60.9), "Seychelles": (55.1, 56.1), "Saint Helena": (-5.9, -5.5), "Netherlands Antilles": (-69.3, -68), "Equatorial Guinea": (8.3, 11.5)}


def save(fig, path, dpi, q):
    b = io.BytesIO(); fig.savefig(b, dpi=dpi, bbox_inches="tight", facecolor="white"); os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.open(b).convert("RGB").save(path, "WEBP", quality=q, method=6)


def country(a):
    name, slug, reg, d, bord, dis = a
    ll = np.array([h3.api.basic_int.cell_to_latlng(int(c)) for c in d.cell]); y, x = ll[:, 0], ll[:, 1]
    on = np.maximum(d.cnt_2016, d.cnt_2023).values >= MINB; big = on if on.sum() >= 20 else np.ones(len(d), bool)
    if name in FRAME: big &= (x > FRAME[name][0]) & (x < FRAME[name][1])
    def rng(v):                                                       # small states: frame 99% of buildings; others: nearly all hexagons
        if len(d) > 2000: return np.quantile(v[big], [.0004, .9996])
        i = np.argsort(v[big]); w = d.cnt_2023.values[big][i].cumsum(); return v[big][i][np.searchsorted(w / w[-1], [.005, .995]).clip(0, len(i) - 1)]
    (x0, x1), (y0, y1) = rng(x), rng(y); asp = 1 / np.cos(np.radians((y0 + y1) / 2))
    pad = max(.03 * max(x1 - x0, (y1 - y0) * asp), .04); x0, x1, y0, y1 = x0 - pad, x1 + pad, y0 - pad, y1 + pad
    dens = {k: (d[f"cnt_{k}"] / d.km2).values for k in (2016, 2023)}; gr, g18 = ((d.cnt_2023 / d[f"cnt_{k}"].clip(lower=1e-6) - 1).values * 100 for k in (2016, 2018))
    L = {"dens23": (d.cnt_2023.values >= MINB, dens[2023]), "dens16": (d.cnt_2016.values >= MINB, dens[2016]), "growth16": (d.cnt_2016.values >= MINB, gr), "growth18": (d.cnt_2018.values >= MINB, g18)}
    W, H = x1 - x0, (y1 - y0) * asp; s = 6.2 / max(W, H)
    for l in LAYERS:
        m, v = L[l["key"]]; norm = LogNorm(*DSC, clip=True) if l["key"][:4] == "dens" else TwoSlopeNorm(0, -50, 100)
        o = np.random.default_rng(0).permutation(np.flatnonzero(m)); vv = np.clip(v[o], l["scale"][0], l["scale"][1])
        for kind, k, dpi, q in (("full", 1.0, 150, 82), ("thumb", .5, 100, 72)):
            fig = plt.figure(figsize=(max(W * s * k, .6), max(H * s * k, .6))); ax = fig.add_axes([0, 0, 1, 1])
            pt = 0.0245 * (s * k * 72)                                    # hexagon width (~2.7 km) in points
            for g in dis: g.plot(ax=ax, facecolor="#eceff1", edgecolor="#7b8a95", lw=.5 * k, ls="--", zorder=0)
            bord.plot(ax=ax, facecolor="#f6f7f8", edgecolor="none", zorder=1)
            ax.scatter(x[o], y[o], c=vv, s=max(pt, .55 * k) ** 2, marker="h", lw=0, cmap=l["cmap"], norm=norm, zorder=2, rasterized=True)
            bord.boundary.plot(ax=ax, color="#33383d", lw=.6 * k, zorder=3)
            ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect(asp); ax.axis("off")
            save(fig, os.path.join(FIG, kind, l["key"], slug + ".webp"), dpi, q); plt.close(fig)
    t16, t23 = float(d.cnt_2016.sum()), float(d.cnt_2023.sum()); b = d.cnt_2016.values >= MINB
    return dict(slug=slug, name=SHORT.get(name, name), region=reg, n=int(on.sum()), b16=round(t16), b23=round(t23), growth16=round((t23 / t16 - 1) * 100, 1), growth18=round((t23 / float(d.cnt_2018.sum()) - 1) * 100, 1),
                shrink=round(float((gr[b] < 0).mean() * 100), 1) if b.any() else None, disputed=name in DISP)


def main():
    R = pd.read_csv(G + "/countries.csv"); B = gpd.read_file(G + "/borders.gpkg").set_index("country"); only = set(sys.argv[1:])
    P = pd.read_parquet(G + "/hex7.parquet", columns=["cell", "country", "cnt_2016", "cnt_2018", "cnt_2023", "km2"]); P = P[P.country.isin(R.country) & (P[["cnt_2016", "cnt_2023"]].max(axis=1) >= 1)]
    gp = dict(list(P.groupby("country")))
    jobs = [(r.country, r.file, r.region, gp[r.country], B.loc[[r.country]].geometry, [B.loc[[z]].geometry for z in DISP.get(r.country, [])]) for r in R.itertuples() if not only or r.file in only]
    jobs.sort(key=lambda j: -len(j[3]))
    with ProcessPoolExecutor(4) as ex: C = list(ex.map(country, jobs))
    print(len(C), "countries rendered")
    if only: print(C); return
    for l in LAYERS:
        cm = plt.get_cmap(l.pop("cmap")); f = (lambda t: t) if l["key"][:4] == "dens" else TwoSlopeNorm(0, -50, 100)      # growth: colours are centred on 0
        l["grad"] = ",".join(to_hex(cm(float(f(t)))) for t in (np.linspace(0, 1, 11) if l["key"][:4] == "dens" else np.linspace(-50, 100, 13)))
    M = dict(layers=LAYERS, regions=["Africa", "Asia", "Latin America"], countries=sorted(C, key=lambda c: c["name"]), min_buildings=MINB)
    open(os.path.join(ATLAS, "assets", "buildings_manifest.js"), "w", encoding="utf-8").write("window.BUILDINGS = " + json.dumps(M, ensure_ascii=False) + ";" + chr(10))
    pd.DataFrame(C).to_csv(G + "/buildings_page.csv", index=False)


if __name__ == "__main__": main()
