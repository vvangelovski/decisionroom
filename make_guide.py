"""Render the checked Markdown as a single local document. Build dependency is Markdown."""

import base64
import re
from html import escape
from pathlib import Path

import markdown

root = Path(__file__).resolve().parent
icon = "data:image/svg+xml;base64," + base64.b64encode(
    (root / "decisionroom/icon.svg").read_bytes()
).decode("ascii")
nav = []
content = []
for i, path in enumerate([root / "README.md", *sorted((root / "docs").glob("*.md"))]):
    text = path.read_text()
    if i == 0:
        text = text[text.index("# Decisionroom") :]
    title = text.splitlines()[0][2:]
    nav.append(f'<a href="#page{i}"><span>{i:02}</span> {escape(title)}</a>')
    for j, other in enumerate(sorted((root / "docs").glob("*.md")), 1):
        text = text.replace("docs/" + other.name, f"#page{j}")
    parts = re.split(r"(?=^## )", text, flags=re.M)
    sections = []
    for j, part in enumerate(parts):
        body = markdown.markdown(part, extensions=["fenced_code", "tables", "sane_lists"])
        body = body.replace("<table>", '<div class="scroll"><table>').replace(
            "</table>", "</table></div>"
        )
        sections.append(f'<section id="p{i}s{j}">{body}</section>')
    content.append(
        f'<article id="page{i}"><div class="eyebrow">CHAPTER {i:02}</div>{"".join(sections)}</article>'
    )
html = (
    """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Decisionroom · Developer handbook</title><link rel="icon" type="image/svg+xml" href="__ICON__">
<style>
*{box-sizing:border-box}body{margin:0;display:grid;grid-template-columns:305px minmax(0,1fr);background:#f8fafb;color:#192e40;font:16px/1.65 system-ui}aside{position:sticky;top:0;height:100vh;overflow:auto;background:#132d3e;color:white;padding:36px 24px}aside b{font-size:22px;letter-spacing:-.7px}aside b{display:flex;align-items:center;gap:10px}aside p{color:#b4cbd7;margin-top:3px;font-size:14px}input{width:100%;padding:12px;border-radius:7px;border:none;font:inherit}nav a{color:#e2ebef;display:flex;gap:10px;padding:11px 5px;font-size:14px;text-decoration:none}nav a:hover,nav a:focus{background:#284c5f}nav span,.eyebrow{color:#72e1bd;font:600 13px/1.8 monospace;letter-spacing:1px}main{width:min(100%,960px);padding:0 clamp(20px,5vw,76px) 80px;margin:auto;overflow-wrap:anywhere}article{padding-top:48px}.eyebrow{color:#117561}h1,h2{line-height:1.2;letter-spacing:-.6px}h1{font-size:clamp(32px,4vw,48px);margin:.3em 0 .6em}h2{margin:1.65em 0 .5em;font-size:25px}a{color:#006451}pre{position:relative;background:#142936;color:#ddf6ed;overflow:auto;border-radius:10px;padding:36px 20px 18px;font:14px/1.65 monospace}p code,li code{background:#deeee9;padding:2px 4px;border-radius:3px}button{position:absolute;top:6px;right:8px;padding:5px 10px;border:none;background:#335264;border-radius:5px;color:white;cursor:pointer}.scroll{overflow-x:auto}table{border-collapse:collapse;min-width:100%;font-size:14px}td,th{padding:11px;text-align:left;vertical-align:top;border:1px solid #d8e2e6}th{background:#e3efeb}td:first-child{font-weight:600}section{scroll-margin-top:28px}#status{font-size:13px;min-height:1.8em;color:#8edeca}
@media(max-width:780px){body{display:block}aside{height:auto;position:static;padding:16px 22px}nav{display:grid;grid-template-columns:1fr 1fr}nav a{padding:6px 0;font-size:12px}article{padding-top:26px}main{max-width:100%}pre{font-size:12px}}
@media print{aside,button{display:none}body{display:block}pre{color:black;white-space:pre-wrap}article{break-before:page}article:first-child{break-before:auto}}
</style><aside><b><img src="__ICON__" alt="" width="36" height="36">Decisionroom</b><p>Developer handbook · Python 3.12+</p><input type="search" id="search" placeholder="Search topics and code" aria-label="Search"><div id="status" role="status"></div><nav>"""
    + "".join(nav)
    + """</nav></aside><main>"""
    + "".join(content)
    + """</main>
<script>
const search=document.getElementById('search'),articles=[...document.querySelectorAll('article')];
function filter(){const q=search.value.toLowerCase().trim();let total=0;for(const a of articles){
 const parts=[...a.querySelectorAll('section')],all=!q||parts[0].textContent.toLowerCase().includes(q);
 for(const s of parts){s.hidden=!all&&!s.textContent.toLowerCase().includes(q);if(!s.hidden)total++}
 a.hidden=parts.every(s=>s.hidden);parts[0].hidden=false}
 document.getElementById('status').textContent=q?total+' matching sections':'Offline edition · M40';
 if(q)window.scrollTo(0,0)}
search.oninput=filter;filter();
document.querySelectorAll('a').forEach(a=>a.onclick=()=>{search.value='';filter()});
document.querySelectorAll('pre').forEach(p=>{let b=document.createElement('button');b.textContent='Copy';b.onclick=async()=>{let code=p.querySelector('code');try{await navigator.clipboard.writeText(code.textContent);b.textContent='Copied'}catch{let r=document.createRange();r.selectNodeContents(code);let sel=window.getSelection();sel.removeAllRanges();sel.addRange(r);b.textContent='Selected'}setTimeout(()=>b.textContent='Copy',1600)};p.append(b)});
</script></html>"""
)
(root / "decisionroom-handbook.html").write_text(html.replace("__ICON__", icon))
