"""Shared single-file HTML renderer for the AIDLC decks (slides, presenter tools, Studio shell).

Executed into a deck's build_html module namespace by deckkit.deck_html.install(). The deck
defines before install: D (its build_pptx module), ZH_TEXT_MAP, ZH_DEMO_TEXT_MAP,
ZH_DEMO_LAUNCHERS, REVEAL_ITEMS, DEMO_LAUNCHERS, LIVE_DEMO, STUDIO_JS, DECK_CSS (CSS
inserted after the terminal line styles; escape % as %%), DEFAULT_DEMO_JS (JS expression
using idx that picks the Studio demo for the D key), STUDIO_TITLE and DOC_TITLE
({'en': ..., 'zh': ...}).
"""
import base64, html, io, json, os, re
from PIL import Image
import qrcode

PX = 9525  # EMU per CSS px  (slide = 1280 x 720 px)
SVG_POINTS = {
    'rightArrow':'0,24 68,24 68,0 100,50 68,100 68,76 0,76',
    'leftArrow':'32,0 32,24 100,24 100,76 32,76 32,100 0,50',
    'downArrow':'24,0 76,0 76,62 100,62 50,100 0,62 24,62',
    'chevron':'0,0 82,0 100,50 82,100 0,100 18,50',
    'homePlate':'0,0 82,0 100,50 82,100 0,100',
}
FALLBACK = {
    'Inter Tight':'"Inter Tight","Segoe UI Variable Text","PingFang SC","Microsoft YaHei UI",-apple-system,BlinkMacSystemFont,sans-serif',
    'Segoe UI Variable Display':'"Inter Tight","Segoe UI Variable Display","PingFang SC","Microsoft YaHei UI",sans-serif',
    'Segoe UI Variable Text':'"Inter Tight","Segoe UI Variable Text","PingFang SC","Microsoft YaHei UI",sans-serif',
    'Calibri':'"Inter Tight","Segoe UI Variable Text",Calibri,"PingFang SC","Microsoft YaHei UI",sans-serif',
    'Consolas':'"Inconsolata",Consolas,"Cascadia Mono",monospace',
    'Inconsolata':'"Inconsolata",Consolas,"Cascadia Mono",monospace',
    'Plus Jakarta Sans':'"Inter Tight","Segoe UI Variable Text","Segoe UI",sans-serif',
    'Newsreader':'"Inter Tight","Segoe UI Variable Display",sans-serif',
    'JetBrains Mono':'"Inconsolata",Consolas,"Cascadia Mono",monospace',
    'Aptos Display':'"Inter Tight","Segoe UI Variable Display",sans-serif',
    'Aptos':'"Inter Tight","Segoe UI Variable Text",sans-serif',
    'Cascadia Code':'"Inconsolata",Consolas,"Cascadia Mono",monospace',
    'Georgia':'"Inter Tight","Segoe UI Variable Display",sans-serif',
    'Courier New':'"Inconsolata",Consolas,monospace',
    'Arial':'"Inter Tight",Arial,Helvetica,sans-serif',
}
e = lambda s: html.escape(s, quote=True)

def data_uri(path, maxw, cache={}):
    key = (path, maxw)
    if key not in cache:
        if path.lower().endswith('.svg'):
            with open(path, 'rb') as f:
                raw = f.read()
            cache[key] = 'data:image/svg+xml;base64,' + base64.b64encode(raw).decode()
        else:
            im = Image.open(path).convert('RGB')
            im.thumbnail((maxw, maxw), Image.Resampling.LANCZOS)
            b = io.BytesIO()
            im.save(b, 'JPEG', quality=88, optimize=True)
            cache[key] = 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()
    return cache[key]

def box(o):
    return f"left:{o['x']/PX:.1f}px;top:{o['y']/PX:.1f}px;width:{o['cx']/PX:.1f}px;height:{o['cy']/PX:.1f}px;"

def text_html(o):
    paras = o.get('paragraphs') or [{'text': o['text']}]
    raw_font = o.get('fontFamily', D.BF)
    font = FALLBACK.get(raw_font, FALLBACK['Inter Tight'])
    is_display = any(p.get('sizePt', o.get('sizePt', 16)) >= 29 for p in paras)
    if is_display and raw_font != D.MF:
        font = FALLBACK['Segoe UI Variable Display']
    if o.get('letterSpacingPt'):
        ls = f"letter-spacing:{o['letterSpacingPt']*4/3:.1f}px;"
    elif raw_font == D.MF:
        ls = "font-variation-settings:'wdth' 90;"
    elif is_display:
        ls = 'letter-spacing:-0.028em;'
    else:
        ls = 'letter-spacing:-0.008em;'
    ws = 'white-space:pre-wrap;' if raw_font == D.MF else ''
    default_gap_pt = o.get('spaceAfterPt', 2 if raw_font == D.MF else 6.5)
    out = []
    for idx, p in enumerate(paras):
        sz = p.get('sizePt', o.get('sizePt', 16)) * 4/3
        wt = 700 if p.get('bold', o.get('bold')) else (500 if sz >= 22 else 450)
        if raw_font == D.MF:
            lh = 1.48
        elif sz >= 34:
            lh = 1.14
        elif sz >= 22:
            lh = 1.26
        else:
            lh = 1.42
        mb = ''
        if idx < len(paras) - 1:
            gap_px = p.get('spaceAfterPt', default_gap_pt) * 4/3
            mb = f"margin-bottom:{gap_px:.1f}px;"
        st = (f"font-size:{sz:.1f}px;color:#{p.get('color', o.get('color', D.INK))};"
              f"font-weight:{wt};line-height:{lh};{ws}{mb}"
              f"text-align:{p.get('align', o.get('align','center'))};")
        inner = '<br>'.join(e(l) for l in p['text'].split('\n'))
        if p.get('href'):
            inner = f'<a class="ref-link" href="{e(p["href"])}" target="_blank" rel="noreferrer">{inner}</a>'
        out.append(f'<p style="{st}">{inner}</p>')
    return f'<div class="t" style="font-family:{e(font)};{ls}">' + ''.join(out) + '</div>'

def reveal_attrs(slide_index, operation_index):
    config = REVEAL_ITEMS.get(slide_index)
    if config is None:
        return 'a', ''
    start, group_size, count = config
    if start <= operation_index < start + group_size * count:
        item = (operation_index - start) // group_size
        return 'a reveal', f' data-reveal="{item}"'
    return 'a', ''

def qr_badge_html(pages_url, left_px=77.7, top_px=440.0, lang='en'):
    clean_url = pages_url.strip()
    if not clean_url:
        return ''
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=1,
        border=2,
    )
    qr.add_data(clean_url)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    n = len(matrix)
    cmds = ''.join(
        f'M{x},{y}h1v1h-1z'
        for y, row in enumerate(matrix)
        for x, cell in enumerate(row)
        if cell
    )
    display_url = re.sub(r'^https?://', '', clean_url).rstrip('/')
    kicker = ZH_TEXT_MAP.get('SCAN FOR LIVE SLIDES & DEMO', 'SCAN FOR LIVE SLIDES & DEMO') if lang == 'zh' else 'SCAN FOR LIVE SLIDES & DEMO'
    svg = (
        f'<svg class="pages-qr-svg" xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {n} {n}" shape-rendering="crispEdges" role="img" '
        f'aria-label="QR code for {e(clean_url)}">'
        f'<rect width="{n}" height="{n}" fill="#FFFFFF"/>'
        f'<path d="{cmds}" fill="#1E242B"/></svg>'
    )
    return (
        f'<a class="a pages-qr-card" style="left:{left_px:.1f}px;top:{top_px:.1f}px;" '
        f'href="{e(clean_url)}" target="_blank" rel="noreferrer">'
        f'{svg}'
        f'<span class="pages-qr-meta">'
        f'<span class="pages-qr-kicker">{e(kicker)}</span>'
        f'<strong class="pages-qr-url">{e(display_url)}</strong>'
        f'</span></a>'
    )

def slide_html(k, ops, img_dir, maxw, pages_url=None, lang='en'):
    parts = []
    for operation_index, o in enumerate(ops):
        classes, reveal = reveal_attrs(k, operation_index)
        if o['op'] == 'add_image':
            is_full = o['x'] == 0 and o['y'] == 0 and o['cx'] == D.W and o['cy'] == D.H
            is_side = o['y'] == 0 and o['cy'] == D.H
            fit_mode = o.get('fit', 'cover')
            if fit_mode == 'contain':
                extra_cls = ' contain-img'
            else:
                extra_cls = ' bleed' if (is_full or is_side) else ' framed-img'
            src = data_uri(os.path.join(img_dir, os.path.basename(o['path'])), maxw)
            parts.append(f'<img class="{classes}{extra_cls}"{reveal} style="{box(o)}" src="{src}" alt="{e(o.get("altText",""))}">')
        elif o['op'] == 'add_text_box':
            fn_cls = ' page-num' if o.get('name') == 'footer_num' else ''
            parts.append(f'<div class="{classes}{fn_cls}"{reveal} style="{box(o)}">{text_html(o)}</div>')
        elif o['op'] == 'add_shape':
            pr = o['preset']
            inner = text_html(o) if 'text' in o else ''
            if pr in SVG_POINTS:
                stroke = f' stroke="#{o["line"]}" stroke-width="{max(1.2,o.get("lineWidth",12700)/PX):.1f}" stroke-linejoin="round"' if o.get('line') else ''
                svg = (
                    '<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
                    f'<polygon points="{SVG_POINTS[pr]}" fill="#{o["fill"]}"{stroke}/></svg>'
                )
                parts.append(f'<div class="{classes} svg-shape"{reveal} style="{box(o)}">{svg}{inner}</div>')
            else:
                fill = o['fill']
                is_card = pr == 'rect' and o['cx'] > 900000 and o['cy'] > 450000
                extra_cls = ' surface-card' if is_card else ''
                if is_card and fill == D.CODEBG:
                    extra_cls += ' surface-code'
                st = box(o) + f"background:#{fill};"
                if pr == 'ellipse':
                    st += 'border-radius:50%;'
                elif pr == 'roundRect':
                    st += 'border-radius:999px;'
                elif is_card:
                    st += 'border-radius:14px;'
                if o.get('line'):
                    lw = max(1.2, o.get('lineWidth', 12700) / PX)
                    st += f"box-shadow:inset 0 0 0 {lw:.1f}px #{o['line']}, 0 8px 24px rgba(32,28,22,.05);"
                parts.append(f'<div class="{classes}{extra_cls}"{reveal} style="{st}">{inner}</div>')
    reveal_count = REVEAL_ITEMS[k][2] if k in REVEAL_ITEMS else 0
    action = ''
    launchers = ZH_DEMO_LAUNCHERS if lang == 'zh' else DEMO_LAUNCHERS
    if k in launchers:
        demo_kind, demo_step, label = launchers[k]
        action = (
            f'<button class="live-demo-trigger" type="button" '
            f'data-demo="{demo_kind}" data-step="{demo_step}">'
            f'<span class="pulse-dot" aria-hidden="true"></span><span>{e(label)}</span>'
            f'<span class="trigger-arrow" aria-hidden="true">↗</span></button>'
        )
    qr_html = qr_badge_html(pages_url, left_px=77.7, top_px=440.0, lang=lang) if (k == 0 and pages_url) else ''
    slide_lbl = f'第 {k+1} 页' if lang == 'zh' else f'Slide {k+1}'
    return f'<section class="slide" data-n="{k+1}" data-reveals="{reveal_count}" aria-label="{slide_lbl}">{"".join(parts)}{qr_html}{action}</section>'

def presenter_ui_html(lang='en'):
    return _presenter_ui_template(lang).replace('__STUDIO_TITLE__', e(STUDIO_TITLE[lang]))

def _presenter_ui_template(lang):
    if lang == 'zh':
        return """
<div id="deck-hud" class="deck-hud" aria-label="讲者工具栏">
  <span class="hud-count" id="hud-count"></span>
  <button type="button" class="hud-btn" id="hud-notes-btn" title="展开/收起中文讲者备注 (N)" aria-controls="notes-drawer" aria-expanded="false">备注 <kbd>N</kbd></button>
  <button type="button" class="hud-btn hud-btn-accent" id="hud-demo-btn" title="__STUDIO_TITLE__">工作台 <kbd>D</kbd></button>
</div>

<aside id="notes-drawer" class="notes-drawer" aria-label="讲者备注" hidden>
  <div class="notes-head">
    <strong id="notes-title" lang="zh-CN">讲者备注</strong>
    <button type="button" class="notes-close" id="notes-close" aria-label="关闭讲者备注">✕</button>
  </div>
  <div class="notes-body" id="notes-body" lang="zh-CN"></div>
</aside>
"""
    return """
<div id="deck-hud" class="deck-hud" aria-label="Presenter toolbar">
  <span class="hud-count" id="hud-count"></span>
  <button type="button" class="hud-btn" id="hud-notes-btn" title="Toggle English speaker notes (N)" aria-controls="notes-drawer" aria-expanded="false">Notes <kbd>N</kbd></button>
  <button type="button" class="hud-btn hud-btn-accent" id="hud-demo-btn" title="__STUDIO_TITLE__">Studio <kbd>D</kbd></button>
</div>

<aside id="notes-drawer" class="notes-drawer" aria-label="Speaker notes" hidden>
  <div class="notes-head">
    <strong id="notes-title" lang="en">Speaker Notes</strong>
    <button type="button" class="notes-close" id="notes-close" aria-label="Close speaker notes">✕</button>
  </div>
  <div class="notes-body" id="notes-body" lang="en"></div>
</aside>
"""

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inconsolata:wdth,wght@50..200,500..700&family=Inter+Tight:ital,wght@0,400..800;1,400..600&display=swap');
:root{
  --bg:#%s;--ink:#%s;--accent:#%s;--card:#%s;--codebg:#%s;--edge:#%s;--muted:#%s;--warn:#%s;
  --surface:#fbf8f2;--surface-strong:#efe9dc;--ink-soft:#4a463f;
  --font-sans:'Inter Tight','Segoe UI Variable Text','PingFang SC','Microsoft YaHei UI',system-ui,sans-serif;
  --font-display:'Inter Tight','Segoe UI Variable Display','PingFang SC','Microsoft YaHei UI',system-ui,sans-serif;
  --font-mono:'Inconsolata','Consolas','Cascadia Mono',monospace;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%%;height:100%%;background:var(--bg);color:var(--ink);font-family:var(--font-sans);letter-spacing:-0.006em;overflow:hidden;overscroll-behavior:none;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
code,pre,kbd,.pages-qr-kicker,.pages-qr-url{font-variation-settings:"wdth" 90}
#stage{position:fixed;inset:0;display:flex;align-items:center;justify-content:center;overflow:hidden;background:radial-gradient(circle at 18%% 12%%,rgba(255,255,255,.55),transparent 48%%),var(--bg)}
.slide{position:absolute;width:1280px;height:720px;background:linear-gradient(180deg,rgba(255,255,255,.28) 0%%,rgba(255,255,255,0) 38%%),var(--bg);overflow:hidden;display:none;transform-origin:center center}
.slide.on{display:block;animation:slideFade .24s cubic-bezier(.2,.8,.2,1)}
@keyframes slideFade{from{opacity:.88}to{opacity:1}}
.a{position:absolute}
.surface-card{box-shadow:0 10px 28px rgba(38,33,26,.055),inset 0 1px 0 rgba(255,255,255,.55)}
.surface-code{border-radius:14px;box-shadow:0 12px 30px rgba(32,45,58,.06),inset 0 1px 0 rgba(255,255,255,.8)}
.framed-img{border-radius:14px;box-shadow:0 14px 34px rgba(35,30,22,.10);object-fit:cover}
.contain-img{border-radius:10px;object-fit:contain!important}
.reveal{opacity:0;visibility:hidden;transform:translateY(10px);transition:opacity .28s ease,transform .28s cubic-bezier(.2,.8,.2,1),visibility .28s}
.reveal.shown{opacity:1;visibility:visible;transform:translateY(0)}
.svg-shape svg{position:absolute;inset:0;width:100%%;height:100%%;overflow:visible;filter:drop-shadow(0 4px 10px rgba(35,48,62,.08))}
.svg-shape>.t{z-index:1}
img.a{object-fit:cover}
.t{position:absolute;inset:0;padding:10px 14px;display:flex;flex-direction:column;justify-content:center}
.a[style*="border-radius:50%%"]>.t{padding:0;align-items:center;text-align:center}
.page-num{z-index:6}.page-num>.t{padding:2px 8px;align-items:flex-end}.page-num>.t>p{background:rgba(243,238,228,.82);padding:2px 7px;border-radius:999px}
.lang-switch{position:fixed;left:12px;bottom:10px;z-index:46;display:inline-flex;align-items:center;gap:2px;padding:3px;border-radius:999px;background:rgba(251,248,242,.86);backdrop-filter:blur(8px);border:1px solid rgba(201,192,174,.78);box-shadow:0 4px 14px rgba(35,30,22,.07);opacity:.55;transition:opacity .18s ease}
.lang-switch:hover,.lang-switch:focus-within{opacity:1}
.lang-pill{border:0;background:transparent;color:var(--muted);text-decoration:none;border-radius:999px;padding:4px 9px;font:700 10.5px/1 var(--font-mono);letter-spacing:.03em;cursor:pointer;transition:background .14s,color .14s}
.lang-pill:hover{color:var(--ink)}
.lang-pill.active{background:var(--accent);color:#fff;pointer-events:none}
.ref-link{color:inherit;text-decoration:underline;text-decoration-color:rgba(63,96,126,.42);text-underline-offset:3px;transition:color .14s ease,text-decoration-color .14s ease}
.ref-link:hover{color:#1f384e;text-decoration-color:currentColor}
.pages-qr-card{display:inline-flex;align-items:center;gap:18px;padding:12px 22px 12px 12px;border-radius:16px;background:rgba(251,248,242,.95);border:1.5px solid var(--edge);box-shadow:0 12px 32px rgba(35,30,22,.09);text-decoration:none;color:var(--ink);transition:transform .16s ease,border-color .16s ease,box-shadow .16s ease;z-index:5}
.pages-qr-card:hover{transform:translateY(-1px);border-color:var(--accent);box-shadow:0 16px 36px rgba(35,30,22,.13)}
.pages-qr-svg{width:176px;height:176px;border-radius:10px;border:1px solid rgba(201,192,174,.75);flex-shrink:0;display:block;background:#fff}
.pages-qr-meta{display:flex;flex-direction:column;gap:7px;min-width:0;max-width:280px}
.pages-qr-kicker{font:700 11.5px/1.2 var(--font-mono);letter-spacing:.07em;color:var(--accent)}
.pages-qr-url{font:700 15.5px/1.3 var(--font-mono);color:var(--ink);word-break:break-all}

#deck-progress{position:fixed;left:0;top:0;height:3px;width:0;z-index:40;background:linear-gradient(90deg,var(--accent),#5d8aa8);transition:width .25s ease;pointer-events:none}

.deck-hud{position:fixed;left:50%%;bottom:8px;transform:translateX(-50%%);z-index:45;display:inline-flex;align-items:center;gap:6px;padding:3px 7px;border-radius:999px;background:rgba(251,248,242,.82);backdrop-filter:blur(8px);border:1px solid rgba(201,192,174,.75);box-shadow:0 4px 14px rgba(35,30,22,.07);opacity:.38;transition:opacity .18s ease}
.deck-hud:hover,.deck-hud:focus-within,.deck-hud.notes-open{opacity:1}
.hud-count{font:700 10.5px/1 var(--font-mono);color:var(--muted);padding:0 5px}
.hud-btn{border:1px solid var(--edge);background:#fff;color:var(--ink);border-radius:999px;padding:4px 9px;font:600 11px/1 var(--font-sans);cursor:pointer;display:inline-flex;align-items:center;gap:4px}
.hud-btn:hover{border-color:var(--accent);color:var(--accent)}
.hud-btn-accent{background:var(--accent);border-color:var(--accent);color:#fff}
.hud-btn-accent:hover{color:#fff;filter:brightness(1.08)}
.hud-btn kbd{font:700 9.5px/1 var(--font-mono);opacity:.8}

.notes-drawer{position:fixed;left:50%%;bottom:42px;transform:translateX(-50%%);width:min(640px,calc(100vw - 28px));max-height:42vh;z-index:55;background:rgba(251,248,242,.97);backdrop-filter:blur(12px);border:1px solid var(--edge);border-top:3px solid var(--accent);border-radius:14px;box-shadow:0 18px 42px rgba(28,24,18,.16);display:flex;flex-direction:column;overflow:hidden}
.notes-drawer[hidden]{display:none!important}
.notes-head{display:flex;align-items:center;justify-content:space-between;padding:9px 14px;border-bottom:1px solid var(--edge);font:700 12.5px/1 var(--font-sans);color:var(--accent)}
.notes-close{border:0;background:transparent;color:var(--muted);font-size:14px;cursor:pointer;padding:2px 6px;border-radius:6px}
.notes-close:hover{background:var(--card);color:var(--ink)}
.notes-body{padding:12px 15px;overflow-y:auto;font:450 13.5px/1.65 var(--font-sans);color:var(--ink);white-space:pre-wrap}

.live-demo-trigger{position:absolute;right:48px;top:48px;z-index:12;display:inline-flex;align-items:center;gap:9px;border:1px solid rgba(255,255,255,.28);border-radius:999px;padding:10px 18px;background:linear-gradient(135deg,var(--accent) 0%%,#2c4963 100%%);color:#fbf8f2;font:600 13px/1 var(--font-sans);letter-spacing:.01em;cursor:pointer;box-shadow:0 10px 26px rgba(44,73,99,.26);transition:transform .18s ease,box-shadow .18s ease,filter .18s ease}
.live-demo-trigger:hover{transform:translateY(-2px);box-shadow:0 14px 32px rgba(44,73,99,.34);filter:brightness(1.05)}
.pulse-dot{width:8px;height:8px;border-radius:50%%;background:#7ee2b8;box-shadow:0 0 0 4px rgba(126,226,184,.24);animation:pulseDot 1.8s infinite}
@keyframes pulseDot{0%%,100%%{box-shadow:0 0 0 3px rgba(126,226,184,.28)}50%%{box-shadow:0 0 0 7px rgba(126,226,184,.06)}}
.trigger-arrow{font-size:14px;opacity:.88}

.live-demo{position:fixed;inset:0;z-index:120;background:radial-gradient(circle at 12%% 0%%,#faf7f0 0%%,var(--bg) 58%%);color:var(--ink);font-family:var(--font-sans);padding:clamp(14px,1.8vw,24px)}
.live-demo[hidden]{display:none!important}
.studio-shell{height:100%%;max-width:1540px;margin:0 auto;display:grid;grid-template-rows:auto minmax(0,1fr);gap:14px}
.studio-top{display:flex;align-items:center;justify-content:space-between;gap:8px;background:var(--surface);border:1px solid var(--edge);border-radius:14px;padding:8px 11px;box-shadow:0 6px 20px rgba(35,30,22,.05);flex-wrap:nowrap;position:relative;z-index:30}
.bar-select-group{display:flex;align-items:center;gap:7px;min-width:0;flex:1}
.studio-status-group{display:flex;align-items:center;gap:7px;flex-shrink:0}
.status-badge{border-radius:999px;padding:6px 11px;font:600 11px/1 var(--font-mono);background:var(--card);color:var(--muted);border:1px solid var(--edge)}
.status-badge[data-tone="running"]{background:#fef4ea;border-color:#d48a42;color:#9a5313}
.status-badge[data-tone="ok"]{background:#e7f4ed;border-color:#286b4b;color:#1f583d}
.status-badge[data-tone="err"]{background:#faece8;border-color:var(--warn);color:var(--warn)}
.ghost-btn{border:1px solid var(--edge);background:#fff;color:var(--ink);border-radius:9px;padding:8px 13px;font:600 12px/1 var(--font-sans);cursor:pointer;transition:background .14s,border-color .14s}
.ghost-btn:hover{background:var(--card);border-color:var(--accent)}
.close-btn{width:32px;height:32px;border-radius:9px;border:1px solid var(--edge);background:#fff;color:var(--ink);font-size:14px;cursor:pointer;display:grid;place-items:center;transition:all .14s}
.close-btn:hover{background:var(--warn);color:#fff;border-color:var(--warn)}

.custom-select{position:relative;min-width:185px;max-width:245px;flex:1 1 215px}
.cs-step-select{min-width:210px;max-width:290px;flex:1.2 1 260px}
.cs-trigger{width:100%%;display:flex;align-items:center;gap:8px;border:1px solid var(--edge);border-radius:9px;background:#fff;color:var(--ink);padding:6px 10px 6px 7px;font:600 12.5px/1.2 var(--font-sans);cursor:pointer;transition:border-color .16s ease,box-shadow .16s ease}
.cs-step-select .cs-trigger{border-color:rgba(63,96,126,.45)}
.cs-trigger:hover:not(:disabled){border-color:var(--accent);box-shadow:0 3px 10px rgba(63,96,126,.10)}
.cs-trigger[aria-expanded="true"]{border-color:var(--accent);box-shadow:0 0 0 3px rgba(63,96,126,.14)}
.cs-trigger:disabled{opacity:.52;cursor:wait}
.cs-kicker{background:var(--card);color:var(--muted);border-radius:5px;padding:4px 6px;font:800 9px/1 var(--font-mono);letter-spacing:.08em;flex-shrink:0}
.cs-kicker-accent{background:rgba(63,96,126,.13);color:var(--accent)}
.cs-label{flex:1;text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cs-chevron{width:14px;height:14px;color:var(--muted);flex-shrink:0;transition:transform .18s ease}
.cs-trigger[aria-expanded="true"] .cs-chevron{transform:rotate(180deg);color:var(--accent)}
.cs-menu{position:absolute;left:0;top:calc(100%% + 6px);min-width:100%%;width:max-content;max-width:380px;max-height:320px;overflow-y:auto;list-style:none;background:#fffdf9;border:1px solid var(--edge);border-radius:11px;padding:5px;box-shadow:0 18px 40px rgba(24,32,40,.16);z-index:80;animation:menuPop .14s cubic-bezier(.2,.8,.2,1)}
.cs-menu[hidden]{display:none!important}
@keyframes menuPop{from{opacity:0;transform:translateY(-4px) scale(.985)}to{opacity:1;transform:translateY(0) scale(1)}}
.cs-option{display:flex;flex-direction:column;gap:2px;padding:8px 10px;border-radius:8px;cursor:pointer;transition:background .12s ease}
.cs-option:hover,.cs-option.focused{background:var(--bg)}
.cs-option.selected{background:rgba(63,96,126,.11)}
.cs-opt-row{display:flex;align-items:center;justify-content:space-between;gap:10px}
.cs-opt-main{font:600 12.5px/1.25 var(--font-sans);color:var(--ink)}
.cs-option.selected .cs-opt-main{color:var(--accent);font-weight:700}
.cs-opt-sub{font:500 10.5px/1.25 var(--font-mono);color:var(--muted)}
.cs-opt-check{font:700 10.5px/1 var(--font-mono);color:#286b4b}
.primary-run-btn{display:inline-flex;align-items:center;gap:7px;border:0;border-radius:9px;background:linear-gradient(135deg,var(--accent) 0%%,#2a455d 100%%);color:#fff;padding:8px 16px;font:700 12.5px/1 var(--font-sans);cursor:pointer;box-shadow:0 5px 14px rgba(44,73,99,.22);transition:transform .14s ease,opacity .14s}
.primary-run-btn:hover:not(:disabled){transform:translateY(-1px)}
.primary-run-btn:disabled{opacity:.52;cursor:wait}
.autoplay-btn.active{background:#fef4ea;border-color:#d48a42;color:#9a5313}

.studio-grid{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,.9fr);gap:14px;min-height:0}
.terminal-card{display:flex;flex-direction:column;min-height:0;min-width:0;background:#0d151d;border-radius:14px;border:1px solid #243442;overflow:hidden;box-shadow:0 16px 38px rgba(16,24,32,.20)}
.terminal-chrome{display:flex;align-items:center;gap:10px;padding:10px 14px;background:#15212c;border-bottom:1px solid #233342;color:#b8cad8;font:500 11.5px var(--font-mono);min-width:0;flex-shrink:0}
.chrome-dots{display:flex;gap:6px;flex-shrink:0}.chrome-dots span{width:9px;height:9px;border-radius:50%%;background:#3a4b59}.chrome-dots span:first-child{background:#d46a5e}.chrome-dots span:nth-child(2){background:#deb05b}.chrome-dots span:nth-child(3){background:#5fb384}
.chrome-title{display:flex;align-items:baseline;gap:10px;min-width:0;flex:1;overflow:hidden}.chrome-title strong{color:#f2f7fb;font-weight:600;white-space:nowrap}.chrome-title span{color:#8fa4b5;font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.term-legend{display:flex;align-items:center;gap:6px;flex-shrink:0;flex-wrap:wrap}
.lg-item{font:700 10px/1 var(--font-mono);padding:3px 7px;border-radius:999px;border:1px solid transparent}
.lg-pol{color:#93c5fd;background:rgba(147,197,253,.12);border-color:rgba(147,197,253,.28)}
.lg-run{color:#fcd34d;background:rgba(252,211,77,.12);border-color:rgba(252,211,77,.28)}
.lg-ok{color:#4ade80;background:rgba(74,222,128,.13);border-color:rgba(74,222,128,.32)}
.lg-err{color:#f87171;background:rgba(248,113,113,.14);border-color:rgba(248,113,113,.34)}
.lg-log{color:#cbd5e1;background:rgba(203,213,225,.10);border-color:rgba(203,213,225,.22)}
.studio-terminal{flex:1;min-height:0;overflow:auto;margin:0;padding:14px 16px;color:#cbd5e1;font:450 12.2px/1.55 var(--font-mono);white-space:pre-wrap;word-break:break-word;scrollbar-color:#445a6c #0d151d}
.tl{display:block;padding:1px 6px;border-radius:4px}
.tl-hint{color:#94a3b8;font-style:italic}
.tl-step{color:#7cc4f8;font-weight:700;margin-top:10px;padding-top:7px;border-top:1px dashed rgba(124,196,248,.24)}
.tl-step:first-child{margin-top:0;padding-top:1px;border-top:0}
.tl-policy{color:#93c5fd;font-weight:700;margin-top:3px}
.tl-policy-sub{color:#bfdbfe}
.tl-run{color:#fcd34d;font-weight:700;margin-top:3px}
.tl-pass{color:#4ade80;font-weight:700;background:rgba(34,197,94,.13);border-left:3px solid #22c55e;padding:4px 9px;margin:4px 0 2px;border-radius:0 6px 6px 0}
.tl-fail{color:#f87171;font-weight:700;background:rgba(239,68,68,.15);border-left:3px solid #ef4444;padding:4px 9px;margin:4px 0 2px;border-radius:0 6px 6px 0}
.tl-err{color:#fca5a5}
.tl-why{color:#fde68a;padding-left:9px;margin-bottom:2px}
.tl-log{color:#cbd5e1}
""" + DECK_CSS + """
.explainer-rail{display:flex;flex-direction:column;gap:14px;min-height:0;min-width:0;overflow-y:auto;overflow-x:hidden}
.narrative-card,.compare-card{background:var(--surface);border:1px solid var(--edge);border-radius:14px;padding:16px 18px;box-shadow:0 6px 20px rgba(35,30,22,.04);min-width:0}
.narrative-card{border-top:3px solid var(--accent);display:flex;flex-direction:column;gap:9px}
.narrative-top{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0}
.step-badge{background:rgba(63,96,126,.12);color:var(--accent);border-radius:999px;padding:4px 10px;font:800 10px/1 var(--font-mono);letter-spacing:.08em;flex-shrink:0}
.boundary-tag{color:var(--muted);font:600 11px/1 var(--font-mono);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.narrative-card h3{font:700 19px/1.2 var(--font-display);color:var(--ink)}
.explain-summary{color:var(--ink-soft);font-size:13.5px;line-height:1.5}
.explain-code-wrap{background:var(--codebg);border:1px solid var(--edge);border-radius:9px;padding:9px 12px;margin-top:2px;min-width:0}
.policy-kicker{font:800 9.5px/1 var(--font-mono);letter-spacing:.08em;color:var(--muted);margin-bottom:6px}
.explain-code-wrap pre{margin:0;font:600 11.2px/1.42 var(--font-mono);color:var(--accent);white-space:pre-wrap;word-break:break-word}

.compare-card{display:flex;flex-direction:column;gap:14px}
.section-head{display:flex;align-items:baseline;justify-content:space-between;gap:8px;min-width:0}
.section-head strong{font:700 14px var(--font-sans);color:var(--ink)}
.section-head span{font:500 11px var(--font-mono);color:var(--muted)}
.identity-versus{display:grid;grid-template-columns:1fr 32px 1fr;gap:10px;align-items:stretch}
.id-box{background:var(--card);border-radius:11px;padding:12px 14px;min-width:0;border-top:3px solid var(--ink)}
.id-box.agent{border-top-color:var(--accent);background:linear-gradient(180deg,#f2f6f9 0%%,var(--card) 100%%)}
.id-role{color:var(--muted);font:700 9.5px/1 var(--font-mono);letter-spacing:.08em}
.id-name{font:800 17px/1.2 var(--font-sans);color:var(--ink);margin:6px 0 3px;overflow-wrap:anywhere}
.id-box.agent .id-name{color:var(--accent)}
.id-meta{color:var(--muted);font-size:12px}
.vs-medallion{align-self:center;justify-self:center;width:30px;height:30px;border-radius:50%%;background:var(--accent);color:#fff;font:700 16px/1 var(--font-sans);display:grid;place-items:center}

.evidence-chips{display:flex;gap:7px;flex-wrap:wrap;padding-top:4px;border-top:1px solid var(--edge)}
.ev-chip{border:1px solid var(--edge);border-radius:999px;background:var(--bg);padding:5px 11px;color:var(--muted);font:600 11px/1 var(--font-mono)}
.ev-chip.on{background:#e7f4ed;border-color:#286b4b;color:#1f583d}
.ev-chip.denied{background:#faece8;border-color:var(--warn);color:var(--warn)}

@media(max-width:960px){
  .studio-top,.bar-select-group{flex-wrap:wrap}
  .studio-grid{grid-template-columns:1fr;overflow:auto}
  .terminal-card{min-height:300px}
}
@media print{@page{size:13.333in 7.5in;margin:0}
 html,body{overflow:visible;background:#fff}#deck-progress,.deck-hud,.notes-drawer,.live-demo,.live-demo-trigger,.lang-switch{display:none!important}
 #stage{position:static;display:block}.slide{position:relative;display:block!important;transform:none!important;box-shadow:none;page-break-after:always;break-after:page;print-color-adjust:exact;-webkit-print-color-adjust:exact}.reveal{opacity:1!important;visibility:visible!important;transform:none!important}}
"""
DECK_JS = """
(function(){
var S=[].slice.call(document.querySelectorAll('.slide')),i=0,steps=S.map(function(){return 0;});
var bar=document.getElementById('deck-progress');
var deck={S:S,getIndex:function(){return i;},isOverlayOpen:function(){return false;},onRender:null};
window.__DECK__=deck;
function fit(){var v=window.visualViewport,w=v?v.width:innerWidth,h=v?v.height:innerHeight,s=Math.min(w/1280,h/720);S.forEach(function(x){x.style.transform='scale('+s+')';});}
function toggleFullscreen(){if(document.fullscreenElement){document.exitFullscreen();}else if(document.documentElement.requestFullscreen){document.documentElement.requestFullscreen();}}
function renderSteps(){var shown=steps[i];S[i].querySelectorAll('.reveal').forEach(function(x){x.classList.toggle('shown',Number(x.dataset.reveal)<shown);});if(bar)bar.style.width=((i+1)/S.length*100).toFixed(2)+'%';if(deck.onRender)deck.onRender(i,S.length);}
function parseHash(){var h=location.hash.slice(1),m=/^(?:slide-)?(\\d+)$/.exec(h);return m?Number(m[1])-1:0;}
function syncLangLinks(){
 var h='#'+(i+1);
 document.querySelectorAll('a.lang-pill[data-base-href]').forEach(function(a){a.href=a.dataset.baseHref+h;});
}
function go(n){i=Math.max(0,Math.min(S.length-1,n));S.forEach(function(x,j){x.classList.toggle('on',j===i);});renderSteps();if(history.replaceState)history.replaceState(null,'','#'+(i+1));syncLangLinks();}
function next(){var total=Number(S[i].dataset.reveals||0);if(steps[i]<total){steps[i]++;renderSteps();}else{go(i+1);}}
function previous(){if(steps[i]>0){steps[i]--;renderSteps();}else{go(i-1);}}
document.getElementById('stage').addEventListener('click',function(ev){if(deck.isOverlayOpen()||ev.target.closest('button,a'))return;ev.clientX<innerWidth/3?previous():next();});
addEventListener('keydown',function(ev){
 if(ev.defaultPrevented||ev.altKey||ev.ctrlKey||ev.metaKey)return;
 var k=ev.key;
 if(ev.target&&ev.target.closest('input,textarea,select,[contenteditable="true"]')&&k!=='Escape')return;
 if(deck.isOverlayOpen())return;
 if(k===' '&&ev.target&&ev.target.closest('button,a'))return;
 if(k==='ArrowRight'||k==='ArrowDown'||k==='PageDown'||(k===' '&&!ev.shiftKey)){ev.preventDefault();next();}
 else if(k==='ArrowLeft'||k==='ArrowUp'||k==='PageUp'||(k===' '&&ev.shiftKey)){ev.preventDefault();previous();}
 else if(k==='Home'){ev.preventDefault();go(0);}
 else if(k==='End'){ev.preventDefault();go(S.length-1);}
 else if(k==='f'||k==='F'){ev.preventDefault();toggleFullscreen();}});
addEventListener('resize',fit);document.addEventListener('fullscreenchange',fit);if(window.visualViewport)window.visualViewport.addEventListener('resize',fit);
addEventListener('hashchange',function(){var n=parseHash();if(n!==i)go(n);});
fit();go(parseHash());
})();
"""

PRESENTER_JS = """
(function(){
var isLocalOrigin=location.protocol==='file:'||['127.0.0.1','localhost','[::1]','::1'].includes(location.hostname);
if(!isLocalOrigin){
 ['deck-hud','notes-drawer'].forEach(function(id){var el=document.getElementById(id);if(el)el.remove();});
 return;
}
var deck=window.__DECK__;if(!deck)return;
var hudCount=document.getElementById('hud-count'),hud=document.getElementById('deck-hud'),notesDrawer=document.getElementById('notes-drawer');
if(!hud||!notesDrawer)return;
var S=deck.S,notesOpen=false;
function byId(id){return document.getElementById(id);}
function pad2(n){return n<10?'0'+n:String(n);}
function syncNotes(){
 var idx=deck.getIndex(),num=pad2(idx+1),isZh=(document.documentElement.lang||'').indexOf('zh')===0;
 if(hudCount)hudCount.textContent=num+' / '+pad2(S.length);
 byId('notes-title').textContent=(isZh?'讲者备注 · 第 '+num+' 页':'Speaker Notes · Slide '+num);
 var txt=(window.SLIDE_NOTES&&window.SLIDE_NOTES[String(idx)])||(isZh?'（本页无备注）':'(No notes for this slide)');
 byId('notes-body').textContent=txt;
}
function toggleNotes(force){
 notesOpen=typeof force==='boolean'?force:!notesOpen;
 notesDrawer.hidden=!notesOpen;
 hud.classList.toggle('notes-open',notesOpen);
 byId('hud-notes-btn').setAttribute('aria-expanded',String(notesOpen));
 syncNotes();
}
function defaultDemoForSlide(idx){
 return __DEFAULT_DEMO__;
}
deck.closeNotes=function(){if(notesOpen)toggleNotes(false);};
deck.onRender=function(){syncNotes();};
syncNotes();
byId('hud-notes-btn').addEventListener('click',function(ev){ev.stopPropagation();toggleNotes();});
byId('notes-close').addEventListener('click',function(){toggleNotes(false);});
byId('hud-demo-btn').addEventListener('click',function(ev){ev.stopPropagation();if(deck.openStudio)deck.openStudio(defaultDemoForSlide(deck.getIndex()),1);});
addEventListener('keydown',function(ev){
 if(ev.altKey||ev.ctrlKey||ev.metaKey||deck.isOverlayOpen())return;
 var k=ev.key;
 if(ev.target&&ev.target.closest('input,textarea,select,[contenteditable="true"]')&&k!=='Escape')return;
 if(k==='Escape'&&notesOpen){ev.preventDefault();toggleNotes(false);return;}
 if(k==='n'||k==='N'){ev.preventDefault();toggleNotes();}
 else if(k==='d'||k==='D'){ev.preventDefault();if(deck.openStudio)deck.openStudio(defaultDemoForSlide(deck.getIndex()),1);}
},true);
})();
"""

PRESENTER_JS = PRESENTER_JS.replace("__DEFAULT_DEMO__", DEFAULT_DEMO_JS)
PUBLIC_JS = DECK_JS + "\n" + STUDIO_JS
JS = PUBLIC_JS + "\n" + PRESENTER_JS

def load_recorded_demo(img_dir):
    candidates = [
        os.path.join(os.path.dirname(os.path.abspath(img_dir)), 'demo-recordings.json'),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'demo-recordings.json'),
    ]
    for path in candidates:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return 'null'

def lang_switch_html(lang='en', alt_href=None):
    if not alt_href:
        return ''
    if lang == 'zh':
        return (
            '<nav class="lang-switch" aria-label="语言切换">'
            f'<a class="lang-pill" href="{e(alt_href)}" data-base-href="{e(alt_href)}">EN</a>'
            '<span class="lang-pill active" aria-current="page">中文</span>'
            '</nav>'
        )
    return (
        '<nav class="lang-switch" aria-label="Language switch">'
        '<span class="lang-pill active" aria-current="page">EN</span>'
        f'<a class="lang-pill" href="{e(alt_href)}" data-base-href="{e(alt_href)}">中文</a>'
        '</nav>'
    )

def localize_demo_fragment(fragment, lang='en'):
    if lang != 'zh':
        return fragment
    localized = fragment
    for source, target in sorted(ZH_DEMO_TEXT_MAP.items(), key=lambda item: len(item[0]), reverse=True):
        localized = localized.replace(source, target)
    return localized

def build(out, img_dir, maxw, pages_url=None, presenter_tools=True, lang='en', alt_href=None):
    loc_slides = D.get_localized_slides(lang)
    loc_notes = D.get_localized_notes(lang)
    D.validate_layout(loc_slides)
    out_dir = os.path.dirname(os.path.abspath(out))
    os.makedirs(out_dir, exist_ok=True)
    effective_url = pages_url if pages_url is not None else os.environ.get('PAGES_URL')
    body = ''.join(slide_html(k, loc_slides[k], img_dir, maxw, pages_url=effective_url, lang=lang) for k in sorted(loc_slides))
    recorded_json = load_recorded_demo(img_dir)
    if presenter_tools:
        notes_json = json.dumps({str(k): v for k, v in loc_notes.items()}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
        presenter_block = f"\n{presenter_ui_html(lang)}"
        data_script = f"<script>window.RECORDED_DEMO={recorded_json};window.SLIDE_NOTES={notes_json};</script>"
        script_body = localize_demo_fragment(JS, lang)
    else:
        presenter_block = ""
        data_script = f"<script>window.RECORDED_DEMO={recorded_json};</script>"
        script_body = localize_demo_fragment(PUBLIC_JS, lang)
    html_lang = 'zh-CN' if lang == 'zh' else 'en'
    doc_title = DOC_TITLE[lang]
    lang_nav = lang_switch_html(lang=lang, alt_href=alt_href)
    live_demo_html = localize_demo_fragment(LIVE_DEMO, lang)
    doc = f"""<!DOCTYPE html>
<html lang="{html_lang}" dir="ltr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>{doc_title}</title>
<style>{CSS % (D.BG, D.INK, D.CY, D.CARD, D.CODEBG, D.EDGE, D.MUTED, D.AMB)}</style></head>
<body><div id="deck-progress" aria-hidden="true"></div><main id="stage">{body}</main>{lang_nav}{presenter_block}
{live_demo_html}
{data_script}
<script>{script_body}</script></body></html>"""
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(doc)
    print(f'Saved {out}  ({len(loc_slides)} slides, lang={lang}, {os.path.getsize(out)/1e6:.2f} MB)')
