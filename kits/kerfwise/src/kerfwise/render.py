"""Self-contained SVG & print sheet. No network, scripts, external fonts or raster assets."""

from __future__ import annotations

from html import escape as esc
from unicodedata import east_asian_width

from .model import SCALE, Job, fmt

INK = "#143936"
GREEN = "#156458"
RUST = "#ae3d20"
PAPER = "#faf8f0"
SAGE = "#e0ebe5"
GOLD = "#f4c569"
MUTED = "#4e6762"
WIDTH = 1120
FONTS = "Segoe UI,Arial,Microsoft YaHei,sans-serif"
PART_COLORS = ("#176758", "#22786b", "#245668", "#376d80")


def _ticks(s: str) -> int:
    a, _, b = s.partition(".")
    return int(a) * SCALE + int(b.ljust(6, "0"))


def _short(s: str, columns: int) -> str:
    size = 0
    for i, char in enumerate(s):
        size += 2 if east_asian_width(char) in "WF" else 1
        if size > columns:
            return s[:i] + "…"
    return s


def _coordinate(value: int, longest: int) -> str:
    # Do not thicken narrow kerfs or short trims for visibility.
    q, r = divmod(value * WIDTH * 10**15 // longest, 10**15)
    return f"{q}.{r:015d}".rstrip("0").rstrip(".")


def _defs() -> str:
    return f"""<defs>
      <pattern id="save" width="10" height="10" patternUnits="userSpaceOnUse">
        <rect width="10" height="10" fill="{GOLD}"/>
        <path d="M-1 1 L1 -1 M0 10 L10 0 M9 11 L11 9" stroke="#dfa954" stroke-width="1.5"/>
      </pattern>
      <pattern id="discard" width="8" height="8" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill="#f5dfd3"/>
        <path d="M0 0 L8 8 M8 0 L0 8" stroke="#d29275" stroke-width="1"/>
      </pattern>
    </defs>"""


def _text(x, y, s, size=18, color=INK, weight=500, anchor="start") -> str:
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{esc(str(s))}</text>'
    )


def _mark() -> str:
    return (
        '<g transform="translate(50,34)">'
        f'<path fill="{INK}" d="M0 0h14v32H0z M18 0h24L18 24z"/>'
        f'<path fill="{RUST}" d="M22 32L42 12v20z"/></g>'
    )


class Sheet:
    def __init__(self, job: Job, plan: dict):
        self.job = job
        self.plan = plan
        self.zh = plan["lang"] == "zh"
        self.longest = max(_ticks(b["length"]) for b in plan["bars"])
        self.total = plan["totals"]

    def t(self, en: str, zh: str) -> str:
        return zh if self.zh else en

    def proof(self) -> str:
        if self.plan["status"] == "optimal":
            return self.t("Proven optimal", "已证最优")
        return self.t("Feasible · not proven optimal", "可行方案 · 未证最优")

    def kind(self, bar: dict) -> str:
        return self.t("NEW", "新料") if bar["kind"] == "new" else self.t("REMNANT", "余料")

    def balance(self, bar: dict) -> str:
        b = bar["balance"]
        terms = [
            (b["parts"], self.t("parts", "净料")),
            (b["kerf"], self.t("kerf", "锯缝")),
            (b["trim"], self.t("trim", "端留")),
            (b["saved"], self.t("saved", "留存")),
            (b["scrap"], self.t("scrap", "废尾")),
        ]
        return f"{bar['length']} = " + " + ".join(f"{n} {label}" for n, label in terms)

    def metrics(self) -> list[tuple[str, str]]:
        t, total = self.t, self.total
        return [
            (t("BARS / PARTS", "料条 / 成品"), f"{total['bars']} / {total['pieces']}"),
            (t("NEW STOCK", "新料总长"), total["new"]),
            (t("FINISHED", "成品总长"), total["parts"]),
            (t("KEPT", "余料留存"), total["saved"]),
            (t("LOST", "总损耗"), total["waste"]),
        ]

    def legend(self) -> list[tuple[str, str]]:
        t = self.t
        return [
            (GREEN, t("Part", "成品")),
            (RUST, t("Kerf", "锯缝")),
            ("url(#discard)", t("Trim / scrap", "端留 / 废尾")),
            ("url(#save)", t("Keep", "留存")),
        ]

    def map(self, bar: dict) -> str:
        """Coordinates use the same longest stock denominator on every bar."""
        scale = self.longest
        fragments = []

        def block(role: str, start: int, size: int, fill: str, title: str, label="", light=True):
            if not size:
                return
            left = _coordinate(start, scale)
            width = _coordinate(size, scale)
            fragments.append(
                f'<rect class="{role}" data-start="{fmt(start)}" data-length="{fmt(size)}" '
                f'x="{left}" y="0" width="{width}" height="52" fill="{fill}">'
                f"<title>{esc(title)}</title></rect>"
            )
            w = int(float(width))
            if w < 34 or not label:
                return
            center = float(left) + float(width) / 2
            label = _short(label, max(2, (w - 22) // 13))
            fragments.append(_text(center, 33, label, 19, "#fff" if light else INK, 700, "middle"))

        size = _ticks(bar["length"])
        first = self.job.trim_start
        last = self.job.trim_end
        block(
            "trim", 0, first, "url(#discard)", self.t("Start trim", "前端预留") + " " + fmt(first)
        )
        for i, cut in enumerate(bar["cuts"], 1):
            length = cut["length"]
            title = f"{i:02}  {cut['part_id']}  /  {length} {self.job.unit}"
            label = f"{i:02} · {length}" if _ticks(length) * WIDTH >= 145 * scale else f"{i:02}"
            block(
                "part",
                _ticks(cut["start"]),
                _ticks(length),
                PART_COLORS[(i - 1) % 4],
                title,
                label,
            )
            block(
                "kerf",
                _ticks(cut["end"]),
                _ticks(cut["kerf"]),
                RUST,
                self.t("Kerf", "锯缝") + " " + cut["kerf"],
            )
        for role in ("saved", "scrap"):
            text = bar["balance"][role]
            tail = _ticks(text)
            keep = role == "saved"
            label = (self.t("KEEP", "留存") if keep else self.t("SCRAP", "废尾")) + " " + text
            block(
                role,
                size - last - tail,
                tail,
                "url(#save)" if keep else "url(#discard)",
                label,
                label if tail * WIDTH >= 160 * scale else "",
                False,
            )
        block(
            "trim",
            size - last,
            last,
            "url(#discard)",
            self.t("End trim", "后端预留") + " " + fmt(last),
        )
        fragments.append(
            f'<path d="M0 56v6 M{_coordinate(size, scale)} 56v6" stroke="{INK}" stroke-width="2"/>'
        )
        return "".join(fragments)

    def svg(self) -> str:
        t, job = self.t, self.job
        height = 359 + 177 * len(self.plan["bars"])
        title = t("Cut atlas", "切料总览") + " · " + job.name
        body = [
            (
                f'<svg xmlns="http://www.w3.org/2000/svg" width="1220" height="{height}" '
                f'viewBox="0 0 1220 {height}" role="img" aria-labelledby="atlas-title atlas-desc" '
                f'font-family="{FONTS}">'
            ),
            f'<title id="atlas-title">{esc(title)}</title>',
            '<desc id="atlas-desc">' + self.guide() + "</desc>",
            _defs(),
            f'<rect width="1220" height="{height}" fill="{PAPER}"/>',
            _mark(),
            _text(108, 59, "KERFWISE", 24, INK, 800),
            _text(265, 59, t(" /   CUT ATLAS", " /   切料总览"), 18, MUTED, 600),
            _text(
                1170,
                58,
                self.proof(),
                20,
                GREEN if self.plan["status"] == "optimal" else RUST,
                700,
                "end",
            ),
            _text(50, 122, _short(job.name, 37), 39, INK, 750),
            _text(1170, 121, job.unit, 26, RUST, 700, "end"),
            f'<rect x="50" y="149" width="1120" height="88" fill="{INK}" rx="7"/>',
        ]
        for i, (label, value) in enumerate(self.metrics()):
            x = 69 + 224 * i
            body.append(_text(x, 178, label, 15, "#b6d8ce", 650))
            body.append(_text(x, 216, value, min(28, 295 // len(value)), "#fff", 700))
        for (color, label), x in zip(self.legend(), (50, 165, 278, 468), strict=True):
            body.append(f'<rect x="{x}" y="263" width="19" height="14" fill="{color}"/>')
            body.append(_text(x + 28, 276, label, 16, MUTED, 600))
        scale = t("COMMON SCALE", "统一比例") + "   /   " + fmt(self.longest) + " " + job.unit
        body.append(_text(1170, 276, scale, 16, MUTED, 600, "end"))
        for i, bar in enumerate(self.plan["bars"]):
            y = 301 + 177 * i
            label = self.kind(bar) + "   /   " + _short(bar["stock_id"], 22)
            body.extend(
                [
                    f'<g transform="translate(50,{y})"><title>{esc(bar["profile"])} / {esc(bar["stock_id"])}</title>',
                    '<path d="M0 0H1120" stroke="#bbccc5"/>',
                    _text(0, 37, bar["id"], 21, RUST, 750),
                    _text(88, 37, _short(bar["profile"], 24), 20, INK, 700),
                    _text(511, 37, label, 17, MUTED, 600),
                    _text(1120, 37, f"{bar['length']} {job.unit}", 20, INK, 700, "end"),
                    '<g transform="translate(0,53)">' + self.map(bar) + "</g>",
                    _text(
                        0, 144, self.balance(bar), min(16, 1300 // len(self.balance(bar))), MUTED
                    ),
                    _text(1120, 144, bar["offcut_id"] or "", 16, GREEN, 700, "end"),
                    "</g>",
                ]
            )
        body.extend(
            [
                f'<path d="M50 {height - 58}h1120" stroke="#bbccc5"/>',
                _text(50, height - 24, self.guide(), 15, MUTED, 500),
                _text(1170, height - 24, "KERFWISE     /     01", 14, INK, 700, "end"),
                "</svg>\n",
            ]
        )
        return "\n".join(body)

    def guide(self) -> str:
        return self.t(
            "Left origin · Dimensions govern, not screen or print size · Verify stock before cutting.",
            "原料左端为零点 · 按标注尺寸核对，不要在屏幕或纸上直接量取 · 切割前请核实实物。",
        )

    def _article(self, bar: dict) -> str:
        t = self.t
        heads = [
            t("Done", "勾选"),
            "№",
            t("Part", "成品编号"),
            t("Length", "净长"),
            t("Start", "起点"),
            t("End", "终点"),
            t("Kerf after", "后方锯缝"),
        ]
        labels = "".join(f'<th scope="col">{h}</th>' for h in heads)
        rows = []
        for i, cut in enumerate(bar["cuts"], 1):
            mark = cut["kerf"] if cut["saw"] else t("End", "到端")
            rows.append(
                f'<tr><td><input type="checkbox" aria-label="{bar["id"]} / {i}"></td>'
                f"<td>{i:02}</td><td>{esc(cut['part_id'])}</td><td><b>{cut['length']}</b></td>"
                f"<td>{cut['start']}</td><td>{cut['end']}</td><td>{mark}</td></tr>"
            )
        tag = bar["id"]
        keep = ""
        if bar["offcut_id"]:
            keep = (
                f"<aside>{t('LABEL &amp; KEEP', '贴签留存')} &nbsp; {bar['offcut_id']} "
                f" / {bar['balance']['saved']} {self.job.unit}</aside>"
            )
        return f"""<article>
<div class="heading"><h2><strong>{tag}</strong> {esc(bar["profile"])}</h2>
<b>{bar["length"]} {self.job.unit}</b></div>
<p class="source">{self.kind(bar)} &nbsp; / &nbsp; {esc(bar["stock_id"])}</p>
<svg viewBox="0 0 {WIDTH} 64" role="img" aria-label="{tag}" font-family="{FONTS}">
{self.map(bar)}</svg>
<div class="table"><table><thead><tr>{labels}</tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<footer><span>{self.balance(bar)}</span>{keep}</footer>
</article>"""

    def html(self) -> str:
        j, t = self.job, self.t
        title = t("Cut sheet", "切料工单") + " · " + j.name
        stats = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in self.metrics())
        notes = [
            f"{t('Blade', '锯缝')} {fmt(j.kerf)}",
            f"{t('End allowances', '两端预留')} {fmt(j.trim_start)} + {fmt(j.trim_end)}",
            f"{t('Keep ≥', '留存 ≥')} {fmt(j.save_at)}",
            f"{t('Separation passes', '分离锯次')} {self.total['saw_passes']}",
        ]
        hint = t(
            "Numbers on the strip follow the checklist. All bars share a scale. Marks are absolute; “End” means no closing cut.",
            "条内序号对应下方清单，所有料条比例相同。标注为绝对坐标，“到端”表示无需末次分离锯切。",
        )
        articles = "\n".join(self._article(bar) for bar in self.plan["bars"])
        return f"""<!doctype html>
<html lang="{"zh-Hans" if self.zh else "en"}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{esc(title)}</title><style>{CSS}</style></head>
<body><svg width="0" height="0" aria-hidden="true" style="position:absolute">{_defs()}</svg>
<main>
<header><div class="heading"><b class="brand">◩ &nbsp; KERFWISE &nbsp; / &nbsp; {t("CUT SHEET", "切料工单")}</b>
<span class="proof">{self.proof()}</span></div>
<h1>{esc(j.name)} <small>{j.unit}</small></h1>
<dl>{stats}</dl>
<p class="notes">{" &nbsp; · &nbsp; ".join(notes)}</p>
<p>{self.guide()}<br>{hint}</p></header>
{articles}
<div class="end">{t("Planning aid only · Not engineering or equipment guidance.", "仅作排料参考 · 不提供承重、施工或设备操作建议。")}</div>
</main></body></html>
"""


CSS = """
:root{font:16px/1.46 'Segoe UI',Arial,'Microsoft YaHei',sans-serif;color:#143936;
background:#e5ece7;font-variant-numeric:tabular-nums}
*{box-sizing:border-box}body{margin:0}main{max-width:1040px;margin:0 auto;padding:32px}
header,article{background:#fffefa;border:1px solid #c2cec7;border-radius:10px;
padding:28px 34px;margin:0 0 18px;overflow-wrap:anywhere}
.heading,footer{display:flex;justify-content:space-between;align-items:baseline;gap:1em}
.heading>b,.proof{flex-shrink:0}.brand{font-size:.93em;letter-spacing:.075em}
.proof{color:#156458;font-weight:700}h1,h2,p,dl,dd{margin:0}
h1{font-size:2.2em;line-height:1.25;margin:.6em 0}small{color:#ae3d20;font-size:.6em}
dl{display:grid;grid-template-columns:repeat(5,1fr);border-radius:5px;
background:#143936;color:white;margin:0 0 1.1em}
dl div{padding:1em}dt{font-size:.75em;font-weight:650;color:#c3dcd5}dd{font-size:1.33em;font-weight:700}
p{font-size:.86em;color:#4e6762}.notes{font-weight:700;margin-bottom:.4em;color:#143936}
h2{font-size:1.28em;line-height:1.3}strong{color:#ae3d20;margin-right:.65em}
.source{margin:.3em 0 1.2em}article svg{width:100%;display:block;margin:0 0 .5em}
.table{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:.94em}
th,td{padding:.52em;text-align:right;border-bottom:1px solid #d2dfd8;white-space:nowrap}
th{font-size:.84em;background:#e0ebe5}th:first-child,td:first-child{text-align:center;width:6%}
th:nth-child(2),td:nth-child(2){width:5%;color:#4e6762}
th:nth-child(3),td:nth-child(3){text-align:left;white-space:normal;width:33%;padding-left:1.45em}
input{width:1.12em;height:1.12em;accent-color:#156458;vertical-align:middle;cursor:pointer}
tr:has(:checked){background:#e8f5eb}tr:has(:checked) b{color:#156458}
footer{margin-top:1em;font-size:.86em;color:#4e6762;flex-wrap:wrap;gap:.5em}
aside{font-weight:700;color:#143936;background:#fae8bb;padding:.28em .65em;border-radius:4px}
.end{text-align:center;color:#4e6762;font-size:.83em}
@media screen and (max-width:760px){
main{padding:9px}header,article{padding:16px 12px}.heading{flex-wrap:wrap;gap:6px}
dl{grid-template-columns:1fr 1fr}dl div{padding:.65em}dd{font-size:1.1em}
h1{font-size:1.6em}h2{font-size:1.12em}table{font-size:.81em}td:nth-child(3){min-width:6.2em}}
@page{margin:13mm}
@media print{
:root{font-size:9.5pt;background:white;-webkit-print-color-adjust:exact;print-color-adjust:exact}
main{padding:0;max-width:none}header,article{padding:3.2mm;margin-bottom:3.2mm;
border-radius:0;break-inside:avoid}h1{font-size:1.8em}
dl div{padding:.6em}dd{font-size:1.1em}.table{overflow:visible}
th,td{padding:.32em}.source{margin-bottom:.65em}
thead{display:table-header-group}tr,footer{break-inside:avoid}
h2,.heading,.source,article svg{break-after:avoid}
}
"""
