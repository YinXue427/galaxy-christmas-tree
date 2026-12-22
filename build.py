# -*- coding: utf-8 -*-
"""把原始站点资源（src/）定制修改后打包成单文件 HTML。

用法：编辑 blessing.json（祝福语抬头与正文，每个元素一行，空串表示段落间空行）后运行
    python3 build.py
即可重新生成单文件 HTML（会自动按新文案重新做字体子集化并内嵌）。
"""
import base64, json, os, subprocess, sys, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "src")
OUT = os.path.join(BASE, "星河圣诞树-李若菡.html")

blessing = json.load(open(os.path.join(BASE, "blessing.json"), encoding="utf-8"))
html = open(os.path.join(SRC, "index.html"), encoding="utf-8").read()
js = open(os.path.join(SRC, "app.js"), encoding="utf-8").read()
css = open(os.path.join(SRC, "app.css"), encoding="utf-8").read()


def once_replace(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"[{label}] 期望匹配 1 次，实际 {n} 次")
    return text.replace(old, new)


# ---------------------------------------------------------------------------
# 1) 祝福语：用 blessing.json 的抬头与正文替换原站默认文案
# ---------------------------------------------------------------------------
old_blessing = 'wi={to:"TO: 亲爱的你",lines:["圣诞快乐！","但愿这个冬天，爱与好运同在，","在无法预料的未来里，","我们平安就好。","祝眉目舒展，顺问冬安。"]}'
new_blessing = "wi=" + json.dumps(blessing, ensure_ascii=False)
assert "</script" not in new_blessing
js = once_replace(js, old_blessing, new_blessing, "blessing")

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
# 4.7) 圣诞树细节增强：螺旋彩灯串 + 玻璃彩球 + 树身星芒闪粉
#      沿用原着色器的类型编号（0..14 已有），新增 15 = 彩灯珠、16 = 玻璃彩球
# ---------------------------------------------------------------------------
# ① 新增粒子随树体一起旋转 / 参与开场倒数数字重组
js = once_replace(
    js,
    "bool treeBody = kind == 1 || kind == 2 || kind == 3 || kind == 8 || kind == 11\n    || (kind == 10 && position.y >= 0.4);",
    "bool treeBody = kind == 1 || kind == 2 || kind == 3 || kind == 8 || kind == 11 || kind == 15 || kind == 16\n    || (kind == 10 && position.y >= 0.4);",
    "detail-treeBody",
)
js = once_replace(
    js,
    "} else if (kind == 1 || kind == 2 || kind == 3 || kind == 7 || kind == 8 || kind == 10 || kind == 11) {",
    "} else if (kind == 1 || kind == 2 || kind == 3 || kind == 7 || kind == 8 || kind == 10 || kind == 11 || kind == 15 || kind == 16) {",
    "detail-spin",
)
# ② 彩球配色：红 / 金 / 冰蓝 / 银 四种玻璃球（按 aColorSpec.z 取档）
js = once_replace(
    js,
    "  vec3 col = resolveRoleColor(aColorSpec.x, aColorSpec.z, p.y) * aColorSpec.y * introFade;",
    "  vec3 col = resolveRoleColor(aColorSpec.x, aColorSpec.z, p.y) * aColorSpec.y * introFade;\n"
    "  if (kind == 16) {\n"
    "    float ballPick = aColorSpec.z;\n"
    "    vec3 ballCol = ballPick < 0.32 ? vec3(2.6, 0.34, 0.30) : (ballPick < 0.62 ? vec3(2.5, 1.35, 0.36) : (ballPick < 0.85 ? vec3(0.40, 1.15, 2.55) : vec3(1.45, 1.40, 1.50)));\n"
    "    col = ballCol * aColorSpec.y * introFade;\n"
    "  }",
    "detail-ball-color",
)
# ③ 朝向明暗：背面彩球压暗、彩灯略暗
js = once_replace(
    js,
    "  if (kind == 1 || kind == 2 || kind == 8) {\n    col *= mix(0.48 + 0.52 * smoothstep(-0.65, 0.65, facing), 1.0, morph * 0.65);",
    "  if (kind == 16) {\n"
    "    col *= mix(0.34, 1.0, smoothstep(-0.55, 0.45, facing));\n"
    "  } else if (kind == 15) {\n"
    "    col *= mix(0.55, 1.0, smoothstep(-0.60, 0.50, facing));\n"
    "  } else if (kind == 1 || kind == 2 || kind == 8) {\n"
    "    col *= mix(0.48 + 0.52 * smoothstep(-0.65, 0.65, facing), 1.0, morph * 0.65);",
    "detail-facing",
)
# ④ 点精灵尺寸上限：彩球 64px、彩灯 16px
js = once_replace(
    js,
    "  float maxSize = (kind == 6) ? 96.0\n    : ((kind == 12) ? 52.0\n    : ((kind == 5) ? 16.0",
    "  float maxSize = (kind == 6) ? 96.0\n    : ((kind == 12) ? 52.0\n    : ((kind == 16) ? 34.0\n    : ((kind == 15) ? 16.0\n    : ((kind == 5) ? 16.0",
    "detail-maxsize-head",
)
js = once_replace(
    js,
    ": ((kind == 4 || kind == 7) ? 9.0 : 12.0)))));",
    ": ((kind == 4 || kind == 7) ? 9.0 : 12.0)))))));",
    "detail-maxsize-tail",
)
# ⑤ 片元着色器：彩灯珠 = 小亮核 + 呼吸闪烁；玻璃彩球 = 球面漫反射 + 高光 + 边缘透光
js = once_replace(
    js,
    "    gain = 0.45;\n  } else {\n    glow = 0.95 * exp(-rr * 7.0) + 0.025 * exp(-rr * 2.0);",
    "    gain = 0.45;\n"
    "  } else if (v_kind == 15) {\n"
    "    float tw = 0.5 + 0.5 * sin(u_time * (2.1 + v_speed) + v_phase);\n"
    "    pulse = 0.34 + 0.66 * pow(tw, 1.7);\n"
    "    glow = 0.95 * exp(-rr * 21.0) + 0.11 * exp(-rr * 3.0);\n"
    "    gain = 0.80;\n"
    "  } else if (v_kind == 16) {\n"
    "    float zb = sqrt(max(0.0, 1.0 - rr));\n"
    "    vec3 nb = vec3(p.x, -p.y, zb);\n"
    "    float wrap = clamp((dot(nb, normalize(vec3(-0.40, 0.56, 0.72))) + 0.30) / 1.30, 0.0, 1.0);\n"
    "    float spec = pow(clamp(dot(nb, normalize(vec3(-0.34, 0.48, 0.81))), 0.0, 1.0), 58.0);\n"
    "    float spec2 = pow(clamp(dot(nb, normalize(vec3(0.52, -0.42, 0.74))), 0.0, 1.0), 16.0) * 0.05;\n"
    "    float rim = pow(1.0 - zb, 2.4);\n"
    "    float edge = 1.0 - smoothstep(0.90, 1.0, sqrt(rr));\n"
    "    vec3 body = v_color * (0.05 + 0.72 * wrap * wrap + 0.42 * rim * wrap);\n"
    "    body += vec3(1.0, 0.95, 0.88) * (spec * 1.15 + spec2);\n"
    "    body *= 0.94 + 0.06 * sin(u_time * 1.4 + v_phase);\n"
    "    fragColor = vec4(body * edge, 1.0);\n"
    "    return;\n"
    "  } else {\n    glow = 0.95 * exp(-rr * 7.0) + 0.025 * exp(-rr * 2.0);",
    "detail-fragment",
)
# ⑥ 粒子生成：在 rebuild() 末尾追加三组粒子
detail_gen = (
    # 彩灯串：沿主螺旋丝带等距排布的小灯珠，冷暖交替
    "const ledN=Math.max(28,d(520));"
    "for(let x=0;x<ledN;x++){const q0=Math.min(.985,(x+i.rand()*.9)/ledN),q1=Yn(q0),q2=Oa(q0),"
    "q3=q1[0]-.38*q2+i.between(.05,.13),q4=q1[2]+i.between(-.04,.04),q5=q3*Math.cos(q1[1]),q6=q3*Math.sin(q1[1]),"
    "q7=i.pick([4,0,2,1],[.38,.24,.26,.12]),q8=i.between(0,rn);"
    "r.push(q5,q4,q6);const qA=f(q5,q4,q6,15,i);o.push(qA[0],qA[1],qA[2]);"
    "a.push(q7,1,q8);l.push(i.between(.08,.12));c.push(i.between(0,rn));h.push(15);u.push(i.between(.25,.9))}"
    # 玻璃彩球：散布在树冠外层的枝面上（非沿丝带成串），红/金/冰蓝/银
    "const ballN=Math.max(12,d(190));"
    "for(let x=0;x<ballN;x++){const q0=i.rand()*.94+.03,q1=Yn(q0),q2=3.72*Math.pow(1-q0,.9),"
    "q3=q2*i.between(.70,.96),q4=q1[2]-i.between(.02,.16),q5=i.between(0,rn),"
    "q6=q3*Math.cos(q5),q8=q3*Math.sin(q5),q7=i.rand();"
    "r.push(q6,q4,q8);const qA=f(q6,q4,q8,16,i);o.push(qA[0],qA[1],qA[2]);"
    "a.push(0,i.between(.82,1.08),q7);l.push(i.between(.11,.225)*(i.rand()<.14?1.28:1));c.push(i.between(0,rn));h.push(16);u.push(i.between(.2,.4))}"
    # 星芒闪粉：整棵树的枝面均匀撒上会眨眼的十字星芒
    "for(let x=0;x<d(820);x++){const q0=Math.pow(i.rand(),.8)*.95,q1=Yn(q0),"
    "q2=q1[0]*Math.sqrt(i.between(.08,1)),q3=q1[1],q4=q1[2]+i.normal(0,.06),q5=i.pick([2,0,4],[.5,.3,.2]),"
    "q6=i.rand()<.06?i.between(.28,.38):i.between(.1,.2);"
    "g(q2*Math.cos(q3),q4,q2*Math.sin(q3),q5,i.between(1.0,1.5),.2,q6,10,i.between(.25,.85))}"
    "return this.particleCount=r.length/3+1,"
)
js = once_replace(js, "return this.particleCount=r.length/3+1,", detail_gen, "detail-generate")

# ---------------------------------------------------------------------------
# 5) 新增：打字机效果展示祝福文案，并且永不淡出（常驻）
# ---------------------------------------------------------------------------
persistent_fn = r'''async _showBlessingPersistent(){if(!this.introPoetry||this._poemLocked)return;this._poemLocked=!0,this.poetryRunId+=1;const e=this.poetryRunId;for(const n of this.poetryTimers)clearTimeout(n);this.poetryTimers=[],this.poetryToEl.textContent="",this.poetryLinesEl.innerHTML="";const t=this._preloadBlessingFonts(this.blessing),n=await this._waitForBlessingFonts(this.blessing,2200);if(e!==this.poetryRunId||!this.introPoetry)return;this.introPoetry.classList.toggle("poetry-font-ready",n),n||t.then(o=>{o&&e===this.poetryRunId&&this.introPoetry&&this.introPoetry.classList.add("poetry-font-ready")});const o=(a,l)=>{const c=setTimeout(a,l);return this.poetryTimers.push(c),c};this.introPoetry.classList.remove("hidden","is-fading"),requestAnimationFrame(()=>{e===this.poetryRunId&&this.introPoetry.classList.add("is-visible")});const a=document.createElement("span");a.className="typing-cursor";let l=240;const c=Array.from(this.blessing.to||"");c.forEach((h,u)=>{o(()=>{this.poetryToEl.textContent=c.slice(0,u+1).join(""),this.poetryToEl.appendChild(a)},l),l+=58}),l+=180;const lines=this.blessing.lines||[];let lastIdx=-1;lines.forEach((h,u)=>{h.trim()&&(lastIdx=u)});lines.forEach((h,u)=>{const d=Array.from(h),f=document.createElement("div"),g=!h.trim(),_=u===lastIdx&&!!h.trim();f.className="poetry-line"+(g?" poetry-gap":"")+(_?" poetry-sign":""),this.poetryLinesEl.appendChild(f);if(!d.length){l+=100;return}d.forEach((m,p)=>{o(()=>{f.textContent=d.slice(0,p+1).join(""),f.appendChild(a)},l),l+=44}),l+=150});o(()=>{a.remove()},l+520)}'''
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
/* 长信排版：长行自动均衡换行、段间留白、落款右对齐 */
.poetry-line { white-space: normal; overflow-wrap: anywhere; text-wrap: balance; }
.poetry-line.poetry-gap { min-height: .55em; }
.poetry-line.poetry-sign { text-align: right; margin-top: .4em; letter-spacing: .04em; }
/* 桌面端：祝福信在圣诞树右侧垂直居中 */
@media (min-width: 821px) {
  .poetry-letter {
    top: 50%; right: calc(5 * var(--view-w)); transform: translateY(-50%);
    max-width: calc(36 * var(--view-w)); padding: 16px 20px;
  }
  .poetry-to { font-size: clamp(18px, calc(1.9 * var(--view-w)), 26px); margin-bottom: 16px; }
  .poetry-lines {
    font-size: clamp(10px, min(1.62vw, 2.3vh), 24px);
    line-height: 1.72; letter-spacing: .05em;
  }
  .poetry-line.poetry-sign { padding-right: 4px; }
}
/* 手机竖屏：祝福信放在画面下方，配柔和暗色衬底 */
@media (max-width: 820px) {
  .poetry-letter {
    top: auto; bottom: calc(var(--view-safe-bottom) + 3.5vh);
    padding: 12px 10px 14px; border-radius: 16px;
    background: linear-gradient(180deg, rgba(4, 3, 6, 0) 0%, rgba(4, 3, 6, .68) 12%, rgba(4, 3, 6, .68) 86%, rgba(4, 3, 6, 0) 100%);
  }
  .poetry-to { margin-bottom: 6px; }
  .poetry-lines { font-size: clamp(14px, 4.15vw, 20px); line-height: 1.66; letter-spacing: .04em; }
  .poetry-line { min-height: 1.66em; }
  .poetry-line.poetry-gap { min-height: .5em; }
  .poetry-line.poetry-sign { margin-top: .5em; }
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
# 8) 字体自包含：按当前文案子集化 Long Cang / Great Vibes（woff），再内联进 HTML
# ---------------------------------------------------------------------------
ASCII_CHARS = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~"
FONT_JOBS = [
    ("Long Cang", "long-cang-subset.woff", "LongCang-Regular.ttf",
     "https://raw.githubusercontent.com/google/fonts/main/ofl/longcang/LongCang-Regular.ttf"),
    ("Great Vibes", "great-vibes-subset.woff", "GreatVibes-Regular.ttf",
     "https://raw.githubusercontent.com/google/fonts/main/ofl/greatvibes/GreatVibes-Regular.ttf"),
]
font_dir = os.path.join(SRC, "fonts")
font_texts = {
    "Long Cang": "".join([blessing.get("to") or ""] + (blessing.get("lines") or [])) + "圣诞快乐" + ASCII_CHARS,
    "Great Vibes": "Merry Christmas " + ASCII_CHARS,
}
cache_dir = os.path.join(BASE, ".fontcache")
os.makedirs(cache_dir, exist_ok=True)
for fam, out_name, ttf_name, url in FONT_JOBS:
    ttf_path = os.path.join(cache_dir, ttf_name)
    if not os.path.exists(ttf_path):
        try:
            urllib.request.urlretrieve(url, ttf_path)
        except Exception as ex:
            print(f"[warn] 无法下载字体 {ttf_name}: {ex}，沿用已有的 {out_name}")
            continue
    out_path = os.path.join(font_dir, out_name)
    try:
        from fontTools.ttLib import TTFont

        cmap = set()
        for table in TTFont(ttf_path).get("cmap").tables:
            cmap |= set(table.cmap.keys())
        missing = sorted({ch for ch in font_texts[fam] if ord(ch) not in cmap})
        if missing:
            print(f"[warn] {fam} 不含这些字符（将回退系统字体）：{''.join(missing)}")
        subprocess.run(
            ["pyftsubset", ttf_path, "--text=" + font_texts[fam], "--flavor=woff",
             "--output-file=" + out_path, "--layout-features=kern,liga,ccmp,locl", "--no-hinting"],
            check=True, capture_output=True,
        )
        print(f"[font] {out_name}: {os.path.getsize(out_path)} bytes")
    except Exception as ex:
        print(f"[warn] 字体子集化失败（{ex}），沿用已有的 {out_name}")

# ---------------------------------------------------------------------------
# 9) 把 woff 以 data URL 形式内联进 HTML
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