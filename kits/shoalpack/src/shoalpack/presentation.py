"""A static index with zero external assets; all names are validated first."""

from html import escape
import re


def size(n):
    if n >= 1048576:
        return f"{n / 1048576:.2f} MiB"
    return f"{n / 1024:.1f} KiB"


def markdown_text(text):
    return re.sub(r"([\\\x60*_{}\[\]()<>#.!|&~+\-])", r"\\\1", text)


def front_matter(manifest):
    title = manifest["label"]
    projects = manifest["projects"]
    total = sum(p["bytes"] for p in projects)
    files = sum(p["files"] for p in projects)
    md = [
        "# " + markdown_text(title), "",
        f"{len(projects)} projects · {files} files · {size(total)}", "",
        "[Browse offline / 离线浏览](index.html) · [Manifest / 清单](MANIFEST.json) · [SHA-256](SHA256SUMS)", "",
        "Each folder in sources/ is a standalone snapshot. Read its README and LICENSE before use. "
        "The collection omits Git history. Keep the original license when redistributing.", "",
        "sources/ 下每个目录均为独立源码快照，不含 Git 历史。请先阅读各自说明和许可，分发时保留原始许可证。", "",
        "| Project / 项目 | Revision / 提交 | Files / 文件 | Size / 大小 | Docs / 说明 |",
        "|---|---|---:|---:|---|",
    ]
    rows = []
    for p in projects:
        project = p["name"]
        root = "sources/" + project + "/"
        zh_md = f" · [中文]({root}README.zh-CN.md)" if p["chinese"] else ""
        zh = f'<a href="{root}README.zh-CN.md" lang="zh-CN">中文</a>' if p["chinese"] else ""
        md.append(f"| [{markdown_text(project)}]({root}README.md) | {p['commit'][:12]} | {p['files']} | "
                  + size(p["bytes"]) + f" | [LICENSE]({root}LICENSE){zh_md} |")
        ci = '<span class="ci">CI</span>' if p["ci"] else ""
        rows.append(f"""
        <article data-name="{project}" data-files="{p['files']}" data-bytes="{p['bytes']}">
          <div class="unit"><div class="line"><a href="{root}README.md">{project}</a>{ci}</div>
          <code title="{p['commit']}">{p['commit']}</code></div>
          <div class="measures"><span>{p['files']:,} <i data-zh="个文件">files</i></span><b>{size(p['bytes'])}</b></div>
          <nav><a href="{root}README.md">README</a>{zh}<a href="{root}LICENSE">LICENSE</a></nav>
        </article>""")
    md.extend(["", "Built with ShoalPack. Commit IDs record archive claims, not verified authorship.",
               "CI means a workflow file exists, not that it ran.", "",
               "由 ShoalPack 生成。提交号记录来源归档的声明，不能验证作者身份。CI 表示目录中存在工作流文件，并不代表已运行。", ""])
    page = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline';img-src data:;base-uri 'none'">
<title>""" + escape(title) + """ · ShoalPack</title>
<style>""" + STYLE + """</style>
</head>
<body>
<header><div class="wrap"><strong><svg width="35" height="31" aria-hidden="true" viewBox="0 0 35 31">
<path fill="#ffcf55" d="M0 8 17 0l18 8-18 8zM0 13l17 8 18-8v5l-18 8L0 18z"/>
<path fill="#ffcf55" d="M0 22l17 7 18-7v3l-18 6L0 25z"/></svg>ShoalPack</strong>
<div class="actions"><a href="MANIFEST.json" data-zh="清单">Manifest</a>
<a href="SHA256SUMS" download>SHA-256</a><button id="language">中文</button></div></div></header>
<main class="wrap">
<section class="title"><h1>""" + escape(title) + f"""</h1>
<p><b>{len(projects)}</b> <span data-zh="个项目">projects</span> · <b>{files:,}</b> <span data-zh="个文件">files</span> · <b>{size(total)}</b></p></section>
<section class="controls"><h2><span data-zh="源码索引">Source index</span> <small id="match" role="status"></small></h2>
<select id="order" aria-label="Order projects">
<option value="name" data-zh="项目名">Name</option>
<option value="bytes" data-zh="体积优先">Largest first</option>
<option value="files" data-zh="文件最多">Most files</option></select>
<label><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
<input id="search" type="search" placeholder="Name or commit" aria-label="Filter projects" autocomplete="off"></label></section>
<div id="items">""" + "".join(rows) + """</div>
<p id="empty" hidden data-zh="找不到匹配的项目，请尝试其他名称。">No matching projects. Try a different name.</p>
<footer><p data-zh="每个目录都是独立的源码快照，使用前请查看相应许可。CI 仅表示包含工作流文件。">Each folder is an independent snapshot. Read its license before use. CI denotes workflow files only.</p>
<p data-zh="提交号来自输入归档。校验和可发现文件变化，但不能证明发布者身份。">Commit IDs come from the supplied archives. Checksums detect changes, not publisher identity.</p></footer>
</main>
<script>
const nodes=Array.from(document.querySelectorAll('[data-zh]'),el=>[el,el.textContent]);
const language=document.querySelector('#language'),filter=document.querySelector('#search');
const order=document.querySelector('#order'),items=document.querySelector('#items');
const rows=Array.from(items.querySelectorAll('article'));
order.onchange=()=>{
  const key=order.value;
  const sorted=key==='name'?rows:rows.slice().sort((a,b)=>Number(b.dataset[key])-Number(a.dataset[key]));
  for(const row of sorted)items.append(row);
};
function translate(zh){
  document.documentElement.lang=zh?'zh-CN':'en';
  language.textContent=zh?'EN':'中文';
  for(const [el,name] of nodes)el.textContent=zh?el.dataset.zh:name;
  order.setAttribute('aria-label',zh?'排序':'Order projects');
  filter.placeholder=zh?'项目名或提交号':'Name or commit';
  filter.setAttribute('aria-label',filter.placeholder);
}
translate(navigator.language.startsWith('zh'));
language.onclick=()=>translate(document.documentElement.lang==='en');
filter.oninput=()=>{
  const text=filter.value.trim().toLowerCase();
  let visible=0;
  for(const row of rows){
    row.hidden=!row.dataset.name.toLowerCase().includes(text)&&!row.querySelector('code').textContent.includes(text);
    if(!row.hidden)visible++;
  }
  document.querySelector('#empty').hidden=visible!==0;
  document.querySelector('#match').textContent=text?visible+' / '+rows.length:'';
};
document.addEventListener('keydown',event=>{
  if(event.ctrlKey||event.altKey||event.metaKey)return;
  if(event.key==='/'&&document.activeElement!==filter){event.preventDefault();filter.focus();filter.select()}
  if(event.key==='Escape'&&document.activeElement===filter){filter.value='';filter.oninput();filter.blur()}
});
</script>
</body></html>
"""
    return "\n".join(md), page


STYLE = """
*{box-sizing:border-box}
body,h1,h2,p{margin:0}
body{color:#202e48;background:#fff;font:15px/1.55 system-ui,"Segoe UI",sans-serif}
.wrap{width:min(1120px,90%);margin:auto}
header{background:#182c4d;color:white}
header .wrap,header strong,.actions,.title,.controls,.line,.measures,nav,label{display:flex;align-items:center;justify-content:space-between;gap:14px}
header .wrap{min-height:72px}
header strong{font-size:21px;letter-spacing:-.6px;gap:10px}
.actions{gap:24px;font-size:14px}
a{color:#164dac;text-decoration:none;font-weight:560}
a:hover{text-decoration:underline;text-underline-offset:4px}
.actions a{color:white}
button{font:inherit;cursor:pointer;border:1px solid #77859c;border-radius:6px;color:inherit;padding:5px 12px;background:transparent}
button:hover{background:#283e60}
a:focus-visible,button:focus-visible,select:focus-visible,label:focus-within{outline:3px solid #e9a316;outline-offset:4px}
.title{padding:48px 0 37px;align-items:start;flex-wrap:wrap;border-bottom:3px solid}
h1{font-size:clamp(32px,4vw,51px);letter-spacing:-1.8px;font-weight:720;line-height:1.18;overflow-wrap:anywhere}
.title p{font-size:16px;color:#586c83;align-self:end;padding-bottom:5px;font-variant-numeric:tabular-nums}
.title b{color:#202e48}
h2{font-size:20px;letter-spacing:-.45px}
.controls{padding:21px 0}
.controls h2{margin-right:auto}
.controls small{font-size:14px;color:#586c83;white-space:nowrap}
select{border:1px solid #bfcbd8;color:#202e48;background:white;font:inherit;height:40px;padding:0 8px;border-radius:7px;cursor:pointer}
label{justify-content:start;border:1px solid #bfcbd8;padding:3px 10px;border-radius:7px;width:275px;max-width:52%;gap:9px;color:#516581}
label svg{flex:none}
input{font:inherit;min-width:0;width:100%;border:0;outline:0;min-height:32px;color:inherit}
article{display:grid;grid-template-columns:minmax(0,1fr) minmax(170px,22%) minmax(228px,24%);align-items:center;gap:34px;padding:19px 0;border-top:1px solid #d8dee6}
article[hidden]{display:none}
.line{gap:11px;justify-content:start;flex-wrap:wrap}
.line a{font-size:19px;font-weight:650;color:#162c4d;overflow-wrap:anywhere}
.ci{font:600 12px/1.5 monospace;background:#ffe9ae;padding:0 6px;border-radius:3px}
code{display:block;color:#64768a;font:13px/1.6 Consolas,monospace;overflow-wrap:anywhere;margin-top:5px}
.measures{font-size:14px;font-variant-numeric:tabular-nums;color:#526680}
.measures b{color:#202e48;font-weight:550}
i{font-style:normal}
nav{justify-content:end;gap:19px;font-size:14px}
footer{border-top:2px solid #202e48;padding:24px 0 46px;color:#586c83;font-size:14px}
footer p+p{margin-top:4px}
#empty{padding:32px 0 56px}
@media(max-width:920px){
 article{grid-template-columns:minmax(0,1fr) 210px;gap:8px 28px}
 nav{grid-column:2}.unit{grid-row:1/3}.measures{justify-content:end}
 .title{padding:32px 0 22px}
}
@media(max-width:660px){
 .wrap{width:calc(100% - 34px)}
 article{display:block}.measures,nav{justify-content:start;gap:17px;margin-top:10px}
 header .wrap{flex-wrap:wrap;padding-block:13px;gap:10px}
 .actions{gap:14px;font-size:13px}
 .title p{font-size:14px}h1{letter-spacing:-1px}
 h2{font-size:17px}
 input{font-size:14px}label{padding-inline:6px;gap:4px}
 .line a{font-size:18px}
 .controls{flex-wrap:wrap;gap:12px;padding:15px 0}
 label{width:100%;max-width:none}
 select{font-size:14px;height:36px}
}
@media(max-width:420px){header .wrap{display:block}.actions{justify-content:start;margin-top:10px}header strong{justify-content:start}.actions button{margin-left:auto}code{font-size:12px}.controls{gap:7px}}
@media print{header,.controls{display:none}article{break-inside:avoid}nav{color:black}}
"""
