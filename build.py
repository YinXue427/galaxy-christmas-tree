# -*- coding: utf-8 -*-
"""把原始站点资源（src/）定制修改后打包成单文件 HTML。"""
import os, re, sys

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "src")
OUT = os.path.join(BASE, "星河圣诞树-李若菡.html")

html = open(os.path.join(SRC, "index.html"), encoding="utf-8").read()
js = open(os.path.join(SRC, "app.js"), encoding="utf-8").read()
css = open(os.path.join(SRC, "app.css"), encoding="utf-8").read()


def once_replace(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"[{label}] 期望匹配 1 次，实际 {n} 次")
    return text.replace(old, new)


# ---------------------------------------------------------------------------
# 1) 祝福语抬头：亲爱的你 → 李若菡
# ---------------------------------------------------------------------------
js = once_replace(js, 'to:"TO: 亲爱的你"', 'to:"TO: 李若菡"', "blessing-to")

# ---------------------------------------------------------------------------
# 2) 开场动画结束：不再先打字幕，而是立即启动烟花秀
# ---------------------------------------------------------------------------
a = js.find("async playIntroPoetry(){")
b = js.find("_initGreeting(){", a)
assert a != -1 and b != -1 and b - a < 3000
js = js[:a] + "async playIntroPoetry(){this.startFireworks()}" + js[b:]

# ---------------------------------------------------------------------------
# 3) 烟花秀播完（无照片走 standalone 终场烟花）之后，显示常驻祝福文案
# ---------------------------------------------------------------------------
js = once_replace(
    js,
    "playFireworksWithoutPhotos(t){this.plainFireworksActive=!0,this.finale.play(this.blessing,t,{standalone:!0})}",
    "playFireworksWithoutPhotos(t){this.plainFireworksActive=!0,this.finale.play(this.blessing,c=>{t==null||t(c),this._showBlessingPersistent()},{standalone:!0})}",
    "playFireworksWithoutPhotos",
)

# ---------------------------------------------------------------------------
# 4) 常驻祝福显示后，任何“取消开场字幕”的调用都不能把它清掉
# ---------------------------------------------------------------------------
js = once_replace(
    js,
    "cancelIntroPoetry(){this.plainFireworksActive||this.finale.cancel(),this.experience.fireworkCountdown||this.experience.cancelCountdown(),this._clearIntroPoetry(),this._setOpeningPlaying(!1)}",
    "cancelIntroPoetry(){this._poemLocked||(this.plainFireworksActive||this.finale.cancel(),this.experience.fireworkCountdown||this.experience.cancelCountdown(),this._clearIntroPoetry(),this._setOpeningPlaying(!1))}",
    "cancelIntroPoetry",
)

# 重播开场时解锁文案
js = once_replace(
    js,
    'onIntroStart:()=>{document.body.classList.add("intro-pending"),i==null||i.cancelIntroPoetry(),r()}',
    'onIntroStart:()=>{document.body.classList.add("intro-pending"),i&&(i._poemLocked=!1,i.cancelIntroPoetry()),r()}',
    "onIntroStart",
)

# ---------------------------------------------------------------------------
# 4.5) 烟花秀结束后不再自动散成星云（原版会切到 SCATTER），保持圣诞树 + 常驻祝福
# ---------------------------------------------------------------------------
js = once_replace(
    js,
    'i?(i.hadPhotos&&(this.scatterFactor=1),this.setMode("SCATTER")):!t&&this.fireworkCountdown&&this.cancelCountdown()',
    "i?i.hadPhotos&&(this.scatterFactor=1):!t&&this.fireworkCountdown&&this.cancelCountdown()",
    "no-scatter-after-fireworks",
)

# ---------------------------------------------------------------------------
# 4.5) 移除开场完成后对摄像头手势模型（mediapipe）的预加载，避免无用的外部请求
# ---------------------------------------------------------------------------
js = once_replace(
    js,
    "onIntroComplete:()=>{i==null||i.playIntroPoetry(),r(),l.schedulePreload()}",
    "onIntroComplete:()=>{i==null||i.playIntroPoetry(),r()}",
    "no-hand-preload",
)

# 禁用键盘快捷键（空格暂停 / X 星云 / I 重播等），页面只做观看展示
js = once_replace(
    js,
    'document.addEventListener("keydown",v=>{var E,T,S,M,C;if(this.editingGreeting||document.getElementById("tree-share-dialog").open)return;',
    'document.addEventListener("keydown",v=>{if(this.introPoetry)return;var E,T,S,M,C;if(this.editingGreeting||document.getElementById("tree-share-dialog").open)return;',
    "disable-keyboard-shortcuts",
)

# ---------------------------------------------------------------------------
# 4.6) 烟花音效（9 个 mp3）内联成 data URL，避免单文件部署后音效 404
# ---------------------------------------------------------------------------
import base64, json

audio_dir = os.path.join(SRC, "audio", "fireworks")
audio_map = {}
for fn in sorted(os.listdir(audio_dir)):
    if fn.endswith(".mp3"):
        raw = open(os.path.join(audio_dir, fn), "rb").read()
        audio_map[fn] = "data:audio/mpeg;base64," + base64.b64encode(raw).decode("ascii")
assert len(audio_map) == 9, audio_map.keys()
audio_js = 'Db="./audio/fireworks/",WIN_AUDIO=' + json.dumps(audio_map, ensure_ascii=False)
js = once_replace(js, 'Db="./audio/fireworks/"', audio_js, "audio-map")
js = once_replace(js, "globalThis.fetch(Db+r)", "globalThis.fetch(WIN_AUDIO[r]||Db+r)", "audio-fetch")

# ---------------------------------------------------------------------------
# 5) 新增：打字机效果展示祝福文案，并且永不淡出（常驻）
# ---------------------------------------------------------------------------
persistent_fn = r'''async _showBlessingPersistent(){if(!this.introPoetry||this._poemLocked)return;this._poemLocked=!0,this.poetryRunId+=1;const e=this.poetryRunId;for(const n of this.poetryTimers)clearTimeout(n);this.poetryTimers=[],this.poetryToEl.textContent="",this.poetryLinesEl.innerHTML="";const t=this._preloadBlessingFonts(this.blessing),n=await this._waitForBlessingFonts(this.blessing,2200);if(e!==this.poetryRunId||!this.introPoetry)return;this.introPoetry.classList.toggle("poetry-font-ready",n),n||t.then(o=>{o&&e===this.poetryRunId&&this.introPoetry&&this.introPoetry.classList.add("poetry-font-ready")});const o=(a,l)=>{const c=setTimeout(a,l);return this.poetryTimers.push(c),c};this.introPoetry.classList.remove("hidden","is-fading"),requestAnimationFrame(()=>{e===this.poetryRunId&&this.introPoetry.classList.add("is-visible")});const a=document.createElement("span");a.className="typing-cursor";let l=260;const c=Array.from(this.blessing.to||"");c.forEach((h,u)=>{o(()=>{this.poetryToEl.textContent=c.slice(0,u+1).join(""),this.poetryToEl.appendChild(a)},l),l+=62}),l+=220,(this.blessing.lines||[]).forEach(h=>{const u=document.createElement("div");u.className="poetry-line",this.poetryLinesEl.appendChild(u);const d=Array.from(h);if(!d.length){l+=90;return}d.forEach((f,g)=>{o(()=>{u.textContent=d.slice(0,g+1).join(""),u.appendChild(a)},l),l+=54}),l+=150}),o(()=>{a.remove()},l+520)}'''
js = once_replace(
    js,
    "_initGreeting(){this.greetingEl.textContent=this.savedGreeting}",
    persistent_fn + "_initGreeting(){this.greetingEl.textContent=this.savedGreeting}",
    "add-persistent-method",
)

# ---------------------------------------------------------------------------
# 6) CSS 覆盖：隐藏一切交互界面/按钮/提示，只保留画面与文字
# ---------------------------------------------------------------------------
override_css = """
/* ===== 定制：隐藏全部交互界面与按钮，只保留星河画面与祝福文字 ===== */
.toolbar, #btn-toolbar-show, .toolbar-restore, #btn-landscape, #btn-sound, #hint, .brand-mark,
#cam-hud, #hand-reticle, #photo-modal, #blessing-modal, #tree-share-dialog, #photo-input {
  display: none !important;
}
#greeting { pointer-events: none !important; cursor: default !important; -webkit-user-select: none; user-select: none; }
.poetry-letter { pointer-events: none !important; cursor: default !important; }
.intro-poetry { z-index: 4; }
/* 手机竖屏：常驻祝福移到画面下方，并加一层柔和的暗色衬底保证可读性 */
@media (max-width: 820px) {
  .poetry-letter {
    top: auto; bottom: calc(var(--view-safe-bottom) + 4.5vh);
    padding: 14px 10px; border-radius: 16px;
    background: linear-gradient(180deg, rgba(4, 3, 6, 0) 0%, rgba(4, 3, 6, .62) 14%, rgba(4, 3, 6, .62) 84%, rgba(4, 3, 6, 0) 100%);
  }
  .poetry-to { margin-bottom: 8px; }
  .poetry-lines { font-size: clamp(18px, 4.9vw, 24px); line-height: 1.72; }
}
"""
css = css + override_css

# ---------------------------------------------------------------------------
# 7) 内联为单文件
# ---------------------------------------------------------------------------
html = once_replace(
    html,
    '<link rel="stylesheet" crossorigin href="./assets/index-BpWkge-a.css">',
    "<style>\n" + css + "\n</style>",
    "inline-css",
)
html = once_replace(
    html,
    '<script type="module" crossorigin src="./assets/index-C7YR7y5X.js"></script>',
    '<script type="module">\n' + js + "\n</script>",
    "inline-js",
)
html = once_replace(
    html,
    "<title>Galaxy Christmas Tree · 星河粒子圣诞树</title>",
    "<title>Merry Christmas · 致李若菡</title>",
    "title",
)

# ---------------------------------------------------------------------------
# 8) 字体自包含：把按文案子集化后的 Long Cang / Great Vibes（woff）内联进 HTML
# ---------------------------------------------------------------------------
font_dir = os.path.join(SRC, "fonts")
fonts = {}
for fam, fn in [("Long Cang", "long-cang-subset.woff"), ("Great Vibes", "great-vibes-subset.woff")]:
    raw = open(os.path.join(font_dir, fn), "rb").read()
    fonts[fam] = "data:font/woff;base64," + base64.b64encode(raw).decode("ascii")
font_style = (
    "<style>\n"
    + "".join(
        '@font-face{font-family:"%s";font-style:normal;font-weight:400;font-display:swap;src:url(%s) format("woff");}\n'
        % (fam, uri)
        for fam, uri in fonts.items()
    )
    + "</style>"
)
old_font_links = '''  <link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin />
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/long-cang/index.css" media="print" onload="this.media='all'" />
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/great-vibes/index.css" media="print" onload="this.media='all'" />
  <noscript>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/long-cang/index.css" />
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/great-vibes/index.css" />
  </noscript>'''
html = once_replace(html, old_font_links, "  " + font_style, "inline-fonts")
assert "@fontsource" not in html

# 页面里不再有入口脚本引用，确保没有残留的 assets 引用
assert "./assets/" not in html
assert "</script>" not in js and "</style>" not in css

with open(OUT, "w", encoding="utf-8") as f:
    f.write(html)
print("written", OUT, len(html), "bytes")