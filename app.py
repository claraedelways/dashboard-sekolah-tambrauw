# streamlit run app.py
"""Dashboard Perencanaan Lokasi Sekolah (Location-Allocation p-Median) - Kab. Tambrauw"""
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pyogrio import list_layers, read_dataframe
from streamlit_folium import st_folium

D = Path(".")
FILE_DISTRIK = D / "distrik_tambrauw_reproject.gpkg"
FILES = {  # hasil ekspor LA terbaru (layer fasilitas_per_skenario + garis_alokasi)
    "SD": (D / "LA_SD.gpkg", D / "LA_SD.gpkg"),
    "SMP": (D / "LA_SMP.gpkg", D / "LA_SMP.gpkg"),
}
HASIL_CSV = {"SD": D / "hasil_SD.csv", "SMP": D / "hasil_SMP.csv"}  
LAYER = {"SD": {"garis": "garis_alokasi", "fas": "fasilitas_per_skenario"},
         "SMP": {"garis": "garis_alokasi", "fas": "fasilitas_per_skenario"}}

C_DIST_POLY, C_DIST, C_P, C_TYPE, C_NAMA = "WADMKC", "DISTRIK", "P_BARU", "FAC_TYPE", "Nama_Satuan_Pendidikan"
C_SISWA, C_GURU = "Total_Siswa", "Jumlah_Guru"

T413 = {"SD": {0: 4211, 2: 3764, 4: 3388, 6: 3075, 8: 2894, 10: 2845},
        "SMP": {0: 8178, 2: 6454, 4: 5385, 6: 4486, 8: 3778, 10: 3181, 12: 2639, 14: 2226, 16: 2083}}

# Hasil K-Means Cluster 2 = prioritas
KMEANS = {
 "SD": {1: "Abun,Amberbaken,Kasi,Kebar Selatan,Kebar Timur,Kwesefo,Miyah,Miyah Selatan,Moraid,Senopi,Tobouw",
        2: "Amberbaken Barat,Ases,Bamusbama,Ireres,Kebar,Kwoor,Manekar,Mawabuan,Mpur,Selemkai,Syujak,Tinggouw,Wilhem Roumbouts,Yembun",
        3: "Bikar,Fef,Mubrani,Sausapor"},
 "SMP": {1: "Abun,Amberbaken,Ases,Bamusbama,Bikar,Fef,Kwoor,Moraid,Mpur,Tinggouw,Tobouw",
         2: "Amberbaken Barat,Ireres,Kasi,Kebar,Kebar Selatan,Kebar Timur,Kwesefo,Mawabuan,Miyah,Miyah Selatan,Mubrani,Selemkai,Senopi,Syujak,Wilhem Roumbouts,Yembun",
         3: "Manekar,Sausapor"}}
JARAK_KLUSTER = {"SD": {1: 5.818, 2: 7.457, 3: 2.088}, "SMP": {1: 8.456, 2: 16.765, 3: 3.866}} 
# rata-rata sekolah, guru, murid, estimasi penduduk usia sekolah per distrik
PROFIL = {"SD": {1: (3, 18, 147, 77), 2: (1, 4, 38, 60), 3: (5, 44, 390, 274)},
          "SMP": {1: (1, 9, 71, 45), 2: (0, 0, 0, 33), 3: (3, 31, 324, 175)}}
CL_NAMA = {2: "Prioritas", 1: "Menengah", 3: "Baik"}
CL_WARNA = {1: "#f59e0b", 2: "#e5735f", 3: "#22a06b"}

TEMA = {"SD": dict(acc="#0f766e", pin="darkblue", garis="#0b5cad"),
        "SMP": dict(acc="#6d28d9", pin="darkpurple", garis="#7e22ce")}
TEMA["SD"].update(dark="#0b4f4a", soft="#e6f4f1", ikon="🏫")
TEMA["SMP"].update(dark="#4c1d95", soft="#f1ebfd", ikon="🎓")
C_EXIST = "#64748b"


def lab(x): 
    return "Eksisting" if x == 0 else f"+{x} sekolah"


def lab2(x):
    return "Eksisting" if x == 0 else f"+{x}"

st.set_page_config(page_title="Perencanaan Lokasi Sekolah", layout="wide")


@st.cache_data(show_spinner="Memuat data...")
def load(path, layer=None, epsg=4326):
    g = gpd.read_file(path, layer=layer) if layer else gpd.read_file(path)
    return g.to_crs(epsg) if g.crs is not None and g.crs.to_epsg() != epsg else g


@st.cache_data(show_spinner="Memuat data...")
def load_jenjang(j):
    la, fs = FILES[j]
    out = {"garis": load(str(la), LAYER[j]["garis"]), "garis_utm": load(str(la), LAYER[j]["garis"], 32753), "fas": load(str(fs), LAYER[j]["fas"]),
           "fas_utm": load(str(fs), LAYER[j]["fas"], 32753)}
    return out


try:
    distrik = load(str(FILE_DISTRIK))
except Exception as e:  # noqa: BLE001
    st.error(f"Gagal memuat data: {e}")
    st.stop()


def sekolah_p(fas, p):
    """Sekolah eksisting + sekolah baru terpilih pada skenario P (P=0: hanya eksisting)."""
    ek = fas[(fas[C_TYPE] == "Eksisting") & (fas[C_P] == fas[C_P].min())]
    baru = fas[(fas[C_TYPE] == "Kandidat") & (fas[C_P] == p)] if p > 0 else fas.iloc[0:0]
    return ek, baru



# sidebar / kontrol panel
st.sidebar.title("Kontrol dan Analisis")
j = st.sidebar.radio("Halaman (jenjang)", ["SD", "SMP"], format_func=lambda x: {
    "SD": "Sekolah Dasar (SD)", "SMP": "Sekolah Menengah Pertama (SMP)"}[x])
tema = TEMA[j]
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@500;600;700&family=Inter:wght@400;500;600&display=swap');

html {font-size:17px}

html,body,.stApp,[class*="css"] {
    font-family:'Inter',sans-serif;
    color:#1f2937;
}

.stApp {
    background:linear-gradient(180deg,SOFT 0,#f6f8fb 360px);
    --primary-color:ACC;
}

#MainMenu,footer {visibility:hidden}

header[data-testid="stHeader"] {
    background:transparent;
}

.block-container {
    padding-top:1.2rem;
    max-width:1600px;
    padding-left:2.5rem;
    padding-right:2.5rem;
}

/* SIDEBAR */
section[data-testid="stSidebar"] {
    background:SOFT !important;
    border-right:1px solid #e5e7eb;
}

section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 {
    border:0;
    padding:0;
    font-size:1.15rem;
    color:DARK !important;
}

section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
    color:#1f2937 !important;
    opacity:1 !important;
}

/* JUDUL */
h1,h2,h3 {
    font-family:'Poppins',sans-serif;
    color:DARK;
    letter-spacing:-.2px;
}

.block-container h2,
.block-container h3 {
    border-left:6px solid ACC;
    padding-left:.7rem;
    margin-top:.8rem;
    margin-bottom:.3rem;
}

.block-container h2 {
    font-size:1.5rem;
    line-height:1.3;
}

.block-container h3 {
    font-size:1.25rem;
}

/* HERO */
.hero {
    background:linear-gradient(120deg,DARK 0%,ACC 70%,#ffffff22 140%);
    border-radius:18px;
    padding:26px 32px;
    color:#fff;
    box-shadow:0 10px 28px -10px ACC;
    margin-bottom:1.1rem;
    position:relative;
    overflow:hidden;
}

.hero:after {
    content:"";
    position:absolute;
    right:-60px;
    top:-60px;
    width:260px;
    height:260px;
    border-radius:50%;
    background:radial-gradient(circle,#ffffff30,#ffffff00 70%);
}

.hero .chips span {
    display:inline-block;
    background:#ffffff26;
    border:1px solid #ffffff55;
    border-radius:999px;
    padding:3px 13px;
    margin:0 8px 8px 0;
    font-size:.8rem;
    font-weight:600;
    letter-spacing:.4px;
    color:#fff;
}

.hero .judul {
    font-family:'Poppins',sans-serif;
    font-weight:700;
    font-size:2rem;
    line-height:1.2;
    color:#fff;
    margin:2px 0 6px;
}

.hero .sub {
    font-size:1rem;
    color:#ffffffe6;
    max-width:820px;
}

/* METRIC CARDS */
div[data-testid="stMetric"] {
    background:#fff;
    border:1px solid #e5e7eb;
    border-top:5px solid ACC;
    border-radius:14px;
    padding:12px 16px;
    box-shadow:0 4px 14px -8px #0f172a55;
    transition:transform .15s;
}

div[data-testid="stMetric"]:hover {
    transform:translateY(-3px);
}

div[data-testid="stMetricLabel"],
div[data-testid="stMetricLabel"] p {
    font-size:.95rem;
    color:#475569 !important;
    font-weight:600;
    opacity:1 !important;
}

div[data-testid="stMetricValue"],
div[data-testid="stMetricValue"] div {
    font-family:'Poppins',sans-serif;
    font-weight:700;
    font-size:1.5rem;
    color:DARK !important;
    opacity:1 !important;
    overflow:visible;
    text-overflow:clip;
    white-space:normal;
}

div[data-testid="stMetricDelta"],
div[data-testid="stMetricDelta"] p {
    opacity:1 !important;
}

/* FORM DAN TOMBOL */
div[data-testid="stForm"] {
    background:#fff;
    border:1px solid #e5e7eb;
    border-radius:14px;
}

div[data-testid="stFormSubmitButton"] button,
button[kind="secondaryFormSubmit"] {
    background:ACC !important;
    color:#fff !important;
    border:0 !important;
    border-radius:10px;
    font-weight:700;
    padding:.5rem 1rem;
    opacity:1 !important;
}

div[data-testid="stFormSubmitButton"] button p,
div[data-testid="stFormSubmitButton"] button span,
button[kind="secondaryFormSubmit"] p {
    color:#fff !important;
}

div[data-testid="stFormSubmitButton"] button:hover,
button[kind="secondaryFormSubmit"]:hover {
    background:DARK !important;
    color:#fff !important;
}

/* SLIDER */
section[data-testid="stSidebar"] [data-testid="stSlider"] {
    color:DARK !important;
}

section[data-testid="stSidebar"] [data-testid="stSlider"] [role="slider"] {
    background-color:ACC !important;
    border-color:ACC !important;
}

/* RADIO DAN TOGGLE */
section[data-testid="stSidebar"] [data-testid="stRadio"],
section[data-testid="stSidebar"] [data-testid="stToggle"] {
    color:#1f2937 !important;
}

/* PLOT DAN TABEL */
div[data-testid="stPlotlyChart"],
div[data-testid="stDataFrame"] {
    background:#fff;
    border:1px solid #e5e7eb;
    border-radius:14px;
    padding:8px;
    box-shadow:0 4px 14px -10px #0f172a66;
}

iframe {
    border-radius:14px;
    border:1px solid #d7dde5;
    box-shadow:0 6px 18px -10px #0f172a88;
}

/* EXPANDER */
div[data-testid="stExpander"] {
    background:#fff;
    border:1px solid #e5e7eb;
    border-radius:12px;
}

/* ALERT DAN INFO */
div[data-testid="stAlert"] {
    background:SOFT !important;
    border:1px solid ACC !important;
    border-radius:12px !important;
    color:DARK !important;
}

div[data-testid="stAlert"] p,
div[data-testid="stAlert"] span,
div[data-testid="stAlert"] div {
    color:DARK !important;
    opacity:1 !important;
}

/* TEKS HALAMAN UTAMA */
.block-container p,
.block-container label,
.block-container [data-testid="stCaptionContainer"],
.stCaption {
    font-size:.95rem;
    color:#334155;
    opacity:1;
}

/* MAP */
iframe {
    border-radius:14px;
}

/* RESPONSIVE */
@media(max-width:768px) {
    .block-container {
        padding-left:1rem;
        padding-right:1rem;
    }

    .hero {
        padding:20px;
    }

    .hero .judul {
        font-size:1.5rem;
    }
}
</style>"""
st.markdown(CSS.replace("ACC", tema["acc"]).replace("DARK", tema["dark"]).replace("SOFT", tema["soft"]),
            unsafe_allow_html=True)

try:
    d = load_jenjang(j)
except Exception as e:  
    st.error(f"Gagal memuat data {j}: {e}")
    st.stop()

p_opts = [0] + sorted(d["fas"][C_P].dropna().astype(int).unique().tolist())
with st.sidebar.form(f"f_{j}"):
    p = st.select_slider("Jumlah Sekolah Baru", options=p_opts, value=0, key=f"p_{j}",
                         format_func=lab, help="Eksisting = kondisi saat ini tanpa sekolah baru. "
                         "Dalam model p-Median, jumlah sekolah baru ini disebut P.")
    R = st.select_slider("Buffer (km)", options=[1, 3, 5, 10], value=3, key=f"r_{j}",
                         help="Hanya mengatur besar lingkaran jika opsi 'Radius layanan sekolah (Buffer)' dinyalakan.")
    st.form_submit_button("Terapkan Skenario", use_container_width=True)
st.sidebar.subheader("Tampilan Peta")
t_klus = st.sidebar.toggle("Warna Kluster K-Means", True, key=f"k_{j}")
t_lab = st.sidebar.toggle("Label Nama Distrik", False, key=f"l_{j}")
t_rad = st.sidebar.toggle("Radius layanan sekolah (Buffer)", False, key=f"c_{j}")
t_gar = st.sidebar.toggle("Garis alokasi", False, key=f"g_{j}")
t_tanpa = st.sidebar.toggle("Tandai distrik tanpa sekolah", False, key=f"t_{j}")

st.sidebar.caption("Model p-Median • Jarak Euclidean (UTM 53S)")

ek, baru = sekolah_p(d["fas"], p)
# urutan prioritas pembangunan merupakan urutan masuknya lokasi pada skenario P bertahap
_masuk = d["fas"][d["fas"][C_TYPE] == "Kandidat"].groupby("FAC_ID")[C_P].min()
baru = baru.assign(_u=baru["FAC_ID"].map(_masuk)).sort_values("_u").reset_index(drop=True)
_e0 = d["fas"][(d["fas"][C_TYPE] == "Eksisting") & (d["fas"][C_P] == d["fas"][C_P].min())]
_ada = set(gpd.sjoin(_e0, distrik[[C_DIST_POLY, "geometry"]], how="inner", predicate="within")[C_DIST_POLY])
tanpa = sorted(set(distrik[C_DIST_POLY].str.strip()) - {x.strip() for x in _ada})  # distrik tanpa sekolah eksisting
try:
    h = pd.read_csv(HASIL_CSV[j])
    t = {int(a): float(b) for a, b in zip(h["P"], h["Rata2_Jarak_Berbobot_m"])}
except Exception: 
    t = T413[j]  # 
d0, dp = t[0], t.get(p)

st.markdown(f"<div class='hero'><div class='chips'><span>{tema['ikon']} JENJANG {j}</span><span>KABUPATEN TAMBRAUW</span>"
            f"<span>p-MEDIAN</span><span>K-MEANS</span></div><div class='judul'>Perencanaan Lokasi Sekolah {j}</div>"
            f"<div class='sub'>Dashboard hasil Location-Allocation untuk meningkatkan keterjangkauan layanan pendidikan "
            f"antar distrik.</div></div>", unsafe_allow_html=True)

k1, k2, k3 = st.columns(3)
k1.metric(f"1. Total Sekolah {j}", f"{len(ek)} → {len(ek) + len(baru)}", f"+{len(baru)} sekolah baru")
if dp:
    k2.metric("2. Rata-rata Jarak ke Sekolah", f"{d0 / 1000:.2f} km → {dp / 1000:.2f} km".replace(".", ","))
    k3.metric("3. Jarak Berkurang", f"{(d0 - dp) / d0 * 100:.1f}%".replace(".", ","),
              f"-{d0 - dp:,.0f} m dari eksisting".replace(",", "."), delta_color="inverse")

# Peta Interaktif
st.subheader("Peta Interaktif: Lokasi Sekolah Eksisting dan Rekomendasi")
lookup = {nm.strip(): c for c, v in KMEANS[j].items() for nm in v.split(",")}


def gaya(f):
    c = lookup.get(str(f["properties"][C_DIST_POLY]).strip())
    _k = t_tanpa and str(f["properties"][C_DIST_POLY]).strip() in tanpa
    return {"fillColor": CL_WARNA.get(c, "#cbd5e1") if t_klus else "#e2e8f0",
            "color": "#b91c1c" if _k else "#475569", "weight": 3 if _k else 1,
            "dashArray": "6" if _k else "", "fillOpacity": 0.65}


pusat = distrik.geometry.union_all().centroid
m = folium.Map(location=[pusat.y, pusat.x], zoom_start=9, tiles="OpenStreetMap")
folium.GeoJson(distrik[[C_DIST_POLY, "geometry"]], style_function=gaya,
               tooltip=folium.GeoJsonTooltip([C_DIST_POLY], ["Distrik:"])).add_to(m)
if t_lab:
    for _, r in distrik.iterrows():
        q = r.geometry.representative_point()
        folium.Marker([q.y, q.x], icon=folium.DivIcon(html=f"<div style='font-size:10px;font-weight:600;"
                      f"white-space:nowrap;transform:translate(-50%,-50%)'>{r[C_DIST_POLY]}</div>")).add_to(m)
if t_gar:
    g = d["garis"]
    for _, r in g[g[C_P] == (p if p > 0 else g[C_P].min())].iterrows():
        folium.GeoJson(r.geometry, style_function=lambda _: {"color": tema["garis"], "weight": 1.2,
                                                             "opacity": .6}).add_to(m)
for _, r in ek.iterrows():
    if t_rad:
        folium.Circle([r.geometry.y, r.geometry.x], radius=R * 1000, color=C_EXIST, weight=1,
                      fill=True, fill_opacity=.05).add_to(m)
    folium.CircleMarker([r.geometry.y, r.geometry.x], radius=5, color="#fff", weight=1, fill=True,
                        fill_color=C_EXIST, fill_opacity=1, tooltip=str(r[C_NAMA]),
                        popup=f"<b>{r[C_NAMA]}</b><br>Siswa: {r[C_SISWA]:.0f} | Guru: {r[C_GURU]:.0f}").add_to(m)
for _k, (_, r) in enumerate(baru.iterrows(), start=1):
    if t_rad:
        folium.Circle([r.geometry.y, r.geometry.x], radius=R * 1000, color=tema["garis"], weight=1.5,
                      fill=True, fill_opacity=.12).add_to(m)
    folium.Marker([r.geometry.y, r.geometry.x], icon=folium.Icon(color=tema["pin"], icon="graduation-cap",
                  prefix="fa"), tooltip=f"Prioritas ke-{_k}: sekolah {j} baru di {r[C_DIST]}").add_to(m)

leg = "".join(f"<div><span style='color:{CL_WARNA[c]}'>■</span> Kluster {c} ({CL_NAMA[c]})</div>"
              for c in (2, 1, 3)) if t_klus else ""
if t_tanpa:
    leg += "<div><span style='color:#b91c1c'>▭</span> Distrik tanpa sekolah</div>"
m.get_root().html.add_child(folium.Element(
    f"<div style='position:fixed;bottom:25px;left:15px;z-index:9999;background:#fff;padding:8px 12px;"
    f"border:1px solid #ccc;border-radius:6px;font-size:14px;color:#1f2937'><b>Keterangan Peta</b>"
    f"<div><span style='color:{C_EXIST}'>●</span> Sekolah Eksisting ({len(ek)})</div>"
    f"<div><span style='color:{tema['garis']}'>📍</span> Sekolah Baru ({len(baru)})</div>{leg}</div>"))
st_folium(m, height=520, use_container_width=True, returned_objects=[])

st.subheader(f"Profil Kluster K-Means ({j})")
cols = st.columns(3)
for col, c in zip(cols, (2, 1, 3)):
    n = len(KMEANS[j][c].split(","))
    sek, guru, murid, est = PROFIL[j][c]
    jk = f"{JARAK_KLUSTER[j][c]:.3f}".replace(".", ",")
    lencana = ("<span style='background:#b91c1c;color:#fff;border-radius:999px;padding:1px 10px;font-size:.75rem;"
               "margin-left:6px'>Wilayah Prioritas</span>") if c == 2 else ""
    col.markdown(f"<div style='background:#fff;border:1px solid #e3e3e3;border-left:6px solid {CL_WARNA[c]};"
                 f"border-radius:8px;padding:10px 14px'><b>Kluster {c} ({CL_NAMA[c]})</b>{lencana}<br>"
                 f"{n} distrik • Jarak ke {j} terdekat {jk} km<br>"
                 f"<small>Rata-rata per distrik: {sek} sekolah • {guru} guru • {murid} murid<br>"
                 f"Estimasi penduduk usia {j}: {est}</small></div>", unsafe_allow_html=True)
    with col.expander("Lihat distrik"):
        st.write(KMEANS[j][c].replace(",", ", "))

# Grafik
st.header(f"Dampak Penambahan Sekolah {j}: dari kondisi eksisting hingga +{p_opts[-1]} sekolah baru")
st.caption("Garis putus-putus = kondisi eksisting (tanpa sekolah baru). Titik oranye = skenario yang sedang dipilih.")
ps = sorted(t)


def gaya_plot(f):
    f.update_layout(template="plotly_white", font=dict(size=14, color="#1f2937", family="Inter, sans-serif"),
                    title_font=dict(size=18, color="#111827", family="Poppins, sans-serif"), paper_bgcolor="white", plot_bgcolor="white")
    f.update_xaxes(tickfont=dict(size=13, color="#1f2937"), title_font=dict(size=14, color="#1f2937", family="Inter, sans-serif"))
    f.update_yaxes(tickfont=dict(size=13, color="#1f2937"), title_font=dict(size=14, color="#1f2937", family="Inter, sans-serif"))
    f.update_traces(textfont=dict(size=13, color="#111827"), selector=dict(mode="lines+markers+text"))
    f.update_layout(height=400, margin=dict(l=70, r=45, t=60, b=85))  # ruang cukup agar tidak terpotong
    f.update_xaxes(automargin=True)
    f.update_yaxes(automargin=True)
    return f


def garis_chart(judul, xs, ys, fmt, ytitle, hover=None):
    f = go.Figure(go.Scatter(x=list(xs), y=ys, hovertext=hover, hoverinfo=("text" if hover else "x+y"), mode="lines+markers+text",
                             text=[fmt(y) for y in ys], textposition="top center",
                             line=dict(color=tema["acc"], width=3)))
    if p in xs:
        f.add_scatter(x=[p], y=[ys[xs.index(p)]], mode="markers", showlegend=False, hoverinfo="skip",
                      marker=dict(size=16, color="#f59e0b", line=dict(color="#fff", width=2)))
    f.add_hline(y=ys[0], line_dash="dot", line_color=C_EXIST, annotation_text="Eksisting", annotation_position="bottom right", annotation_font=dict(size=13, color="#374151"))
    f.update_layout(title=judul, height=340, showlegend=False, yaxis_title=ytitle,
                    xaxis_title="Jumlah sekolah baru yang ditambahkan (0 = kondisi eksisting)",
                    xaxis=dict(dtick=1, range=[min(xs) - 0.5, max(xs) + 0.5]), margin=dict(l=10, r=10, t=50, b=10))
    return gaya_plot(f)


hv = ["Kondisi eksisting"] + [f"Sekolah baru ke-{ps[i + 1]}<br>Jarak berkurang: {t[ps[i]] - t[ps[i + 1]]:.0f} m"
                               for i in range(len(ps) - 1)]
st.plotly_chart(garis_chart("Rata-rata Jarak Berbobot dari Permukiman Distrik ke Sekolah Terdekat (m)", ps,
                            [t[x] for x in ps], lambda v: f"{v:,.0f}".replace(",", "."), "jarak (meter)", hv),
                use_container_width=True, theme=None)

st.markdown(f"**Lokasi {len(baru)} {j} Baru yang Direkomendasikan**" if len(baru) else f"**Lokasi {j} Baru yang Direkomendasikan**")
if len(baru):
    st.caption("Diurutkan menurut prioritas pembangunan: lokasi no. 1 memberi penurunan jarak berbobot terbesar "
               "dan dibangun lebih dulu.")
    st.dataframe({"Prioritas": range(1, len(baru) + 1), "Distrik": baru[C_DIST].values,
                  "Latitude": baru.geometry.y.round(4).values,
                  "Longitude": baru.geometry.x.round(4).values}, hide_index=True, use_container_width=True,
                 height=38 + 35 * len(baru))
else:
    st.info(
        f"Belum ada penambahan sekolah {j} pada skenario ini. "
        "Lokasi rekomendasi akan ditampilkan setelah jumlah sekolah baru ditentukan."
    )

st.caption("Catatan: lokasi yang ditampilkan merupakan rekomendasi awal berdasarkan kriteria jarak berbobot "
           "(model p-Median) dengan jarak Euclidean, sehingga belum mempertimbangkan jaringan jalan, kondisi medan, "
           "ketersediaan dan status lahan, maupun daya tampung sekolah. Sebelum dijadikan dasar pembangunan, hasil ini "
           "perlu divalidasi melalui survei lapangan serta dikoordinasikan dengan pemerintah daerah dan dinas pendidikan.")