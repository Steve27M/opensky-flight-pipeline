"""
Build a self-contained HTML dashboard for the OpenSky flight pipeline (Plotly via CDN).

  • a live air-traffic MAP (latest snapshot, aircraft coloured by altitude) — the centerpiece
  • traffic by country, altitude distribution, activity over time (the gold marts)
  • a compact pipeline-health strip (medallion row counts + dbt test result)

    python src/dashboard.py   ->  dashboard/index.html

Data © The OpenSky Network (https://opensky-network.org) — shown for a personal, non-commercial,
educational portfolio under their non-profit research/education licence. The repo does not
redistribute the data; this HTML is regenerated locally from a bounded sample.
"""
from __future__ import annotations
import duckdb, os, json, datetime as dt

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(REPO_ROOT, "data", "flights.duckdb")
RUN_RESULTS = os.path.join(REPO_ROOT, "dbt", "target", "run_results.json")
OUT = os.path.join(REPO_ROOT, "dashboard", "index.html")

LAYER_TABLES = [
    ("bronze", "aircraft_states_raw"), ("silver", "silver_aircraft_states"),
    ("silver", "silver_quarantine"), ("gold", "fct_aircraft_state"),
    ("gold", "dim_aircraft"), ("gold", "dim_poll"),
]
MAP_COLS = ["lon", "lat", "alt", "band", "callsign", "country", "speed", "airborne"]


def q(con, sql):
    cur = con.execute(sql); cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def load_dbt_tests():
    if not os.path.exists(RUN_RESULTS):
        return {"passed": 0, "total": 0, "generated_at": None}
    rr = json.load(open(RUN_RESULTS, encoding="utf-8"))
    tests = [x for x in rr.get("results", []) if x["unique_id"].startswith("test.")]
    return {"passed": sum(1 for t in tests if t["status"] == "pass"), "total": len(tests),
            "generated_at": rr.get("metadata", {}).get("generated_at")}


def main():
    con = duckdb.connect(DB, read_only=True)
    latest = con.execute("select poll_id, snapshot_ts from gold.dim_poll order by snapshot_ts desc limit 1").fetchone()
    latest_poll, latest_ts = latest[0], latest[1]

    # map points — latest snapshot only (one clean frame)
    rows = con.execute(f"""
        select longitude, latitude, altitude_ft, altitude_band, callsign, origin_country,
               speed_knots, is_airborne
        from silver.silver_aircraft_states where poll_id = ? order by altitude_ft
    """, [latest_poll]).fetchall()
    mp = [[(round(v, 4) if isinstance(v, float) else v) for v in r] for r in rows]

    # KPIs (latest snapshot)
    k = con.execute("""
        select count(*) ac,
               sum(case when is_airborne then 1 else 0 end) air,
               sum(case when not is_airborne then 1 else 0 end) gnd,
               count(distinct origin_country) ctry,
               round(avg(case when is_airborne then altitude_ft end)) alt,
               round(avg(case when is_airborne then speed_knots end)) spd
        from silver.silver_aircraft_states where poll_id = ?""", [latest_poll]).fetchone()
    polls = con.execute("select count(*) from gold.dim_poll").fetchone()[0]
    lag_s = (dt.datetime.now(dt.timezone.utc) - latest_ts).total_seconds()
    fresh = f"{int(lag_s//60)} min ago" if lag_s >= 60 else f"{int(lag_s)} s ago"

    traffic = q(con, "select origin_country, aircraft from gold.gold_traffic_by_country limit 10")
    altitude = q(con, "select altitude_band, state_reports from gold.gold_altitude_distribution")
    activity = q(con, "select cast(snapshot_ts as varchar) ts, aircraft, airborne, on_ground "
                      "from gold.gold_activity_over_time order by snapshot_ts")
    layers = [{"table": f"{l}.{t}", "rows": con.execute(f"select count(*) from {l}.{t}").fetchone()[0]}
              for l, t in LAYER_TABLES]
    dbt = load_dbt_tests()
    con.close()

    kpis = [("Aircraft tracked", f"{k[0]:,}"), ("Airborne", f"{k[1]:,}"), ("On ground", f"{k[2]:,}"),
            ("Countries", f"{k[3]:,}"), ("Avg altitude", f"{int(k[4]):,} ft" if k[4] else "—"),
            ("Avg speed", f"{int(k[5]):,} kt" if k[5] else "—"),
            ("Snapshots", f"{polls}"), ("Freshness", fresh)]

    def kpi_html(items):
        return "".join(f'<div class="kpi"><div class="k">{v}</div><div class="l">{l}</div></div>' for l, v in items)

    dbt_badge = "✓ PASS" if dbt["total"] and dbt["passed"] == dbt["total"] else "✗ CHECK"
    layer_rows = "".join(
        f'<tr><td class=mono>{x["table"]}</td><td class=num>{x["rows"]:,}</td></tr>' for x in layers)

    data = json.dumps({"map": {"cols": MAP_COLS, "rows": mp},
                       "traffic": traffic, "altitude": altitude, "activity": activity})
    repl = {
        "%%DATA%%": data, "%%KPIS%%": kpi_html(kpis), "%%LAYER_ROWS%%": layer_rows,
        "%%DBT%%": f"{dbt['passed']}/{dbt['total']} {dbt_badge}",
        "%%SNAPSHOT%%": str(latest_ts)[:19] + " UTC",
    }
    html = TEMPLATE
    for kk, vv in repl.items():
        html = html.replace(kk, vv)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(html)
    print("wrote", OUT, f"({k[0]} aircraft, {polls} snapshots)")


TEMPLATE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Live Air Traffic — OpenSky Pipeline</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
*{box-sizing:border-box}body{margin:0;background:#070d1a;color:#dce7f5;font-family:Segoe UI,Calibri,sans-serif}
header{padding:22px 30px 16px;border-bottom:1px solid #16304f;background:linear-gradient(90deg,#0b1730,#0a1426)}
h1{margin:0;color:#fff;font-size:24px}.tag{color:#4fc3e0}
header p{margin:5px 0 0;color:#7fa6cc;font-size:13px}
.attrib{margin-top:8px;font-size:12px;color:#6f8db0}
.attrib a{color:#4fc3e0;text-decoration:none}
.kpis{display:flex;flex-wrap:wrap;gap:12px;padding:20px 30px}
.kpi{flex:1;min-width:130px;background:#0c1830;border:1px solid #173255;border-left:4px solid #4fc3e0;border-radius:10px;padding:12px 16px}
.kpi .k{font-size:20px;font-weight:700;color:#fff}.kpi .l{font-size:11px;color:#9fb6d0;text-transform:uppercase;letter-spacing:1px;margin-top:4px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px;padding:8px 30px 36px}
.card{background:#0c1830;border:1px solid #173255;border-radius:12px;padding:10px}
.card.full{grid-column:1/-1}
.card h3{margin:6px 10px 8px;font-size:13px;color:#cfe0f2;font-weight:600}
table{width:100%;border-collapse:collapse;font-size:13px}
td{padding:7px 10px;border-bottom:1px solid #14283f}
td.num{text-align:right;font-variant-numeric:tabular-nums}.mono{font-family:Consolas,monospace;color:#bcd2ea}
.ph{display:flex;flex-wrap:wrap;gap:24px;align-items:center;padding:4px 10px;font-size:13px;color:#9fb6d0}
.ph b{color:#cfe0f2}
footer{padding:20px 30px;color:#5f7da0;border-top:1px solid #16304f;font-size:12px}
footer a{color:#4fc3e0;text-decoration:none}
</style></head><body>
<header>
  <h1>Live Air Traffic <span class="tag">— OpenSky → Warehouse</span></h1>
  <p>Real ADS-B telemetry · API → DuckDB medallion (bronze/silver/gold) · dbt Kimball star · snapshot %%SNAPSHOT%%</p>
  <div class="attrib">Data © <a href="https://opensky-network.org" target="_blank">The OpenSky Network</a> —
    shown for a personal, non-commercial, educational portfolio (data not redistributed).</div>
</header>
<div class="kpis">%%KPIS%%</div>
<div class="grid">
  <div class="card full"><div id="map"></div></div>
  <div class="card"><div id="country"></div></div>
  <div class="card"><div id="alt"></div></div>
  <div class="card full"><div id="activity"></div></div>
  <div class="card full">
    <h3>Pipeline health — medallion row counts · dbt tests</h3>
    <div class="ph"><span>dbt tests: <b>%%DBT%%</b></span></div>
    <table>%%LAYER_ROWS%%</table>
  </div>
</div>
<footer>
  Portfolio demo · pipeline by Stephen Marn · aircraft data © <a href="https://opensky-network.org" target="_blank">The OpenSky Network</a>
  (Schäfer et al., "Bringing Up OpenSky", IPSN 2014). Bounded sample, regenerated locally — not redistributed.
</footer>
<script>
const D=%%DATA%%;
const NEON='#4fc3e0',AMBER='#f2b14c',GREEN='#7ed957',GREY='#9fb6d0';
const base={paper_bgcolor:'#0c1830',plot_bgcolor:'#0c1830',font:{color:'#cfe0f2'},
  margin:{t:40,r:18,b:40,l:60},xaxis:{gridcolor:'#16304f'},yaxis:{gridcolor:'#16304f'}};
const cfg={displayModeBar:false,responsive:true};
const M=D.map.rows, ci={}; D.map.cols.forEach((c,i)=>ci[c]=i);

// --- live map (centerpiece) ---
Plotly.newPlot('map',[{
  type:'scattergeo', mode:'markers',
  lon:M.map(r=>r[ci.lon]), lat:M.map(r=>r[ci.lat]),
  marker:{size:6,opacity:0.85,line:{width:0},
    color:M.map(r=>r[ci.alt]||0),colorscale:'Turbo',cmin:0,cmax:45000,
    colorbar:{title:{text:'alt ft',side:'right'},thickness:10,len:0.7,x:1,outlinewidth:0,tickformat:'.0s'}},
  text:M.map(r=>(r[ci.callsign]||'(no callsign)')+'<br>'+r[ci.country]+'<br>'+Math.round(r[ci.alt]||0)+' ft · '+Math.round(r[ci.speed]||0)+' kt'),
  hoverinfo:'text'
}],{
  paper_bgcolor:'#0c1830',font:{color:'#cfe0f2'},margin:{t:34,r:0,b:0,l:0},height:520,
  title:{text:'Live aircraft positions (latest snapshot, coloured by altitude)',font:{size:13}},
  geo:{scope:'north america',projection:{type:'mercator'},
    lataxis:{range:[37,44]},lonaxis:{range:[-80.5,-69]},
    showland:true,landcolor:'#0c1830',showocean:true,oceancolor:'#060c18',
    showcountries:true,countrycolor:'#2b4a6f',showsubunits:true,subunitcolor:'#1c3658',
    coastlinecolor:'#2b4a6f',bgcolor:'rgba(0,0,0,0)'}
},cfg);

// --- traffic by country (top 10, horizontal bar — linear axis) ---
const tc=D.traffic.slice().reverse();
Plotly.newPlot('country',[{type:'bar',orientation:'h',cliponaxis:false,
  x:tc.map(r=>r.aircraft),y:tc.map(r=>r.origin_country),marker:{color:NEON},
  text:tc.map(r=>r.aircraft),textposition:'auto'}],
  {...base,title:'Aircraft by registration country (top 10)',margin:{t:40,r:30,b:40,l:130},
   xaxis:{...base.xaxis,type:'linear',title:'aircraft'},yaxis:{...base.yaxis,type:'category',automargin:true}},cfg);

// --- altitude distribution (ordered bands) ---
const order=['ground','0-10k ft','10-20k ft','20-30k ft','30-40k ft','40k+ ft','unknown'];
const ad=D.altitude.slice().sort((a,b)=>order.indexOf(a.altitude_band)-order.indexOf(b.altitude_band));
Plotly.newPlot('alt',[{type:'bar',cliponaxis:false,
  x:ad.map(r=>r.altitude_band),y:ad.map(r=>r.state_reports),marker:{color:AMBER},
  text:ad.map(r=>r.state_reports),textposition:'outside'}],
  {...base,title:'Altitude distribution (state reports)',
   xaxis:{...base.xaxis,type:'category'},yaxis:{...base.yaxis,title:'reports'}},cfg);

// --- activity over time ---
Plotly.newPlot('activity',[
  {x:D.activity.map(r=>r.ts),y:D.activity.map(r=>r.aircraft),name:'tracked',mode:'lines+markers',line:{color:NEON,width:2}},
  {x:D.activity.map(r=>r.ts),y:D.activity.map(r=>r.airborne),name:'airborne',mode:'lines+markers',line:{color:GREEN,width:2}},
  {x:D.activity.map(r=>r.ts),y:D.activity.map(r=>r.on_ground),name:'on ground',mode:'lines+markers',line:{color:GREY,width:1.5}}
],{...base,title:'Aircraft tracked per snapshot (collection window)',
   xaxis:{...base.xaxis,type:'date'},yaxis:{...base.yaxis,title:'aircraft',rangemode:'tozero'}},cfg);
</script></body></html>"""


if __name__ == "__main__":
    main()
