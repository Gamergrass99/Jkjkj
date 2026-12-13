#!/usr/bin/env python3
"""Build and open a local Instagram analytics dashboard using Python 3.9+.

    python instagram_tracker.py
    python instagram_tracker.py posts.csv reels.json -o report.html
    python instagram_tracker.py --dataset DATASET_ID --no-open -o report.html

No pip install or server is required. The browser handles the interactive
charts and Excel download. Run without arguments for drag-and-drop import,
a sample dashboard and a link to the public profile scraper on Apify.

--dataset reads an existing Apify dataset. For private datasets, supply the
APIFY_TOKEN environment variable locally. No paid scrape is started by this
program. Send older exports first. Later occurrences of a post replace earlier
ones. An HTML report generated with data contains a snapshot of those records.
Keep reports out of public repositories.
"""

import argparse
import csv
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.error import URLError
from urllib.request import Request, urlopen
import webbrowser


# Store only fields used by the dashboard. In particular, omit comment bodies,
# user lists and expiring media URLs from preloaded reports.
FIELDS = set("""
    url permalink instagramlink posturl reelurl shortcode code producttype type
    mediatype caption description fullcaption title timestamp date published
    takenat postedat hashtags paidpartnership ownerusername username account
    videoplaycount playcount plays videoviewcount viewcount views likescount
    likecount likes commentscount commentcount comments sharescount sharecount
    shares videoduration duration seconds musicinfoartistname audioartist
    musicinfosongname audiotitle
""".split())


def public_fields(record):
    """Extract dashboard columns from a JSON object or flattened CSV row."""
    result = {}
    for key, value in record.items():
        name = re.sub("[^a-z0-9]", "", str(key).lower())
        if name == "musicinfo" and isinstance(value, dict):
            for field in ("artist_name", "song_name"):
                if isinstance(value.get(field), str):
                    result["musicInfo." + field] = value[field]
        elif name == "hashtags" and isinstance(value, list):
            result[name] = [tag for tag in value if isinstance(tag, str)]
        elif name in FIELDS and isinstance(value, (str, int, float)):
            if name in {"url", "permalink", "instagramlink", "posturl", "reelurl"}:
                value = re.split("[?#]", str(value))[0]
            result[name] = value
    return result


def read_export(path):
    """Read Apify JSON, CSV or TSV, including quoted multiline captions."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".json":
            data = json.load(stream)
            if isinstance(data, dict) and isinstance(data.get("data"), dict):
                data = data["data"]
            if isinstance(data, dict):
                data = data.get("items", [data])
            if not isinstance(data, list):
                raise ValueError(f"{path} must contain a post or array of posts")
            yield from data
        else:
            header = stream.readline()
            stream.seek(0)
            delimiter = max((",", ";", "\t"), key=header.count)
            yield from csv.DictReader(stream, delimiter=delimiter)


def fetch_dataset(dataset_id):
    """Page through an existing dataset with a read-only request."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:~[A-Za-z0-9_-]+)?", dataset_id):
        raise ValueError("Expected an Apify dataset ID or username~dataset")
    headers = {"Accept": "application/json"}
    token = os.environ.get("APIFY_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    offset = 0
    while True:
        url = (f"https://api.apify.com/v2/datasets/{dataset_id}/items"
               f"?format=json&limit=500&offset={offset}")
        with urlopen(Request(url, headers=headers), timeout=60) as response:
            batch = json.load(response)
            count = response.headers.get("X-Apify-Pagination-Total")
        if not isinstance(batch, list):
            raise ValueError("Unexpected dataset response")
        if not batch:
            return
        yield from batch
        offset += len(batch)
        if count is not None and offset >= int(count):
            return


def build_report(records):
    """Place selected records in an inert JSON block, safe for HTML parsing."""
    rows = [public_fields(row) for row in records if isinstance(row, dict)]
    encoded = json.dumps(rows, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    return DASHBOARD.replace("__INITIAL_RECORDS__", encoded.replace("<", r"\u003c"), 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exports", type=Path, nargs="*", help="Local JSON, CSV or TSV exports")
    parser.add_argument("--dataset", action="append", default=[], help="Existing Apify dataset ID (repeatable)")
    parser.add_argument("-o", "--output", type=Path, help="New HTML path (defaults to a temporary file)")
    parser.add_argument("--no-open", action="store_true", help="Print the path without opening a browser")
    args = parser.parse_args()

    try:
        if args.output and args.output.suffix.lower() != ".html":
            parser.error("Use an .html filename for the report")
        records = [row for path in args.exports for row in read_export(path)]
        for dataset in args.dataset:
            records.extend(fetch_dataset(dataset))
        html = build_report(records)
        if args.output:
            path = args.output.resolve()
            with path.open("x", encoding="utf-8") as stream:
                stream.write(html)
        else:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix="instagram-",
                                             suffix=".html", delete=False) as stream:
                stream.write(html)
                path = Path(stream.name)
    except (ValueError, OSError, csv.Error, URLError) as exc:
        parser.error(str(exc))

    print(path)
    if not args.no_open:
        webbrowser.open(path.as_uri())


# Embedded source keeps the generated dashboard portable and offline.
DASHBOARD = r'''<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Instagram • Content library</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f6f8;color:#19223b;font:15px/1.55 system-ui,sans-serif}main{max-width:1300px;margin:auto;padding:32px 4%}
header,.row,nav,.brand{display:flex;align-items:center;gap:12px;flex-wrap:wrap}header,.row{justify-content:space-between}
.brand{font-size:13px;letter-spacing:1.3px;text-transform:uppercase;font-weight:750}
svg{width:34px;height:34px}h1{font-size:clamp(30px,4vw,46px);letter-spacing:-.045em;margin:34px 0 0;line-height:1.2}
p{margin:8px 0;color:#566178}a{color:#5040ba;text-decoration:none;font-weight:600}a:hover{text-decoration:underline}
button,input,select{font:inherit;color:inherit;border:1px solid #d9deea;border-radius:9px;padding:10px 15px;background:white}button,select,summary{cursor:pointer;font-size:14px;font-weight:600}button:hover{border-color:#6859cf}button.primary{background:#5142be;color:white;border-color:#5142be}button.primary:hover{background:#40339a}button:disabled{opacity:.5;cursor:default}
section,details{background:white;border:1px solid #dfe3ed;border-radius:15px;margin-top:20px;overflow:hidden}details{padding:15px 20px}li{margin:6px 0}
#empty{text-align:center;padding:38px 18px;border:2px dashed #c5c3e2;background:#fcfbff}h2{margin:0;font-size:21px;letter-spacing:-.5px}#empty nav{justify-content:center;margin:20px 0 0}
#stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px;margin-top:24px}
.card{padding:15px 18px;border:1px solid #dfe3ed;border-radius:13px;background:white;font-size:13px;color:#5b657a}.card strong{display:block;font-size:26px;color:#18223a;font-weight:650;letter-spacing:-.04em}.card:first-child{background:#262053;color:white;border:0}.card:first-child strong{color:white}
small,footer{font-size:13px;color:#5d677e}#notice{color:#54409a;font-weight:550;margin-top:14px}
#toolbar,.foot{padding:16px}input{width:min(330px,100%)}.scroll{overflow:auto;max-height:62vh}table{width:100%;text-align:right;font-size:14px;border-spacing:0;white-space:nowrap;font-variant-numeric:tabular-nums}
td,th{padding:13px 16px;border-bottom:1px solid #edf0f6}th{position:sticky;top:0;background:#f4f5fa;color:#505973;z-index:1}th button{padding:0;background:none;border:0;font-size:13px}
td:first-child,th:first-child{text-align:left;position:sticky;left:0;max-width:min(340px,48vw);white-space:normal;min-width:min(290px,46vw);overflow-wrap:anywhere}th:first-child{z-index:2}
td{background:white}tr:hover td{background:#fafaff}td small{display:block;margin-top:3px}td:last-child{max-width:320px;overflow:hidden;text-overflow:ellipsis;text-align:left}
[hidden]{display:none!important}footer{padding:15px 1px}#mode{color:#83471b;background:#fff0d4;padding:4px 9px;border-radius:7px}
@media(max-width:650px){main{padding:20px 12px}h1{margin-top:22px}#stats{grid-template-columns:repeat(2,1fr);gap:7px}.card{padding:12px}.card strong{font-size:21px}td,th{padding:10px}nav{gap:6px}button,select{padding:9px 10px}}
#profileBox{padding:22px}#profileBox label{display:block;font-weight:650;margin-bottom:10px}
#profile{flex:1 1 290px;min-width:0}#profileBox select{max-width:100%}
#profileHelp{display:block;margin-top:11px}#profile[aria-invalid=true]{border-color:#a73739}
#library{--ink:#24204f;--violet:#5946cd;--line:#e8e9f1}
#library section{margin-top:14px}
#library h2{font-size:19px}
#library select,#library input{padding:8px 10px;max-width:100%}
#library input[type=date]{width:145px;font-size:14px}
#filters{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:16px 0 0}
#filters label{display:flex;align-items:center;gap:6px;color:#57607b;font-size:13px}
#filters input[type=search]{flex:auto;min-width:160px;width:205px}
#filters button{padding:7px 10px}
#library #stats{margin-top:16px;grid-template-columns:repeat(6,minmax(0,1fr))}
#library .card{padding:13px 15px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
#library .card strong{font-size:clamp(18px,1.9vw,27px)}
.card:before,.key:before{content:'';width:9px;height:9px;border-radius:50%;background:var(--tint,white);display:inline-block;margin-right:7px}
#dashboard{font-variant-numeric:tabular-nums}
#dashboard>section,.pane{padding:18px 21px}
#dual{display:grid;grid-template-columns:minmax(0,1.62fr) minmax(0,1fr);gap:14px}
#dashboard h3{font-weight:670;font-size:16px;margin:0}
#dashboard small{display:block;font-size:12px}
#dashboard select{font-size:13px;min-width:0}
#report{color:#393071;background:#ebe9fd;padding:10px 12px;border-radius:10px;margin-top:12px;font-size:13px;display:flex;gap:16px;flex-wrap:wrap}
#report span{flex:1;min-width:max-content}
#report b{margin-left:5px}
#timeline{display:flex;gap:8px;min-height:201px;margin:12px 0 5px;align-items:center}
#timeline svg{width:100%;height:auto;display:block;overflow:visible;font-family:inherit}
#timeline text{fill:#555f77;font-size:11px}
#timeline [tabindex]{cursor:pointer}
#timeline [tabindex]:hover .col,#timeline [tabindex]:focus .col{stroke:#24204f;stroke-width:2}
#breakdown{max-height:224px;overflow:auto;margin:11px 0}
.groupLine{display:grid;grid-template-columns:minmax(0,1fr) minmax(42px,1.05fr) minmax(59px,auto);gap:10px;align-items:center;margin:9px 0;font-size:13px}
.groupLine span:first-child,.postName,.postName b{white-space:nowrap;text-overflow:ellipsis;overflow:hidden;display:block}
.groupLine b{text-align:right}
.track{display:block;background:#eff0f6;border-radius:4px;height:8px;margin-top:4px;overflow:hidden}
.track i{background:var(--tint);display:block;height:100%;border-radius:4px}
#panel{margin-top:14px}
#board{overflow:auto;max-height:460px;margin:14px -4px 0;scrollbar-width:thin}
.lane{display:grid;grid-template-columns:minmax(200px,2.4fr) repeat(var(--n),minmax(96px,1fr));gap:14px;align-items:center;min-width:calc(214px + var(--n)*110px);border-bottom:1px solid var(--line);width:100%;padding:0 10px;text-align:right;font-size:13px;border-radius:0;border-width:0 0 1px}
button.lane{cursor:pointer;font-weight:550}
.lane>span{padding:10px 0}.lane{background:white}.lane.keyrow button{white-space:nowrap}#board .keyrow button{font-size:11px}
.lane .postName{background:inherit;position:sticky;left:0;text-align:left;padding-right:8px;z-index:1}
.lane:hover,.lane[aria-pressed=true]{background:#f2f1ff;border-color:#dcd8ff}
.lane .postName small{font-weight:400}
.lane.keyrow{background:#f6f7fb;position:sticky;top:0;z-index:2;color:#454963;font-weight:630;font-size:12px}
.lane.keyrow button{border:0;background:transparent;padding:10px 0;text-align:right;font-size:12px}
.lane.keyrow button:hover{color:var(--violet)}
#focusCard{margin-top:16px;padding:16px;background:#f5f6fb;border-radius:12px;overflow-wrap:anywhere}
#focusCard p{white-space:pre-wrap;max-height:136px;overflow:auto;font-size:14px;color:#39445d}
#facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(103px,1fr));gap:10px;margin:12px 0}
#facts b{font-size:16px}
#focusCard .row{align-items:baseline}
#detailsInfo{font-size:13px;color:#494e6b;line-height:1.9}
#dashHead{margin-top:20px}
#dashHead nav,#panel nav{gap:8px}
#dashHead label{font-size:13px;color:#57607b}
#library #sort{max-width:180px}
#library .muted{color:#707990;font-size:13px;padding:24px 0}
#stats .card:first-child small{color:#d5d2ff}
#library .card small{display:block;font-size:11px;line-height:1.4}
@media(max-width:970px){#dual{grid-template-columns:1fr}#library #stats{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:610px){#library #stats{grid-template-columns:repeat(2,minmax(0,1fr))}#dashboard>section,.pane{padding:14px}#report{gap:5px 12px}#report span{min-width:110px}.lane{grid-template-columns:137px repeat(var(--n),92px);min-width:max-content;gap:10px}.lane .postName{width:137px}.lane.keyrow .key:before{width:6px;height:6px;margin-right:3px}#filters input[type=date]{width:130px}#filters nav{max-width:100%}#timeline{min-height:168px}#panel .row{gap:6px}#filters label{font-size:12px}#stats .card{min-width:0}}
@media print{header,#profileBox,#empty,#guide,#filters,#notice,#raw,footer,button#print{display:none!important}main{padding:0}h1{margin:0}#dashboard,#stats{print-color-adjust:exact}#board,#breakdown{max-height:none;overflow:visible}.lane{min-width:0;grid-template-columns:1.7fr repeat(var(--n),1fr);gap:5px;font-size:10px;break-inside:avoid}.lane.keyrow button{font-size:10px}.pane,#focusCard{break-inside:avoid}#dashboard>section{overflow:visible}.lane .postName{position:static;width:auto}}
</style>
<main>
<header><div class="brand"><svg viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="10" fill="#5142be"/><path d="M9 25V15m7 10V9m7 16v-6" stroke="white" stroke-width="3.5" stroke-linecap="round"/></svg>Instagram library <span id="mode" hidden>Demo</span></div>
<nav id="actions" hidden><button id="reset">Clear</button><button id="more">Import files</button><button id="save" class="primary">Download Excel ↓</button></nav></header>
<h1>Reels &amp; posts</h1>
<p>Compare public performance by post, date, hashtag and audio. Select any post in the chart to see its full caption and metrics.</p>
<input type="file" accept=".json,.csv,.tsv" id="file" multiple hidden>
<section id="profileBox">
<label for="profile">Public Instagram profile</label>
<nav>
<input id="profile" type="text" placeholder="instagram.com/username or @username" autocomplete="off" autocapitalize="none" spellcheck="false" aria-describedby="profileHelp">
<select id="source" aria-label="Choose scraper"><option value="reel">Reels</option><option value="post">Posts</option></select>
<button id="prepare" class="primary" disabled>Copy link &amp; open Apify ↗</button>
</nav>
<small id="profileHelp" role="status">Paste the copied link into Apify, review pricing and run the scraper there. Import its JSON or CSV export below.</small>
</section>
<section id="empty"><h2>Drop your Instagram exports here</h2><p>Import one or more JSON or CSV files from Apify. Files stay on your device.</p>
<nav><button id="open" class="primary">Choose files</button><button id="demo">Explore sample dashboard</button></nav></section>
<div id="notice" role="status"></div>
<div id="library" hidden>
<div id="filters">
<input id="find" type="search" placeholder="Title, caption, hashtag or audio" aria-label="Search posts">
<select id="type" aria-label="Content type"></select>
<label>From <input type="date" id="startDate"></label>
<label>To <input type="date" id="endDate"></label>
<button id="clearFilters">Reset filters</button>
</div>
<div id="stats"></div>
<div id="dashboard">
<div id="dashHead" class="row">
<h2 id="heading">Performance overview</h2>
<nav><label for="metric">Compare by</label><select id="metric"></select><button id="print">Print / PDF</button></nav>
</div>
<div id="report"></div>
<div id="dual">
<section class="pane">
<div class="row"><h3>By publication date</h3><nav>
<select id="aggregate" aria-label="Calculation"><option value="average">Average</option><option value="median">Median</option><option value="sum">Total</option></select>
<select id="period" aria-label="Publication interval"><option value="auto">Auto</option><option value="day">Day</option><option value="week">Week</option><option value="month">Month</option><option value="year">Year</option></select>
</nav></div>
<div id="timeline"></div>
<small id="timeInfo"></small>
</section>
<section class="pane">
<div class="row"><h3>Breakdown</h3><select id="dimension" aria-label="Group posts by"><option value="tags">Hashtag</option><option value="kind">Format</option><option value="owner">Account</option><option value="weekday">Weekday</option><option value="hour">Hour (UTC)</option><option value="length">Duration</option><option value="song">Audio</option><option value="artist">Artist</option><option value="partner">Paid partnership</option></select></div>
<div id="breakdown"></div><small id="groupInfo"></small>
</section>
</div>
<section id="panel">
<div class="row"><div><h2>Compare posts</h2><small>Each column has its own scale. Select a heading to rank or a post to see its details.</small></div>
<nav><select id="limit" aria-label="Number of ranked posts"><option value="10">Top 10</option><option value="25">Top 25</option><option value="100">Top 100</option><option value="0">All posts</option></select></nav></div>
<div id="board"></div>
<small style="margin-top:9px">Rates show (likes + comments) per 100 plays or views. Both counts and a positive denominator are required. Dashes indicate unavailable values.</small>
<div id="focusCard"></div>
</section>
</div>
<section id="raw">
<div class="row" id="toolbar"><h2>All matching posts</h2><select id="sort" aria-label="Table sort order"></select></div>
<div class="scroll"><table><thead><tr id="head"></tr></thead><tbody id="rows"></tbody></table></div>
<div class="row foot"><small id="count"></small><nav><button id="prev">← Previous</button><button id="next">Next →</button></nav></div>
</section>
</div>
<details id="guide" open><summary>How to get the data</summary>
<ol>
<li>Enter the public profile URL in <a href="https://apify.com/apify/instagram-reel-scraper" target="_blank" rel="noopener noreferrer">Apify Instagram Reel Scraper ↗</a>. For photos and carousels too, add an export from <a href="https://apify.com/apify/instagram-post-scraper" target="_blank" rel="noopener noreferrer">Instagram Post Scraper ↗</a>.</li>
<li>Check the result limit and any charges before starting. Include pinned posts and leave the date filter empty for the widest coverage. No video download is needed.</li>
<li>Export all results as <b>JSON</b> (preferred) or CSV. Import the files here, oldest snapshot first. A new row with the same Instagram shortcode replaces the earlier one. Import Reels last if exports overlap.</li>
<li>Use the chart controls to explore performance. Choose <b>Download Excel</b> to save all matching rows in the current sort order. Keep the raw files for later updates. Closing this tab clears drag-and-drop imports. Records supplied to Python stay in this HTML snapshot.</li>
</ol>
</details>
<footer>Titles use the first caption line if a title is missing. Plays and views are separate source fields. A dash means unavailable. Totals include only reported values. Public results can be incomplete and may differ from logged-in counts. Dates are in UTC when timestamps include a time zone.</footer>
</main>
<script type="application/json" id="preloaded">__INITIAL_RECORDS__</script>
<script>
'use strict';
const $=id=>document.getElementById(id), fmt=n=>n==null?'—':n.toLocaleString('en-US');
const profile=$('profile'),hint=$('profileHelp'),defaultHint=hint.textContent;
function profileLink(value){
 const input=value.trim();
 const match=input.match(/^(?:https?:\/\/)?(?:(?:www|m)\.)?instagram\.com\/([a-z0-9_.]{1,30})(?:\/(?:reels|tagged))?\/?(?:[?#].*)?$/i);
 const name=match?match[1]:input.replace(/^@/,'');
 if(!/^[a-z0-9_][a-z0-9_.]{0,29}$/i.test(name)||name.endsWith('.')||name.includes('..')||/^(p|reels?|tv|stories|explore|accounts|direct|share|instagram\.com|www\.instagram\.com)$/i.test(name))return '';
 return 'https://www.instagram.com/'+name+'/';
}
profile.oninput=()=>{
 const valid=!!profileLink(profile.value),invalid=!!profile.value.trim()&&!valid;
 $('prepare').disabled=!valid;
 profile.setAttribute('aria-invalid',String(invalid));
 hint.textContent=invalid?'Use a profile link or @username. Individual post and Reel links do not work here.':defaultHint;
};
profile.onkeydown=e=>{if(e.key==='Enter')$('prepare').click()};
$('prepare').onclick=()=>{
 const link=profileLink(profile.value);
 if(!link)return;
 profile.value=link;profile.focus();profile.select();
 let copied=false;
 try{copied=document.execCommand('copy')}catch{}
 hint.textContent=(copied?'Profile link copied. Paste it into Apify.':'Copy the selected profile link manually and paste it into Apify.')+' Review the cost before starting. Export JSON and choose Import files or Choose files here.';
 const actor=$('source').value==='post'?'instagram-post-scraper':'instagram-reel-scraper';
 window.open('https://apify.com/apify/'+actor,'_blank','noopener,noreferrer');
};
const cols=[['title','Title',42],['url','Instagram link',44],['kind','Type',15],['date','Published',16],['plays','Plays',15],['views','Views',15],['likes','Likes',13],['comments','Comments',15],['shares','Shares',12],['duration','Seconds',12],['owner','Account',23],['code','Shortcode',19],['tags','Hashtags',36],['caption','Full caption',64],['artist','Audio artist',25],['song','Audio title',30],['partner','Paid partnership',21],['playRate','(Likes + comments) / plays (%)',34],['viewRate','(Likes + comments) / views (%)',34],['weekday','Day',12],['time','Time (UTC)',17]];
const items=new Map();let filtered=[],page=0,sample=false;
const display=['title','plays','views','likes','comments','shares','date','duration','playRate','viewRate','tags'];
const labels=Object.fromEntries(cols.map(c=>c.slice(0,2)));
const countFields=['plays','views','likes','comments','shares'];
const clean=x=>String(x??'').trim();
function number(x){
 const s=clean(x).replace(/,/g,'');
 if(!/^\d+(\.\d+)?$/.test(s))return null;
 return Number.isFinite(+s)?+s:null
}
function normalize(o){
 if(!o||typeof o!=='object')return;
 const m=Object.fromEntries(Object.entries(o).map(([k,v])=>[k.toLowerCase().replace(/[^a-z0-9]/g,''),v]));
 const get=(...keys)=>keys.map(k=>m[k]).find(v=>clean(v)!=='');
 const raw=clean(get('url','permalink','instagramlink','posturl','reelurl'));
 const match=raw.match(/^https?:\/\/(?:www\.|m\.)?instagram\.com\/(?:[\w.]+\/)?(p|reels?|tv)\/([\w-]+)(?:[/?#]|$)/i);
 const code=match?.[2]||clean(get('shortcode','code'));
 if(!/^[a-zA-Z0-9_-]{1,64}$/.test(code))return;
 const t=clean(get('producttype'))+' '+clean(get('type','mediatype'));
 const kind=/clips|reel/i.test(t)||match?.[1].startsWith('reel')?'Reel':/sidecar|carousel/i.test(t)?'Carousel':/image|photo/i.test(t)?'Photo':/video|igtv/i.test(t)?'Video':'Post';
 const url='https://www.instagram.com/'+(kind==='Reel'?'reel':'p')+'/'+code+'/';
 const caption=clean(get('caption','description','fullcaption'));
 let title=clean(get('title'))||caption.split(/[\r\n]/)[0]||kind+' '+code;
 if([...title].length>90)title=[...title].slice(0,87).join('')+'…';
 const time=clean(get('timestamp','date','published','takenat','postedat'));
 let date='';
 if(time){let d=new Date(/^\d{10,13}$/.test(time)?Number(time)*(time.length===10?1000:1):time);if(!isNaN(d))date=d.toISOString().slice(0,10)}
 const tags=(Array.isArray(m.hashtags)?m.hashtags:clean(m.hashtags).split(/[,\s]+/)).filter(Boolean);
 const partner=clean(get('paidpartnership'));
 return enrich({code,title,caption,url,kind,date,owner:clean(get('ownerusername','username','account')).replace(/^@/,''),
 plays:number(get('videoplaycount','playcount','plays')),views:number(get('videoviewcount','viewcount','views')),likes:number(get('likescount','likecount','likes')),comments:number(get('commentscount','commentcount','comments')),shares:number(get('sharescount','sharecount','shares')),duration:number(get('videoduration','duration','seconds')),
 tags:tags.length?tags.map(x=>'#'+clean(x).replace(/^#/,'')).join(' '):(caption.match(/#[\p{L}\p{N}_]+/gu)||[]).join(' '),
 artist:clean(o.musicInfo?.artist_name||get('musicinfoartistname','audioartist')),song:clean(o.musicInfo?.song_name||get('musicinfosongname','audiotitle')),partner:/^(true|yes|1)$/i.test(partner)?'Yes':/^(false|no|0)$/i.test(partner)?'No':''},time);
}
function parse(s){
 s=s.replace(/^\uFEFF/,'').trim();
 if(/^[\[{]/.test(s)){
  const data=JSON.parse(s);return Array.isArray(data)?data:data.items||data.data?.items||[data]
 }
 const header=s.split(/[\r\n]/)[0];
 const sep=[',','\t',';'].sort((a,b)=>header.split(b).length-header.split(a).length)[0];
 let row=[],rows=[],field='',quoted=false;
 for(let i=0;i<=s.length;i++){
  let c=s[i]??'\n';
  if(c==='"'){if(quoted&&s[i+1]==='"'){field+='"';i++}else quoted=!quoted}
  else if(!quoted&&(c===sep||c==='\n'||c==='\r')){
   row.push(field);field='';if(c!==sep){if(row.some(Boolean))rows.push(row);row=[];if(c==='\r'&&s[i+1]==='\n')i++}
  }else field+=c;
 }
 if(quoted)throw Error('CSV has an unclosed quote');
 const keys=rows.shift()||[];return rows.map(r=>Object.fromEntries(keys.map((k,i)=>[k,r[i]])))
}
const palette={plays:'#6253d9',views:'#2f83cb',likes:'#df527b',comments:'#07978f',shares:'#d38722',duration:'#647694',playRate:'#9655be',viewRate:'#4162ae',posts:'#354386'};
const metrics=[...countFields,'playRate','viewRate','duration'];
const metricNames={...labels,playRate:'Per 100 plays',viewRate:'Per 100 views',posts:'Post count'};
const isRate=k=>k==='playRate'||k==='viewRate';
const metricValue=(v,k)=>v==null?'—':v.toLocaleString('en-US',{maximumFractionDigits:2})+(isRate(k)?'%':k==='duration'?' s':'');
const median=a=>{if(!a.length)return null;let b=[...a].sort((a,b)=>a-b);return (b[(b.length-1)>>1]+b[b.length>>1])/2};
const total=a=>a.reduce((t,n)=>t+n,0);
const average=a=>a.length?total(a)/a.length:null;
const highest=a=>a.reduce((m,n)=>Math.max(m,n),0);
const dayNames=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
let focused='',activeMetric='',chartRows=[];
function enrich(r,stamp){
 const both=r.likes!=null&&r.comments!=null;
 r.playRate=both&&r.plays>0?(r.likes+r.comments)*100/r.plays:null;
 r.viewRate=both&&r.views>0?(r.likes+r.comments)*100/r.views:null;
 r.weekday=r.date?dayNames[new Date(r.date+'T00:00:00Z').getUTCDay()]:'';
 r.hour='';r.time='';
 if(r.date&&(/^\d{10,13}$/.test(stamp)||/([zZ]|[+-]\d\d:?\d\d)$/.test(stamp)&&stamp.includes(':'))){
  const d=new Date(/^\d{10,13}$/.test(stamp)?Number(stamp)*(stamp.length===10?1000:1):stamp);
  r.time=d.toISOString().slice(11,16);r.hour=r.time.slice(0,2)+':00'
 }
 r.length=r.duration==null?'':r.duration<=15?'≤ 15 s':r.duration<=30?'>15–30 s':r.duration<=60?'>30–60 s':r.duration<=90?'>60–90 s':'> 90 s';
 return r;
}
function bar(v,max,k){
 if(v==null)return '<span class="track" style="background:transparent"></span>';
 return '<span class="track"><i style="--tint:'+palette[k]+';width:'+(max?100*v/max:0)+'%"></i></span>'
}
function aggregate(rows,k,mode){
 const a=rows.map(r=>r[k]).filter(v=>v!=null);
 return {value:k==='posts'?rows.length:!a.length?null:mode==='median'?median(a):mode==='sum'?total(a):average(a),n:k==='posts'?rows.length:a.length,size:rows.length};
}
function byGroup(fn,k,mode){
 const map=new Map();
 for(const r of filtered){
  for(const label of new Set(fn(r).filter(Boolean))){
   if(!map.has(label))map.set(label,[]);
   map.get(label).push(r)
  }
 }
 return [...map].map(([name,rows])=>({name,...aggregate(rows,k,mode)}))
}
function drawGroups(k,mode){
 const dim=$('dimension').value;
 let groups=byGroup(r=>dim==='tags'?r.tags.toLowerCase().split(/\s+/):[r[dim]],k,mode).sort((a,b)=>(b.value??-1)-(a.value??-1)||b.n-a.n);
 let max=highest(groups.map(g=>g.value));
 $('breakdown').innerHTML=groups.slice(0,100).map(g=>'<div class="groupLine"><span title="'+esc(g.name)+'">'+esc(g.name)+'<small>'+g.n+' / '+g.size+' posts</small></span>'+bar(g.value,max,k)+'<b>'+metricValue(g.value,k)+'</b></div>').join('')||'<div class="muted">No group data. Try another breakdown.</div>';
 $('groupInfo').textContent=(groups.length>100?'Top 100 · ':'')+(k==='posts'?'Posts':(mode==='sum'?'Total':mode==='average'?'Average':'Median')+' '+metricNames[k].toLowerCase())+' · reporting / total posts'+(dim==='tags'?' · tags may overlap':'');
}
function bucket(date,period){
 if(!date)return '';
 if(period==='day')return date;
 if(period==='year')return date.slice(0,4);
 if(period==='month')return date.slice(0,7);
 let d=new Date(date+'T00:00:00Z');d.setUTCDate(d.getUTCDate()-(d.getUTCDay()+6)%7);return d.toISOString().slice(0,10)
}
function drawTime(k,mode){
 const target=$('timeline'),info=$('timeInfo');
 const dates=filtered.map(r=>r.date).filter(Boolean).sort();
 target.replaceChildren();info.textContent='';
 if(!dates.length){target.textContent='No dated posts in this selection.';return}
 let span=(Date.parse(dates.at(-1))-Date.parse(dates[0]))/86400000;
 let period=$('period').value;
 if(period==='auto') period=span<24?'day':span<145?'week':span<950?'month':'year';
 const groups=byGroup(r=>[bucket(r.date,period)],k,mode).sort((a,b)=>a.name.localeCompare(b.name));
 const max=highest(groups.map(g=>g.value));
 const W=Math.max(260,target.clientWidth),H=208,L=55,R=W-10,T=19,B=175;
 const step=(R-L)/groups.length;
 const width=Math.min(54,step*.7);
 const base=(k==='posts'?'Posts':(mode==='sum'?'Total':mode==='average'?'Average':'Median')+' '+metricNames[k].toLowerCase())+' by '+(period==='week'?'week starting Monday':period)+' · only periods with posts · counts as of export';
 info.textContent=base;
 if(!groups.some(g=>g.value!=null)){target.textContent='No reported values for dated posts.';return}
 const tick=v=>v.toLocaleString('en-US',{notation:'compact',maximumSignificantDigits:3})+(isRate(k)?'%':'');
 let axis=max||1;
 let unit=10**Math.floor(Math.log10(axis));
 axis=Math.ceil(axis/unit*2)*unit/2;
 if((k==='posts'||mode==='sum')&&!isRate(k)&&k!=='duration')axis=Math.ceil(axis/4)*4;
 const y=v=>B-(B-T)*v/axis;
 let svg='<svg viewBox="0 0 '+W+' '+H+'" role="group" aria-label="Performance grouped by publication date">';
 for(let i=0;i<=4;i++){
  const v=axis*i/4;
  svg+='<path d="M'+L+' '+y(v)+'H'+R+'" stroke="#e8e9f0"/><text text-anchor="end" x="'+(L-8)+'" y="'+(y(v)+4)+'">'+tick(v)+'</text>'
 }
 const skip=Math.max(1,Math.ceil(76/step));
 groups.forEach((g,i)=>{
  const x=L+step*(i+.5),v=g.value;
  const label=g.name+' · '+mode+' '+metricNames[k].toLowerCase()+' '+metricValue(v,k)+' · '+g.n+' of '+g.size+' posts reported';
  svg+='<g tabindex="0" aria-label="'+esc(label)+'" data-index="'+i+'"><title>'+esc(label)+'</title><rect x="'+(x-step/2)+'" y="0" width="'+step+'" height="'+B+'" fill="transparent"/>';
  if(v==null)svg+='<text x="'+x+'" y="'+(B-6)+'" text-anchor="middle">–</text>';
  else{
   const h=Math.max(1.5,B-y(v));
   svg+='<rect class="col" x="'+(x-width/2)+'" y="'+(B-h)+'" width="'+width+'" height="'+h+'" rx="'+Math.min(4,h/2,width/3)+'" fill="'+palette[k]+'"/>';
   if(step>55)svg+='<text text-anchor="middle" x="'+x+'" y="'+(B-h-5)+'">'+tick(v)+'</text>';
  }
  if(i%skip===0){
   let txt=g.name.length===10&&dates[0].slice(0,4)===dates.at(-1).slice(0,4)?g.name.slice(5):g.name;
   svg+='<text x="'+Math.min(R-29,Math.max(L+6,x))+'" y="197" text-anchor="middle">'+txt+'</text>'
  }
  svg+='</g>'
 });
 target.innerHTML=svg+'</svg>';
 for(const el of target.querySelectorAll('g')){
  el.onpointerenter=el.onfocus=el.onclick=()=>info.textContent=el.getAttribute('aria-label');
  el.onblur=()=>info.textContent=base;
 }
 target.onpointerleave=()=>info.textContent=base;
}
function showPost(r){
 const box=$('focusCard');box.hidden=!r;if(!r){box.replaceChildren();return}
 focused=r.code;
 for(const lane of $('board').querySelectorAll('button.lane'))lane.setAttribute('aria-pressed',String(lane.dataset.code===r.code));
 const detail=[r.owner?'@'+r.owner:'',r.kind,r.code,r.weekday,r.date,r.time?r.time+' UTC':'',r.artist?'Artist · '+r.artist:'',r.song?'Track · '+r.song:'',r.partner?'Paid partnership · '+r.partner:''].filter(Boolean);
 box.innerHTML='<div class="row"><h3>'+esc(r.title)+'</h3>'+(sample?'': '<a href="'+esc(r.url)+'" target="_blank" rel="noopener noreferrer">Open on Instagram ↗</a>')+'</div><div id="detailsInfo">'+esc(detail.join('  ·  '))+'</div><div id="facts">'+metrics.map(k=>'<div><small>'+metricNames[k]+'</small><b>'+metricValue(r[k],k)+'</b></div>').join('')+'</div><p>'+esc(r.caption||'No caption')+'</p><small>'+esc(r.caption.includes(r.tags)?'':r.tags)+'</small>';
}
function drawBoard(k,visible){
 let limit=Number($('limit').value)||filtered.length;
 chartRows=filtered.slice().sort((a,b)=>k==='date'?b.date.localeCompare(a.date):(b[k]??-1)-(a[k]??-1)||b.date.localeCompare(a.date)).slice(0,limit);
 let max=Object.fromEntries(visible.map(c=>[c,highest(filtered.map(r=>r[c]))]));
 const board=$('board');board.style.setProperty('--n',visible.length);
 board.innerHTML=chartRows.length?'<div class="lane keyrow"><span class="postName">Post · '+chartRows.length+' of '+filtered.length+'</span>'+visible.map(c=>'<button class="key" data-rank="'+c+'" style="--tint:'+palette[c]+'">'+metricNames[c]+(c===k?' ↓':'')+'</button>').join('')+'</div>'+chartRows.map((r,i)=>'<button class="lane" data-code="'+esc(r.code)+'"><span class="postName" title="'+esc(r.title)+'"><b>'+(i+1)+'. '+esc(r.title)+'</b><small>'+esc([r.kind,r.date].filter(Boolean).join(' · '))+'</small></span>'+visible.map(c=>'<span aria-label="'+metricNames[c]+' '+metricValue(r[c],c)+'">'+metricValue(r[c],c)+bar(r[c],max[c],c)+'</span>').join('')+'</button>').join(''):'<div class="muted">No matching posts.</div>';
 showPost(chartRows.find(r=>r.code===focused)||chartRows[0]);
}
$('board').onclick=e=>{
 const btn=e.target.closest('button');if(!btn)return;
 if(btn.dataset.rank){$('metric').value=btn.dataset.rank;focused='';$('board').scrollTop=0;dashboard();return}
 showPost(items.get(btn.dataset.code));
 if($('focusCard').getBoundingClientRect().bottom>innerHeight)$('focusCard').scrollIntoView({block:'nearest'});
};
function dashboard(){
 if(!items.size){activeMetric='';chartRows=[];focused='';$('metric').replaceChildren();$('aggregate').value='average';$('dimension').value='tags';$('period').value='auto';$('limit').value='10';for(const id of ['timeline','board','focusCard','report','breakdown'])$(id).replaceChildren();return}
 const visible=metrics.filter(k=>filtered.some(r=>r[k]!=null));
 if(!visible.length)visible.push(...countFields);
 const chosen=$('metric').value;
 $('metric').replaceChildren(...[...visible,'posts'].map(k=>new Option(metricNames[k],k)));
 if(visible.includes(chosen)||chosen==='posts')$('metric').value=chosen;
 if(filtered.length&&!filtered.some(r=>visible.some(k=>r[k]!=null)))$('metric').value='posts';
 const k=activeMetric=$('metric').value;
 const values=filtered.map(r=>r[k]).filter(v=>v!=null);
 const isCount=k==='posts';
 const dates=filtered.map(r=>r.date).filter(Boolean).sort();
 const range=dates.length?dates[0]+' – '+dates.at(-1):'No dates';
 $('heading').textContent=sample?'Performance · sample data':'Performance overview';
 $('aggregate').hidden=isCount;
 $('aggregate').querySelector('[value="sum"]').disabled=isRate(k);
 if(isRate(k)&&$('aggregate').value==='sum')$('aggregate').value='average';
 const mode=isCount?'sum':$('aggregate').value;
 const summary=isCount?[['Posts',filtered.length],['Publishing days',new Set(dates).size]]:[['Reported',values.length+' / '+filtered.length],['Average',metricValue(average(values),k)],['Median',metricValue(median(values),k)],['Highest',metricValue(values.length?highest(values):null,k)]];
 $('report').innerHTML='<span>'+range+'</span>'+summary.map(([a,b])=>'<span>'+a+' <b>'+b+'</b></span>').join('');
 drawTime(k,mode);drawGroups(k,mode);drawBoard(isCount?'date':k,visible);
}
for(const id of ['metric','period','dimension','aggregate','limit'])$(id).onchange=()=>{if(id==='metric'){focused='';$('board').scrollTop=0}dashboard()};
$('clearFilters').onclick=()=>{resetFilters();render()};
$('print').onclick=()=>window.print();
let lastWidth=0;
new ResizeObserver(entries=>{
 const w=entries[0].contentRect.width;
 if(w&&w!==lastWidth&&activeMetric){lastWidth=w;drawTime(activeMetric,activeMetric==='posts'?'sum':$('aggregate').value)}
}).observe($('timeline'));

function resetFilters(){
 $('startDate').value='';$('endDate').value='';focused='';
 $('find').value='';$('type').replaceChildren(new Option('All formats',''),...[...new Set([...items.values()].map(r=>r.kind))].sort().map(k=>new Option(k,k)));
 $('sort').value='date';page=0;
}
function render(){
 const active=items.size>0;
 $('profileBox').hidden=active;$('mode').hidden=!sample;$('empty').hidden=active;$('library').hidden=$('actions').hidden=!active;
 const query=$('find').value.trim().toLowerCase(),type=$('type').value,sort=$('sort').value;
 const from=$('startDate').value,to=$('endDate').value;
 filtered=[...items.values()].filter(r=>(!from||r.date>=from)&&(!to||(r.date&&r.date<=to))&&(!type||r.kind===type)&&[r.caption,r.title,r.tags,r.code,r.owner,r.song,r.artist,'@'+r.owner].join(' ').toLowerCase().includes(query));
 filtered.sort((a,b)=>sort==='date'||sort==='title'?(sort==='title'?a.title.localeCompare(b.title):b.date.localeCompare(a.date)):(b[sort]??-1)-(a[sort]??-1));
 $('stats').replaceChildren();
 for(let k of ['total',...countFields]){
  let vals=filtered.map(r=>r[k]).filter(n=>n!=null);
  let box=document.createElement('div');box.className='card';box.style.setProperty('--tint',palette[k]||'white');box.textContent=k==='total'?'Matching posts':labels[k];
  let total=document.createElement('strong');total.textContent=fmt(k==='total'?filtered.length:vals.length?vals.reduce((a,b)=>a+b,0):null);
  box.append(total);const msg=document.createElement('small');msg.textContent=k==='total'?filtered.filter(r=>r.kind==='Reel').length+' Reels':vals.length+' of '+filtered.length+' reported';box.append(msg);$('stats').append(box);
 }
 dashboard();$('rows').replaceChildren();let start=page*50,end=Math.min(filtered.length,start+50);
 for(const r of filtered.slice(start,end)){
  const tr=$('rows').insertRow();
  for(let k of display){
   let cell=tr.insertCell();
   if(k==='title'){
    const a=document.createElement(sample?'b':'a');a.textContent=r.title;a.title=r.caption;
    if(!sample){a.href=r.url;a.target='_blank';a.rel='noopener noreferrer'}
    const sub=document.createElement('small');sub.textContent=[r.kind,r.owner?'@'+r.owner:'',sample?'Example':r.code].filter(Boolean).join(' · ');cell.append(a,sub);
   }else{cell.textContent=typeof r[k]==='number'?metricValue(r[k],k):r[k]||'—';cell.title=cell.textContent}
  }
 }
 $('count').textContent=filtered.length?(start+1)+'–'+end+' of '+filtered.length+' matching • '+items.size+' in library':'No matching posts';
 $('prev').disabled=!page;$('next').disabled=end>=filtered.length;$('save').disabled=!filtered.length;
}
async function load(files){
 let updated=0,skipped=0,added=0,errors=[];
 for(const f of files){
  try{
   const rows=parse(await f.text());
   for(const obj of rows){
    const r=normalize(obj);if(!r){skipped++;continue}
    if(sample){items.clear();sample=false;dashboard()}
    if(items.has(r.code))updated++;else added++;
    items.set(r.code,r);
   }
  }catch(e){errors.push('Could not read '+f.name)}
 }
 $('notice').textContent=[added+' added',updated+' updated',skipped+' skipped',...errors,...(!added&&!updated?['Include the post URL or shortcode in the export.']:[])].join(' · ');
 $('guide').open=!items.size;resetFilters();render();
}
$('open').onclick=$('more').onclick=()=>$('file').click();
$('file').onchange=async e=>{await load([...e.target.files]);e.target.value=''};
document.ondragover=e=>e.preventDefault();document.ondrop=e=>{e.preventDefault();load([...e.dataTransfer.files])};
$('demo').onclick=()=>{
 sample=true;
 for(const [i,[caption,videoPlayCount,likesCount,commentsCount,sharesCount,type,videoDuration]] of [
 ['Three ways to frame a sunset\n#photography #light',12400,834,39,26,'Reel',28],
 ['A walk through the flower market\n#travel',35200,2301,87,null,'Reel',36],
 ['Behind the scenes at the studio',null,415,18,3,'Sidecar',null],
 ['How to capture motion\n#photography',6400,null,0,10,'Reel',17]
 ].entries()){
  let r=normalize({shortCode:'Demo'+i,ownerUsername:'sample.studio',caption,videoPlayCount,likesCount,commentsCount,sharesCount,type,videoDuration,timestamp:'2026-03-'+(24-i)});
  items.set(r.code,r)
 }
 for(let i=0;i<23;i++){
  let n=(i*19+12)%29+1;
  const title=['Night photography','Streets in motion','Golden hour portraits','Postcards from the coast','A day in the studio','The camera in my bag','Shooting through glass','City lights'][i%8];
  const caption=title+' · Part '+(1+Math.floor(i/8))+'\n'+['#photography #city','#portrait #light','#travel #coast','#studio #photography','#travel #city'][i%5];
  let r=normalize({ownerUsername:'sample.studio',shortCode:'Sample'+i,caption,timestamp:new Date(Date.UTC(2026,2,20-i,9+(i*3)%12,30)).toISOString(),type:'Reel',videoPlayCount:n*1210,videoViewCount:n*985,likesCount:n*(40+i*3),commentsCount:n*3+i,sharesCount:i%7===0?null:n+2*i,videoDuration:9+(i*19)%102,musicInfo:{song_name:['Harbour lights','After midnight','Original audio'][i%3],artist_name:'Example Studio'},paidPartnership:i%6===0});items.set(r.code,r)
 }
 $('notice').textContent='Fictional sample data. Import a file to replace it.';$('guide').open=false;resetFilters();render();
};
$('reset').onclick=()=>{profile.value='';profile.oninput();items.clear();sample=false;$('notice').textContent='';$('guide').open=true;resetFilters();render()};
for(const k of ['date','plays','views','likes','comments','shares','duration','title'])$('sort').add(new Option(k==='date'?'Newest first':k==='title'?'Title A–Z':k==='duration'?'Longest first':'Most '+labels[k].toLowerCase(),k));
for(const k of display){
 let th=document.createElement('th');th.textContent=labels[k];$('head').append(th);
}
for(const id of ['type','sort','find','startDate','endDate'])$(id).oninput=()=>{page=0;render()};
$('next').onclick=()=>{page++;render();document.querySelector('.scroll').scrollTop=0};
$('prev').onclick=()=>{page--;render();document.querySelector('.scroll').scrollTop=0};
const esc=x=>String(x).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g,'').slice(0,32767).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
// Excel workbooks are ZIP archives. Store the XML parts without compression
// so the exported report can run offline without a third-party ZIP library.
function excelArchive(parts) {
  const utf8 = new TextEncoder();
  const table = Uint32Array.from({length:256}, (_, value) => {
    for (let bit = 0; bit < 8; bit++)
      value = (value >>> 1) ^ (value & 1 ? 0xedb88320 : 0);
    return value;
  });
  const local = [], directory = [];
  let offset = 0;
  for (const [path, xml] of parts) {
    const name = utf8.encode(path), body = utf8.encode(xml);
    let crc = 0xffffffff;
    for (const b of body) crc = (crc >>> 8) ^ table[(crc ^ b) & 255];
    const header = new DataView(new ArrayBuffer(30));
    header.setUint32(0, 0x04034b50, true);
    header.setUint16(4, 20, true);
    header.setUint16(12, 33, true); // 1980-01-01
    header.setUint32(14, ~crc, true);
    header.setUint32(18, body.length, true);
    header.setUint32(22, body.length, true);
    header.setUint16(26, name.length, true);
    const entry = new DataView(new ArrayBuffer(46));
    entry.setUint32(0, 0x02014b50, true);
    entry.setUint16(4, 20, true);
    new Uint8Array(entry.buffer, 6, 26).set(new Uint8Array(header.buffer, 4));
    entry.setUint32(42, offset, true);
    local.push(header, name, body);
    directory.push(entry, name);
    offset += header.byteLength + name.length + body.length;
  }
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  end.setUint16(8, parts.size, true);
  end.setUint16(10, parts.size, true);
  end.setUint32(12, directory.reduce((n, item) => n + item.byteLength, 0), true);
  end.setUint32(16, offset, true);
  return new Blob([...local, ...directory, end], {
    type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  });
}

async function workbook(data,demo=false){
 const zip=new Map(),ns='http://schemas.openxmlformats.org/',doc=ns+'officeDocument/2006/relationships',sheet=ns+'spreadsheetml/2006/main';
 const put=(path,s)=>zip.set(path,'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'+s);
 const rels=rs=>'<Relationships xmlns="'+ns+'package/2006/relationships">'+rs.map(([t,p],i)=>'<Relationship Id="rId'+(i+1)+'" Type="'+doc+'/'+t+'" Target="'+esc(p)+'"'+(t==='hyperlink'?' TargetMode="External"':'')+'/>').join('')+'</Relationships>';
 put('[Content_Types].xml','<Types xmlns="'+ns+'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'+[['workbook','sheet.main'],['styles','styles'],['worksheets/sheet1','worksheet']].map(([path,key])=>'<Override PartName="/xl/'+path+'.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.'+key+'+xml"/>').join('')+'</Types>');
 put('_rels/.rels',rels([['officeDocument','xl/workbook.xml']]));
 put('xl/workbook.xml','<workbook xmlns="'+sheet+'" xmlns:r="'+doc+'"><sheets><sheet name="'+(demo?'Sample data':'Instagram')+'" sheetId="1" r:id="rId1"/></sheets></workbook>');
 put('xl/_rels/workbook.xml.rels',rels([['worksheet','worksheets/sheet1.xml'],['styles','styles.xml']]));
 zip.set('xl/styles.xml',styles);
 const links=[],targets=[];
 function row(r,index){
  let n=index+1;
  return '<row r="'+n+'" ht="'+(index?44:29)+'" customHeight="1">'+cols.map(([key,label],i)=>{
   const addr=String.fromCharCode(65+i)+n;
   const link=index&&key==='url'&&!demo&&r.url;
   if(link){targets.push(['hyperlink',r.url]);links.push('<hyperlink ref="'+addr+'" r:id="rId'+targets.length+'"/>')}
   let v=index?(demo&&key==='url'?'':r[key]):label;
   const numeric=typeof v==='number',s=!index?1:2+((index-1)%2)*5+(link?1:numeric?(key==='duration'||isRate(key)?3:2):['title','caption','tags'].includes(key)?4:0);
   let c='<c r="'+addr+'" s="'+s+'"';
   return v==null||v===''?c+'/>':numeric?c+'><v>'+v+'</v></c>':c+' t="inlineStr"><is><t xml:space="preserve">'+esc(v)+'</t></is></c>';
  }).join('')+'</row>';
 }
 let widths=cols.map((c,i)=>'<col min="'+(i+1)+'" max="'+(i+1)+'" width="'+c[2]+'" customWidth="1"/>').join('');
 let body=row(null,0)+data.map((r,i)=>row(r,i+1)).join('');
 const formatBars=data.length?metrics.map((key,i)=>{
  let col=String.fromCharCode(65+cols.findIndex(c=>c[0]===key));
  return '<conditionalFormatting sqref="'+col+'2:'+col+(data.length+1)+'"><cfRule type="dataBar" priority="'+(i+1)+'"><dataBar minLength="0" maxLength="100"><cfvo type="num" val="0"/><cfvo type="max"/><color rgb="FF'+palette[key].slice(1).toUpperCase()+'"/></dataBar></cfRule></conditionalFormatting>';
 }).join(''):'';
 put('xl/worksheets/sheet1.xml','<worksheet xmlns="'+sheet+'" xmlns:r="'+doc+'"><sheetViews><sheetView workbookViewId="0" showGridLines="0"><pane xSplit="1" ySplit="1" topLeftCell="B2" activePane="bottomRight" state="frozen"/></sheetView></sheetViews><cols>'+widths+'</cols><sheetData>'+body+'</sheetData><autoFilter ref="A1:U'+Math.max(2,data.length+1)+'"/>'+formatBars+(links.length?'<hyperlinks>'+links.join('')+'</hyperlinks>':'')+'</worksheet>');
 if(targets.length)put('xl/worksheets/_rels/sheet1.xml.rels',rels(targets));
 return excelArchive(zip);
}
const styles="<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n<styleSheet xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\"><numFmts count=\"2\"><numFmt numFmtId=\"164\" formatCode=\"#,##0\"/><numFmt numFmtId=\"165\" formatCode=\"0.00\"/></numFmts><fonts count=\"4\"><font><sz val=\"11\"/><color theme=\"1\"/><name val=\"Calibri\"/><family val=\"2\"/><scheme val=\"minor\"/></font><font><b/><sz val=\"11\"/><color rgb=\"FFFFFFFF\"/><name val=\"Calibri\"/><family val=\"2\"/><scheme val=\"minor\"/></font><font><sz val=\"11\"/><color rgb=\"FF1C2740\"/><name val=\"Calibri\"/><family val=\"2\"/><scheme val=\"minor\"/></font><font><u/><sz val=\"11\"/><color rgb=\"FF5142BE\"/><name val=\"Calibri\"/><family val=\"2\"/><scheme val=\"minor\"/></font></fonts><fills count=\"5\"><fill><patternFill patternType=\"none\"/></fill><fill><patternFill patternType=\"gray125\"/></fill><fill><patternFill patternType=\"solid\"><fgColor rgb=\"FF33296D\"/><bgColor indexed=\"64\"/></patternFill></fill><fill><patternFill patternType=\"solid\"><fgColor rgb=\"FFFFFFFF\"/><bgColor indexed=\"64\"/></patternFill></fill><fill><patternFill patternType=\"solid\"><fgColor rgb=\"FFF1F3FC\"/><bgColor indexed=\"64\"/></patternFill></fill></fills><borders count=\"1\"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count=\"1\"><xf numFmtId=\"0\" fontId=\"0\" fillId=\"0\" borderId=\"0\"/></cellStyleXfs><cellXfs count=\"12\"><xf numFmtId=\"0\" fontId=\"0\" fillId=\"0\" borderId=\"0\" xfId=\"0\"/><xf numFmtId=\"0\" fontId=\"1\" fillId=\"2\" borderId=\"0\" xfId=\"0\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"left\" vertical=\"center\" indent=\"1\"/></xf><xf numFmtId=\"0\" fontId=\"2\" fillId=\"3\" borderId=\"0\" xfId=\"0\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"left\" vertical=\"center\" indent=\"1\"/></xf><xf numFmtId=\"0\" fontId=\"3\" fillId=\"3\" borderId=\"0\" xfId=\"0\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"left\" vertical=\"center\" indent=\"1\"/></xf><xf numFmtId=\"164\" fontId=\"2\" fillId=\"3\" borderId=\"0\" xfId=\"0\" applyNumberFormat=\"1\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"right\" vertical=\"center\" indent=\"1\"/></xf><xf numFmtId=\"165\" fontId=\"2\" fillId=\"3\" borderId=\"0\" xfId=\"0\" applyNumberFormat=\"1\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"right\" vertical=\"center\" indent=\"1\"/></xf><xf numFmtId=\"0\" fontId=\"2\" fillId=\"3\" borderId=\"0\" xfId=\"0\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"left\" vertical=\"center\" indent=\"1\" wrapText=\"1\"/></xf><xf numFmtId=\"0\" fontId=\"2\" fillId=\"4\" borderId=\"0\" xfId=\"0\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"left\" vertical=\"center\" indent=\"1\"/></xf><xf numFmtId=\"0\" fontId=\"3\" fillId=\"4\" borderId=\"0\" xfId=\"0\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"left\" vertical=\"center\" indent=\"1\"/></xf><xf numFmtId=\"164\" fontId=\"2\" fillId=\"4\" borderId=\"0\" xfId=\"0\" applyNumberFormat=\"1\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"right\" vertical=\"center\" indent=\"1\"/></xf><xf numFmtId=\"165\" fontId=\"2\" fillId=\"4\" borderId=\"0\" xfId=\"0\" applyNumberFormat=\"1\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"right\" vertical=\"center\" indent=\"1\"/></xf><xf numFmtId=\"0\" fontId=\"2\" fillId=\"4\" borderId=\"0\" xfId=\"0\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"left\" vertical=\"center\" indent=\"1\" wrapText=\"1\"/></xf></cellXfs><cellStyles count=\"1\"><cellStyle name=\"Normal\" xfId=\"0\" builtinId=\"0\"/></cellStyles><dxfs count=\"0\"/><tableStyles count=\"0\" defaultTableStyle=\"TableStyleMedium9\" defaultPivotStyle=\"PivotStyleLight16\"/></styleSheet>";
$('save').onclick=async()=>{
 const a=document.createElement('a');a.href=URL.createObjectURL(await workbook(filtered,sample));a.download=(sample?'Sample-':'')+'Instagram-'+new Date().toISOString().slice(0,10)+'.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
};
const preloaded = $('preloaded').textContent;
if (preloaded !== '[]') {
  load([new File([preloaded], 'snapshot.json', {type:'application/json'})]);
}
</script>
</html>
'''


if __name__ == "__main__":
    main()
