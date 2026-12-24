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
# 祝福照片（album.json + make_photos.py 生成）同样以 data URL 内联
album = json.load(open(os.path.join(BASE, "album.json"), encoding="utf-8"))
album_js = []
for item in album:
    raw = open(os.path.join(SRC, "blessing_photos", item["photo"]), "rb").read()
    album_js.append({
        "id": item["id"], "chapter": item["chapter"],
        "url": "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii"),
        "letter": item["letter"],
    })
album_literal = json.dumps(album_js, ensure_ascii=False)
assert "</script" not in album_literal and "<!--" not in album_literal
audio_js = ('Db="./audio/fireworks/",WIN_AUDIO=' + json.dumps(audio_map, ensure_ascii=False)
            + ',WIN_ALBUM=' + album_literal)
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
    "    vec3 ballCol = ballPick < 0.32 ? vec3(2.95, 0.56, 1.16) : (ballPick < 0.62 ? vec3(2.8, 1.52, 1.22) : (ballPick < 0.85 ? vec3(2.62, 1.92, 2.34) : vec3(2.12, 1.76, 1.96)));\n"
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
    "    body += vec3(1.0, 0.94, 0.97) * (spec * 1.15 + spec2);\n"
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

# 4.8) 粉色主题：新增「樱粉星河」并设为默认主题（圣诞树 / 星 / 丝带 / 烟花 / 文字全部转粉）
_pink_theme = (
    'blushPink:{id:"blushPink",name:"樱粉星河",'
    'swatch:"linear-gradient(135deg, #ffd6e7 0%, #ff86b8 100%)",'
    'accent:"#ffb3d1",accentSoft:"rgba(255, 179, 209, 0.26)",'
    'palette:[[2.95,1.05,1.72],[2.45,.74,1.38],[3.25,2.35,2.8],[1.8,.58,1.12],[3.6,1.8,2.4]],'
    'starBody:[3.8,2.15,2.6],starCore:[10.2,8.5,9.2],'
    'skyBase:[.008,.003,.007],skyGlow:[.024,.008,.018],floorHaze:[.042,.015,.028],'
    'ribbonColor:[3.05,1.35,2.05],'
    'textColor:"#ffe3ef",textShadow:"0 1px 2px #000, 0 0 6px #ffb6d5, 0 0 18px #ff7cb4",'
    'sparkColors:[[3.9,1.95,2.75],[3.7,2.55,3.25],[4.2,3.7,4.0]]},'
)
js = once_replace(
    js,
    'As={pinkGold:{id:"pinkGold"',
    'As={' + _pink_theme + 'pinkGold:{id:"pinkGold"',
    "pink-theme-add",
)
js = once_replace(
    js,
    'this.themeId="classicEmerald",this.targetTheme=As[this.themeId]',
    'this.themeId="blushPink",this.targetTheme=As[this.themeId]',
    "pink-theme-default",
)
# 照片挂件画框：金铜色 → 玫瑰粉金
js = once_replace(js, 'color:"#a47944"', 'color:"#b87692"', "pink-frame-metal")
js = once_replace(
    js,
    'setThemeAccent(t){this.themeAccent.set(t);const n=new $t("#ffffff").lerp(this.themeAccent,.15);',
    'setThemeAccent(t){this.themeAccent.set(t);const n=new $t("#ffffff").lerp(this.themeAccent,.55);',
    "pink-frame-tint",
)
js = once_replace(
    js,
    'c.addColorStop(0,"#f8dfaf"),c.addColorStop(.24,"#d9a85b"),c.addColorStop(.5,"#8f642f"),c.addColorStop(.76,"#ebc587"),c.addColorStop(1,"#a27035")',
    'c.addColorStop(0,"#fde7f1"),c.addColorStop(.24,"#dfa3bd"),c.addColorStop(.5,"#9a5a77"),c.addColorStop(.76,"#f3bdd4"),c.addColorStop(1,"#b36f8e")',
    "pink-frame-gradient",
)
js = once_replace(
    js,
    'l.addColorStop(0,"rgba(255, 220, 151, 0.18)"),l.addColorStop(.45,"rgba(255, 210, 125, 0.06)"),l.addColorStop(1,"rgba(255, 190, 80, 0)")',
    'l.addColorStop(0,"rgba(255, 196, 224, 0.2)"),l.addColorStop(.45,"rgba(255, 170, 208, 0.07)"),l.addColorStop(1,"rgba(255, 130, 190, 0)")',
    "pink-frame-glow",
)

# ---------------------------------------------------------------------------
# 5) 新增：打字机效果展示祝福文案，并且永不淡出（常驻）
# ---------------------------------------------------------------------------
persistent_fn = r'''async _showBlessingPersistent(){if(!this.introPoetry||this._poemLocked)return;this._poemLocked=!0,this.poetryRunId+=1;const e=this.poetryRunId;for(const n of this.poetryTimers)clearTimeout(n);this.poetryTimers=[],this.poetryToEl.textContent="",this.poetryLinesEl.innerHTML="";const t=this._preloadBlessingFonts(this.blessing),n=await this._waitForBlessingFonts(this.blessing,2200);if(e!==this.poetryRunId||!this.introPoetry)return;this.introPoetry.classList.toggle("poetry-font-ready",n),n||t.then(o=>{o&&e===this.poetryRunId&&this.introPoetry&&this.introPoetry.classList.add("poetry-font-ready")});const o=(a,l)=>{const c=setTimeout(a,l);return this.poetryTimers.push(c),c};this.introPoetry.classList.remove("hidden","is-fading"),requestAnimationFrame(()=>{e===this.poetryRunId&&this.introPoetry.classList.add("is-visible")});const a=document.createElement("span");a.className="typing-cursor";let l=240;const c=Array.from(this.blessing.to||"");c.forEach((h,u)=>{o(()=>{this.poetryToEl.textContent=c.slice(0,u+1).join(""),this.poetryToEl.appendChild(a)},l),l+=58}),l+=180;const lines=this.blessing.lines||[];let lastIdx=-1;lines.forEach((h,u)=>{h.trim()&&(lastIdx=u)});lines.forEach((h,u)=>{const d=Array.from(h),f=document.createElement("div"),g=!h.trim(),_=u===lastIdx&&!!h.trim();f.className="poetry-line"+(g?" poetry-gap":"")+(_?" poetry-sign":""),this.poetryLinesEl.appendChild(f);if(!d.length){l+=100;return}d.forEach((m,p)=>{o(()=>{f.textContent=d.slice(0,p+1).join(""),f.appendChild(a)},l),l+=44}),l+=150});o(()=>{a.remove()},l+520),o(()=>{e===this.poetryRunId&&this._winOnTypingDone()},l+640)}'''
js = once_replace(
    js,
    "_initGreeting(){this.greetingEl.textContent=this.savedGreeting}",
    persistent_fn + "_initGreeting(){this.greetingEl.textContent=this.savedGreeting}",
    "add-persistent-method",
)

# ---------------------------------------------------------------------------
# 5.5) 星河来信：祝福照片挂件 · 点击树顶星星让星云散开 · 点击照片读信
# ---------------------------------------------------------------------------
win_methods_fn = r'''/* ================= 星河来信：星星引导 · 星云散开 · 祝福照片 · 信纸 ================= */
_winAddAlbum(){window.__win=this;try{const w=this.experience.photoWall;WIN_ALBUM.forEach(p=>{w.addPhoto({id:p.id,dataUrl:p.url})});const qi=w.items.find(x=>x.id==="quiet");qi&&(qi.scatterBase.y+=2.8);w.visible||w.setVisible(!0)}catch(err){console.warn("WIN album init failed",err)}}
_winOnTypingDone(){if(this._winGuideReady)return;this._winGuideReady=!0;this._winBindEvents();this._winTick()}
_winBindEvents(){if(this._winBound)return;this._winBound=!0;window.__win=this;const ex=this.experience,cv=ex.canvas,down={x:0,y:0,t:0};
cv.addEventListener("pointerdown",e=>{down.x=e.clientX;down.y=e.clientY;down.t=performance.now()},{passive:!0});
cv.addEventListener("pointerup",e=>{if(e.pointerType==="mouse"&&e.button!==0)return;if(!this._winGuideReady||this._winLetterOpen)return;if(Math.hypot(e.clientX-down.x,e.clientY-down.y)>10||performance.now()-down.t>520)return;if(ex.dragging&&ex.dragging.size)return;const info=this._winStarInfo();if(!info||Math.hypot(e.clientX-info.x,e.clientY-info.y)>info.r)return;if(ex.mode==="TREE"&&ex.scatterFactor<=.04)this._winStarTap();else if(ex.mode==="SCATTER"&&ex.scatterFactor>=.4)this._winBackToTree()});
window.addEventListener("resize",()=>{this._winGuideReady&&this._winUpdateGuide()},{passive:!0});
window.addEventListener("keydown",e=>{if(e.key==="Escape"&&this._winLetterOpen){e.preventDefault();this._winCloseLetter()}})}
_winStarInfo(){const ex=this.experience,tp=ex.treeParticles,su=tp.starUniforms,cam=ex.camera,cv=ex.canvas;const i0=su.u_intro.value,v0=su.u_countdownVisibility.value;let t=(i0-.70)/.22;t=t<0?0:t>1?1:t;const starP=t*t*(3-2*t)*v0;if(starP<=.05)return null;tp.starPoints.updateMatrixWorld();const g=tp.starGeometry.attributes.position,sc0=Math.max(0,Math.min(1,ex.scatterFactor)),sm0=sc0*sc0*(3-2*sc0),gy=g.getY(0),v=tp._starHitPoint.set(g.getX(0),gy+(5.1-gy)*sm0,g.getZ(0));v.applyMatrix4(tp.starPoints.matrixWorld).applyMatrix4(cam.matrixWorldInverse);const depth=-v.z;v.applyMatrix4(cam.projectionMatrix);const rect=cv.getBoundingClientRect(),x=rect.left+(v.x*.5+.5)*rect.width,y=rect.top+(1-(v.y*.5+.5))*rect.height,pop=starP*(1+.34*Math.sin(starP*Math.PI)),px=Math.min(224,Math.max(2,1.62*2.15*su.u_pixelScale.value*pop/Math.max(depth,.1)));return{x,y,r:Math.max(38,px*.58)}}
_winStarTap(){const ex=this.experience;if(ex.mode!=="TREE"||this._winScattering)return;this._winScattering=!0;try{this.sound&&this.sound.playSfx("explode")}catch(err){}try{const c=ex._crownVec||ex._hitPoint.set(0,9.9,0);ex.sparkBurst.trigger(c,ex.targetTheme.sparkColors);ex.treeParticles.triggerPulse(c)}catch(err){}this._winAddAlbum();this.introPoetry&&this.introPoetry.classList.add("poetry-dismissed");ex.setMode("SCATTER");try{this.syncModeUI()}catch(err){}setTimeout(()=>{this._winScattering=!1},900)}
_winBuildGuideDom(){if(!this._winGuide){const g=document.createElement("div");g.id="win-star-guide";g.setAttribute("aria-hidden","true");g.innerHTML='<div class="win-star-ring"></div>';document.body.appendChild(g);this._winGuide=g}}
_winFlashHint(){const g=this._winGuide;if(!g)return;clearTimeout(this._winFlashTimer);g.classList.remove("is-on");void g.offsetWidth;g.classList.add("is-on");this._winFlashTimer=setTimeout(()=>{g.classList.remove("is-on")},2400)}
_winUpdateGuide(){const ex=this.experience;this._winGuide||this._winBuildGuideDom();const g=this._winGuide;let key="";if(this._winGuideReady&&!this._winLetterOpen){if(ex.mode==="TREE"&&ex.scatterFactor<.05)key="tree";else if(ex.mode==="SCATTER"&&ex.scatterFactor>.45)key="scatter"}if(this._winHintKey!==key){this._winHintKey=key;if(key){const info=this._winStarInfo();if(info){g.style.transform="translate3d("+info.x.toFixed(1)+"px,"+info.y.toFixed(1)+"px,0)";const r=Math.round(info.r+8);g._r=r;g.style.setProperty("--r",r+"px");this._winFlashHint()}}else{clearTimeout(this._winFlashTimer);g.classList.remove("is-on")}}if(key&&g.classList.contains("is-on")){const info=this._winStarInfo();if(info){g.style.transform="translate3d("+info.x.toFixed(1)+"px,"+info.y.toFixed(1)+"px,0)";const r=Math.round(info.r+8);g._r!==r&&(g._r=r,g.style.setProperty("--r",r+"px"))}}}
_winTick(){if(this._winRaf)return;const step=()=>{this._winRaf=requestAnimationFrame(step);this._winUpdateGuide()};this._winRaf=requestAnimationFrame(step)}
_winOnFocusChange(id){if(id){if(!WIN_ALBUM.some(p=>p.id===id))return;clearTimeout(this._winFocusTimer);this.experience.photoWall.visible||this.experience.photoWall.setVisible(!0);this._winFocusTimer=setTimeout(()=>{const ex=this.experience;ex.mode==="FOCUS"&&ex.focusedPhotoId===id&&this._winOpenLetter(id)},760)}else{clearTimeout(this._winFocusTimer);this._winLetterOpen&&this._winHideLetter()}}
_winEnsureLetterDom(){if(this._winLetterEl)return this._winLetterEl;const el=document.createElement("div");el.id="win-letter";el.className="win-letter";el.setAttribute("aria-hidden","true");el.innerHTML='<div class="win-letter-paper" role="dialog" aria-modal="true" aria-label="星河来信"><div class="win-letter-head"><span class="win-letter-star">✦</span><span class="win-letter-chapter" id="win-letter-chapter"></span><span class="win-letter-star">✦</span></div><div class="win-letter-greet" id="win-letter-greet"></div><div class="win-letter-body" id="win-letter-body"></div><div class="win-letter-sign" id="win-letter-sign"><div class="win-letter-sign-name">你最好的朋友 <span class="win-letter-vibes">YinXue</span></div><div class="win-letter-date">2026 · 圣诞夜</div></div><div class="win-seal" aria-hidden="true">菡</div><button class="win-letter-close" type="button">轻轻合上</button></div>';document.body.appendChild(el);el.addEventListener("click",e=>{e.target===el&&this._winCloseLetter()});el.querySelector(".win-letter-close").addEventListener("click",()=>this._winCloseLetter());this._winLetterEl=el;return el}
_winOpenLetter(id){const p=WIN_ALBUM.find(q=>q.id===id);if(!p)return;const el=this._winEnsureLetterDom(),ch=el.querySelector("#win-letter-chapter"),gr=el.querySelector("#win-letter-greet"),body=el.querySelector("#win-letter-body"),sign=el.querySelector("#win-letter-sign");ch.textContent="星河来信 · "+p.chapter;gr.textContent=p.letter.greet;gr.style.setProperty("--i","0");body.innerHTML="";p.letter.paras.forEach((txt,i)=>{const d=document.createElement("p");d.textContent=txt;d.style.setProperty("--i",String(i+1));body.appendChild(d)});const ni=p.letter.paras.length+1;sign.style.setProperty("--i",String(ni));el.style.setProperty("--seal-delay",(.32+ni*.085).toFixed(2)+"s");el.classList.remove("is-open");void el.offsetWidth;el.setAttribute("aria-hidden","false");el.classList.add("is-open");this._winLetterOpen=!0;this._winLetterId=id}
_winHideLetter(){if(!this._winLetterEl)return;this._winLetterOpen=!1;this._winLetterId=null;this._winLetterEl.classList.remove("is-open");this._winLetterEl.setAttribute("aria-hidden","true")}
_winCloseLetter(){if(!this._winLetterOpen)return;this._winHideLetter();this.experience.mode==="FOCUS"&&this.experience.exitFocus()}
_winBackToTree(){const ex=this.experience;if(ex.mode==="TREE")return;clearTimeout(this._winFocusTimer);this._winLetterOpen&&this._winHideLetter();ex.mode==="FOCUS"&&ex.exitFocus("TREE");ex.setMode("TREE");try{this.syncModeUI();this.sound&&this.sound.playSfx("gather")}catch(err){}this.introPoetry&&this.introPoetry.classList.remove("poetry-dismissed");this._winScatterQuiet=!1}'''
js = once_replace(
    js,
    "_initGreeting(){this.greetingEl.textContent=this.savedGreeting}",
    win_methods_fn + "_initGreeting(){this.greetingEl.textContent=this.savedGreeting}",
    "add-win-letter-methods",
)
# 页面初始化时把六张祝福照片挂到 3D 照片墙上（平时透明，星云散开时浮现）
js = once_replace(
    js,
    "this.storedPhotosReady=this._loadStoredPhotos(),new yb(",
    "this.storedPhotosReady=this._loadStoredPhotos(),new yb(",
    "win-album-preload",
)
# 聚焦某张照片时打开对应的信；退回星云时合上信
js = once_replace(
    js,
    'onFocusChange:h=>{i==null||i.syncModeUI(),h&&e.playSfx("flip")}',
    'onFocusChange:h=>{i==null||i.syncModeUI(),h&&e.playSfx("flip"),i&&i._winOnFocusChange(h)}',
    "win-focus-hook",
)

# 星云态：六张祝福照片适度放大，并在底部给「轻触一张照片」提示条留出空间
js = once_replace(
    js,
    "const R=(.05+1.15*u)*c*Math.min(1,.8+i.aspect*.2)*xs(Math.sqrt(14/this.items.length),.76,1);",
    "const R=(.05+1.15*u)*c*Math.min(1,.8+i.aspect*.2)*xs(Math.sqrt(14/this.items.length),.76,1)*(this.items.length===6?1.85:1);",
    "win-photo-scale",
)
js = once_replace(
    js,
    "d.screenPos.x=xs(d.screenPos.x-v,-o+d.screenRadius,o-d.screenRadius),d.screenPos.y=xs(d.screenPos.y-R,-1+d.screenRadius,1-d.screenRadius),g.screenPos.x=xs(g.screenPos.x+v,-o+g.screenRadius,o-g.screenRadius),g.screenPos.y=xs(g.screenPos.y+R,-1+g.screenRadius,1-g.screenRadius)",
    "d.screenPos.x=xs(d.screenPos.x-v,-o+d.screenRadius,o-d.screenRadius),d.screenPos.y=xs(d.screenPos.y-R,-.64+d.screenRadius,1-d.screenRadius),g.screenPos.x=xs(g.screenPos.x+v,-o+g.screenRadius,o-g.screenRadius),g.screenPos.y=xs(g.screenPos.y+R,-.64+g.screenRadius,1-g.screenRadius)",
    "win-photo-bottom-safe",
)

# ---------------------------------------------------------------------------
# 6) CSS 覆盖：隐藏一切交互界面/按钮/提示，只保留画面与文字
# ---------------------------------------------------------------------------
override_css = """
/* ===== 定制：隐藏全部交互界面与按钮，只保留星河画面与祝福文字 ===== */
:root { --accent: #ffb3d1; --accent-soft: rgba(255, 179, 209, .26); --greeting-color: #ffe3ef; --greeting-shadow: 0 1px 2px #000, 0 0 6px #ffb6d5, 0 0 18px #ff7cb4; }
html, body { background: #10050b; }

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

win_css = r""".poetry-to { color: #ffe3ef; }
.poetry-lines { color: #ffe8f2f5 !important; text-shadow: 0 2px 8px rgba(30, 4, 14, .94), 0 0 16px rgba(255, 128, 186, .42) !important; }
.poetry-line.poetry-sign { color: #ffd4e5; }
/* ===== 星河来信：树顶星星引导 ===== */
#intro-poetry.poetry-dismissed { opacity: 0; transform: translateY(-10px) scale(.985); filter: blur(3px); transition: opacity .8s ease, transform .9s ease, filter .9s ease; }
#win-star-guide { position: fixed; left: 0; top: 0; z-index: 6; pointer-events: none; opacity: 1; will-change: transform; }
.win-star-ring { position: absolute; left: 0; top: 0; width: var(--r, 120px); height: var(--r, 120px); margin: calc(var(--r, 120px) * -.5) 0 0 calc(var(--r, 120px) * -.5); border-radius: 50%; border: 2px solid rgba(255, 221, 237, .95); opacity: 0; box-shadow: 0 0 34px rgba(255, 146, 202, .72), 0 0 84px rgba(255, 104, 178, .38), inset 0 0 30px rgba(255, 186, 220, .48); background: radial-gradient(circle, rgba(255, 228, 242, 0) 54%, rgba(255, 178, 216, .24) 72%, rgba(255, 134, 190, 0) 82%); will-change: transform, opacity; }
.win-star-ring::before { content: ""; position: absolute; inset: -26%; border-radius: 50%; background: radial-gradient(circle, rgba(255, 246, 251, .72) 0%, rgba(255, 196, 224, .34) 34%, rgba(255, 128, 186, 0) 68%); opacity: 0; }
#win-star-guide.is-on .win-star-ring { animation: winStarFlash 1.1s ease-in-out 2 both; }
#win-star-guide.is-on .win-star-ring::before { animation: winStarCoreFlash 1.1s ease-in-out 2 both; }
@keyframes winStarFlash { 0%, 100% { opacity: 0; transform: scale(.82); } 40% { opacity: 1; transform: scale(1.08); } 62% { opacity: .85; transform: scale(1.02); } 82% { opacity: .25; transform: scale(.99); } }
@keyframes winStarCoreFlash { 0%, 100% { opacity: 0; transform: scale(.7); } 42% { opacity: 1; transform: scale(1.08); } 70% { opacity: .35; transform: scale(1.18); } }
#win-scatter-ui { display: none !important; }

/* ===== 星云散开后的提示与返回 ===== */
#win-scatter-ui { position: fixed; left: 0; right: 0; top: calc(env(safe-area-inset-top, 0px) + 16px); bottom: auto; z-index: 5; display: flex; flex-direction: row; flex-wrap: wrap; justify-content: center; align-items: center; gap: 10px 16px; padding: 0 14px; box-sizing: border-box; pointer-events: none; opacity: 0; transition: opacity .9s ease; }
#win-scatter-ui.is-on { opacity: 1; }
.win-scatter-tip { font-family: "Long Cang", "Kaiti SC", "STKaiti", serif; font-size: clamp(18px, 4.7vw, 24px); letter-spacing: .14em; color: #ffeac3; padding: 7px 20px 8px; border-radius: 999px; background: rgba(12, 8, 5, .36); -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px); text-shadow: 0 0 14px rgba(255, 196, 110, .6), 0 1px 2px rgba(0, 0, 0, .7); transition: opacity 1.4s ease, transform .6s ease; animation: winTipBreath 3.2s ease-in-out infinite; }
#win-scatter-ui.is-quiet .win-scatter-tip { opacity: 0; transform: translateY(-6px); animation: none; }
.win-return-btn { pointer-events: auto; font-family: "Long Cang", "Kaiti SC", "STKaiti", serif; font-size: clamp(15px, 3.9vw, 19px); letter-spacing: .1em; color: #f6e3bd; background: rgba(24, 16, 9, .42); border: 1px solid rgba(255, 220, 160, .34); border-radius: 999px; padding: 6px 20px 7px; cursor: pointer; -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px); transition: background .3s ease, border-color .3s ease, box-shadow .3s ease, transform .3s ease; }
.win-return-btn:hover { background: rgba(64, 42, 20, .55); border-color: rgba(255, 228, 172, .65); box-shadow: 0 0 20px rgba(255, 198, 116, .28); transform: translateY(-1px); }
.win-return-btn:active { transform: scale(.96); }

/* ===== 信纸弹层 ===== */
#win-letter { position: fixed; inset: 0; z-index: 30; display: flex; align-items: center; justify-content: center; padding: max(16px, 2.6vh) 16px; opacity: 0; visibility: hidden; transition: opacity .4s ease, visibility 0s linear .4s; background: radial-gradient(ellipse at 50% 46%, rgba(22, 14, 8, .22) 0%, rgba(6, 4, 9, .62) 62%, rgba(3, 2, 6, .82) 100%); -webkit-backdrop-filter: blur(5px) saturate(.9); backdrop-filter: blur(5px) saturate(.9); }
#win-letter.is-open { opacity: 1; visibility: visible; transition: opacity .4s ease, visibility 0s; }
.win-letter-paper { position: relative; box-sizing: border-box; width: min(88vw, 540px); max-height: calc(100dvh - 28px); overflow: auto; -webkit-overflow-scrolling: touch; scrollbar-width: none; padding: clamp(24px, 4.4vh, 42px) clamp(22px, 5.4vw, 52px) clamp(20px, 3.4vh, 32px); border-radius: 5px 5px 7px 7px; color: #4a2b36; opacity: 0; transform: translateY(34px) scale(.9) rotate(-1.8deg); transform-origin: 50% 55%; transition: transform .66s cubic-bezier(.2, .9, .25, 1), opacity .42s ease; box-shadow: 0 38px 92px rgba(0, 0, 0, .68), 0 12px 30px rgba(0, 0, 0, .52), 0 2px 0 rgba(255, 242, 248, .55), 0 0 0 1px rgba(255, 214, 230, .46), 0 0 88px rgba(255, 138, 194, .18); background-color: #f9e8ef;
  background-image:
    linear-gradient(180deg, rgba(255, 255, 255, 0) 33.35%, rgba(126, 74, 96, .09) 33.78%, rgba(255, 255, 255, .38) 34.02%, rgba(255, 255, 255, 0) 34.7%),
    linear-gradient(180deg, rgba(255, 255, 255, 0) 66.1%, rgba(126, 74, 96, .075) 66.55%, rgba(255, 255, 255, .3) 66.8%, rgba(255, 255, 255, 0) 67.45%),
    linear-gradient(90deg, rgba(255, 255, 255, 0) 49.55%, rgba(126, 74, 96, .055) 49.9%, rgba(255, 255, 255, .2) 50.1%, rgba(255, 255, 255, 0) 50.55%),
    radial-gradient(120% 80% at 14% 4%, rgba(255, 250, 252, .74) 0%, rgba(255, 250, 252, 0) 55%),
    radial-gradient(110% 90% at 100% 100%, rgba(186, 108, 138, .28) 0%, rgba(214, 150, 176, 0) 62%),
    url("__WIN_PAPER_TILE__"),
    linear-gradient(158deg, #fdf2f7 0%, #f7e0ea 46%, #f0cfdd 100%);
  background-size: auto, auto, auto, auto, auto, 512px 512px, auto;
  background-repeat: no-repeat, no-repeat, no-repeat, no-repeat, no-repeat, repeat, no-repeat;
  background-blend-mode: multiply, multiply, multiply, normal, normal, multiply, normal; }
.win-letter-paper::-webkit-scrollbar { display: none; }
.win-letter-paper::before { content: ""; position: absolute; inset: 9px; border: 1px solid rgba(188, 112, 138, .46); border-radius: 3px; box-shadow: 0 0 0 3px rgba(255, 244, 249, .36), inset 0 0 0 3px rgba(255, 244, 249, .28), inset 0 0 0 4px rgba(188, 112, 138, .16); pointer-events: none; }
.win-letter-paper::after { content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none; box-shadow: inset 0 0 72px rgba(154, 86, 110, .2), inset 0 0 18px rgba(255, 246, 250, .32), inset 0 1px 0 rgba(255, 255, 255, .8), inset 0 -16px 28px rgba(140, 76, 100, .13); background: radial-gradient(120% 70% at 50% 0%, rgba(255, 248, 251, .28) 0%, rgba(255, 248, 251, 0) 45%), radial-gradient(130% 80% at 50% 120%, rgba(136, 72, 96, .13) 0%, rgba(136, 72, 96, 0) 55%); }
#win-letter.is-open .win-letter-paper { opacity: 1; transform: translateY(0) scale(1) rotate(-.6deg); }
.win-letter-head { display: flex; align-items: center; justify-content: center; gap: 12px; margin-bottom: clamp(14px, 2.4vh, 22px); font-family: "Songti SC", "Noto Serif SC", "STSong", serif; font-size: 12px; letter-spacing: .42em; color: #b26a87; opacity: 0; transition: opacity .6s ease .12s; }
#win-letter.is-open .win-letter-head { opacity: .95; }
.win-letter-star { font-size: 11px; letter-spacing: 0; color: #e584ac; text-shadow: 0 0 8px rgba(240, 130, 180, .55); }
.win-letter-chapter { padding-left: .42em; }
.win-letter-greet, .win-letter-body p, .win-letter-sign { opacity: 0; transform: translateY(12px); transition: opacity .55s ease, transform .62s cubic-bezier(.2, .8, .25, 1); transition-delay: calc(.16s + var(--i, 0) * .085s); }
#win-letter.is-open .win-letter-greet, #win-letter.is-open .win-letter-body p, #win-letter.is-open .win-letter-sign { opacity: 1; transform: translateY(0); }
.win-letter-greet { font-family: "Long Cang", "Kaiti SC", "STKaiti", serif; font-size: clamp(28px, 7vw, 36px); line-height: 1.3; color: #482733; margin-bottom: .26em; letter-spacing: .04em; }
.win-letter-body { font-family: "Long Cang", "Kaiti SC", "STKaiti", serif; font-size: clamp(20px, 5.4vw, 27px); line-height: 1.86; letter-spacing: .045em; color: #4a2b38; text-shadow: 0 .4px .25px rgba(74, 38, 52, .32); }
.win-letter-body p { margin: 0 0 .4em; }
.win-letter-body p:last-child { margin-bottom: 0; }
.win-letter-sign { margin-top: clamp(14px, 2.6vh, 24px); text-align: right; padding-right: 8px; font-family: "Long Cang", "Kaiti SC", "STKaiti", serif; color: #4d2b3a; }
.win-letter-sign-name { font-size: clamp(20px, 5.2vw, 26px); letter-spacing: .04em; }
.win-letter-vibes { font-family: "Great Vibes", cursive; font-size: 1.32em; line-height: 1; margin-left: 4px; color: #a84b6e; display: inline-block; transform: translateY(2px); }
.win-letter-date { font-family: "Songti SC", "Noto Serif SC", "STSong", serif; font-size: 12px; letter-spacing: .28em; color: #b06f88; margin-top: 4px; padding-right: 4px; }
.win-seal { position: absolute; right: clamp(16px, 4vw, 30px); top: clamp(14px, 2.6vh, 24px); width: 46px; height: 46px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-family: "Long Cang", "Kaiti SC", serif; font-size: 25px; line-height: 1; color: #fbead9; background: radial-gradient(circle at 34% 30%, #e06a92 0%, #c33d68 52%, #8f2249 100%); box-shadow: inset 0 0 0 2px rgba(255, 224, 236, .32), inset 0 2px 5px rgba(255, 255, 255, .25), inset 0 -3px 6px rgba(82, 14, 38, .45), 0 4px 10px rgba(92, 18, 46, .38); transform: rotate(-9deg) scale(0); opacity: 0; transition: transform .5s cubic-bezier(.34, 1.56, .64, 1), opacity .3s ease; transition-delay: var(--seal-delay, .7s); pointer-events: none; }
#win-letter.is-open .win-seal { transform: rotate(-9deg) scale(1); opacity: .94; }
.win-letter-close { display: block; margin: clamp(14px, 2.2vh, 20px) auto 0; padding: 6px 26px 7px; font-family: "Long Cang", "Kaiti SC", "STKaiti", serif; font-size: clamp(18px, 4.6vw, 22px); line-height: 1.3; letter-spacing: .16em; color: #964a66; background: transparent; border: 1px solid rgba(178, 100, 128, .52); border-radius: 999px; cursor: pointer; opacity: 0; transition: opacity .45s ease .5s, background .25s ease, border-color .25s ease, box-shadow .25s ease, color .25s ease; }
#win-letter.is-open .win-letter-close { opacity: .92; }
.win-letter-close:hover { background: rgba(206, 110, 146, .12); border-color: rgba(168, 86, 116, .82); box-shadow: 0 0 16px rgba(236, 132, 178, .26); color: #6d2f48; }
.win-letter-close:active { background: rgba(206, 110, 146, .2); }
@media (max-width: 420px) {
  .win-letter-paper { width: min(90vw, 540px); padding-left: 22px; padding-right: 22px; }
  .win-seal { width: 40px; height: 40px; font-size: 22px; }
}
@media (prefers-reduced-motion: reduce) {
  .win-star-ring, .win-star-ring::before, .win-star-ring::after, .win-star-tip, .win-scatter-tip { animation: none; }
}"""
css = css + override_css + "\n" + win_css
_paper_path = os.path.join(SRC, "letter_paper.png")
_paper_uri = "data:image/png;base64," + base64.b64encode(open(_paper_path, "rb").read()).decode("ascii")
assert "__WIN_PAPER_TILE__" in css
css = css.replace("__WIN_PAPER_TILE__", _paper_uri)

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
album_texts = []
for _it in album:
    album_texts.extend(_it.get("lines") or [])
    album_texts.append(_it.get("chapter") or "")
    _lt = _it.get("letter") or {}
    album_texts.append(_lt.get("greet") or "")
    album_texts.extend(_lt.get("paras") or [])
font_texts = {
    "Long Cang": "".join([blessing.get("to") or ""] + (blessing.get("lines") or []) + album_texts)
    + "圣诞快乐星河来信第一二三四五六封若菡：你最好的朋友轻轻合上菡轻触张照片读一封树顶的星星让星云散开回到圣诞树·✦" + ASCII_CHARS,
    "Great Vibes": "Merry Christmas YinXue" + ASCII_CHARS,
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