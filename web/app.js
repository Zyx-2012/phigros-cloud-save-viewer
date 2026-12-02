"use strict";
const $ = (id) => document.getElementById(id);
const escapeHTML = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const e = escapeHTML;
const titles = {overview:"成绩概览",b30:"Best 30",b50:"Best 50",pgr:"PGR · 谱面实力分析",info:"基本信息",history:"历史信息",records:"全部成绩",suggestions:"推分参考",catalog:"曲目图鉴",account:"账号与存档"};
const levels = ["EZ","HD","IN","AT"];
const colors = {EZ:"#83c9ad",HD:"#89c0df",IN:"#ee9bac",AT:"#c2a7e1"};
let csrf = "", data = {}, catalog = [], view = "overview", qrGeneration = 0, qrTimer;
let recordPage = 0, catalogPage = 0, suggestionPage = 0, artRevision = 0;
let historyData = {snapshots:[], changes:[]};

async function api(path, options = {}) {
  const response = await fetch(path, {cache:"no-store", ...options,
    headers:{"X-Phi-Local":csrf, ...options.headers}});
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(typeof detail.detail === "string" ? detail.detail : `请求失败 (${response.status})`);
  }
  return response.json();
}
function post(path, body) {
  return api(path, {method:"POST", ...(body ? {body:JSON.stringify(body),headers:{"Content-Type":"application/json"}} : {})});
}
function notice(message, error = false) {
  $("notice").hidden = !message;
  $("notice").textContent = message;
  $("notice").classList.toggle("error", error);
}
async function busy(button, operation) {
  button.disabled = true;
  try { await operation(); } catch (error) { notice(error.message, true); }
  finally { button.disabled = false; updateActions(); }
}
function date(value) { return value ? new Date(value).toLocaleString("zh-CN", {hour12:false}) : "尚未读取"; }
function art(id) { return `/api/art/${encodeURIComponent(id)}?v=${artRevision}`; }
function scoreCard(record, label, phi = false) {
  if (!record) return `<div class="score-missing">${e(label)} · 暂无成绩 / 计为 0 RKS</div>`;
  return `<button class="score-card${phi ? " phi" : ""}" data-song="${e(record.id)}" aria-label="${e(record.title)} ${e(record.level)} 成绩详情"><span class="rank-tag">${e(label)}</span><img loading="lazy" src="${art(record.id)}" alt="曲绘"><div class="score-info"><h3 title="${e(record.title)}">${e(record.title)}</h3><div class="score-number">${record.score.toString().padStart(7,"0")}</div><div class="score-sub"><span>${record.acc.toFixed(2)}%</span><span>${e(record.grade)}</span></div><div class="score-level"><span class="level-${e(record.level)}">${e(record.level)} ${record.difficulty?.toFixed(1) ?? "?"}</span><span>${record.rks.toFixed(4)}</span></div></div></button>`;
}
function switchView(next) {
  if (!titles[next]) return;
  view = next;
  for (const key of Object.keys(titles)) $(`view-${key}`).hidden = key !== next || (!data.report && !["catalog","account"].includes(key));
  document.querySelectorAll(".nav").forEach((button) => button.classList.toggle("active",button.dataset.view === next));
  $("page-title").textContent = titles[next];
  $("empty").hidden = !!data.report || ["catalog","account"].includes(next);
  if (next === "records") renderRecords();
  if (next === "catalog") renderCatalog();
  if (next === "suggestions") renderSuggestions();
  if (["b30","b50","pgr"].includes(next) && data.report) {
    $(`view-${next}`).append($("report-panel"));
    $("report-heading").textContent = {b30:"B30 · P3 + B27 + Overflow",b50:"B50 · P3 + 47 条扩展成绩",pgr:"PGR · B30 与谱面实力分析"}[next];
    $("download").textContent = `下载 ${next.toUpperCase()} PNG`;
    $("analyze-tags").hidden = next !== "pgr";
    $("analysis-status").hidden = next !== "pgr";
    $("analysis-status").textContent = ({not_calculated:"尚未计算。点击上方“计算谱面实力”，确认发送谱面成绩后，雷达图和强弱词条才会显示在报告下方。重启或更新存档后需要重新计算。",insufficient:"已计算，但上游返回的有效投票或成绩样本不足；不会生成虚假结果。",ready:"谱面实力已计算，雷达图与强弱词条位于下方报告的“B30 数据分析”区域。"})[data.analysis_status || "not_calculated"];
    const url = `/api/reports/${next}?v=${encodeURIComponent(data.synced_at)}&art=${artRevision}`;
    if ($("report-frame").getAttribute("src") !== url) $("report-frame").src = url;
    requestAnimationFrame(sizeReport);
  }
  if (next === "info") renderInfo();
  if (next === "history") renderHistory();
}

function sizeReport() {
  const frame = $("report-frame"), doc = frame.contentDocument;
  if (!doc?.body || !["b30","b50","pgr"].includes(view) || !data.report) return;
  const scale = Math.min(1, $("report-viewport").clientWidth / 1200);
  const height = Math.max(doc.body.scrollHeight, doc.documentElement.scrollHeight);
  frame.style.transform = `scale(${scale})`; frame.style.height = `${height}px`;
  $("report-viewport").style.height = `${height * scale}px`;
}
$("report-frame").addEventListener("load", () => {
  sizeReport();
  $("report-frame").contentDocument?.fonts?.ready.then(sizeReport);
});
window.addEventListener("resize",sizeReport);

function renderInfo() {
  const groups = [["玩家资料",data.user],["游戏进度",data.progress],["云存档摘要",data.summary],["游戏设置",data.settings]];
  $("info-content").innerHTML = groups.map(([title, value]) => `<section class="panel archive-panel"><h3>${e(title)}</h3><dl>${Object.entries(value || {}).map(([key,val]) => `<div><dt>${e(key)}</dt><dd>${e(typeof val === "object" ? JSON.stringify(val) : val)}</dd></div>`).join("") || '<p class="subtle">存档未提供此项信息</p>'}</dl></section>`).join("");
}
function renderHistory() {
  const rows = historyData.snapshots;
  $("history-count").textContent = `${rows.length} / ${historyData.limit || 100} 个本地快照`;
  $("history-note").textContent = historyData.note || "";
  $("history-rows").innerHTML = rows.map((r,i) => `<tr><td>${e(date(r.at))}</td><td>${r.source === "cloud" ? "云存档" : "离线导入"}</td><td>${r.rks.toFixed(4)}</td><td>${i && rows[i-1].source === r.source ? (r.rks - rows[i-1].rks).toFixed(4) : "—"}</td></tr>`).reverse().join("");
  if (rows.length) {
    const values = rows.map((r)=>r.rks), low = Math.floor(Math.min(...values)*10)/10, high = Math.max(low+0.1, Math.ceil(Math.max(...values)*10)/10);
    const points = rows.map((r,i)=>`${45+i*800/Math.max(1,rows.length-1)},${185-(r.rks-low)/(high-low)*150}`).join(" ");
    $("history-chart").innerHTML = `<svg viewBox="0 0 900 230" role="img" aria-label="本地观察 RKS 趋势，横轴为快照顺序"><path d="M45 30 V185 H850" fill="none" stroke="currentColor"/><polyline points="${points}" fill="none" stroke="#64c9ce" stroke-width="3"/><text x="0" y="35" fill="currentColor">${high.toFixed(2)}</text><text x="0" y="185" fill="currentColor">${low.toFixed(2)}</text><text x="45" y="220" fill="currentColor">${e(date(rows[0].at))}</text><text x="850" y="220" text-anchor="end" fill="currentColor">${e(date(rows.at(-1).at))}</text></svg>`;
  } else $("history-chart").textContent = "暂无本地历史；同步或导入后开始记录。";
  $("history-changes").innerHTML = historyData.changes.map((r) => `<article class="panel"><strong>${e(r.after?.title || r.before?.title || r.id)} · ${e(r.level)}</strong><p>${r.before ? `${r.before.score} / ${r.before.acc.toFixed(2)}%` : "无记录"} → ${r.after ? `${r.after.score} / ${r.after.acc.toFixed(2)}%` : "本次存档中缺失"}</p></article>`).join("") || '<p class="subtle">暂无可比较的成绩变化。</p>';
}
function updateActions() {
  $("sync").disabled = !data.bound;
  for (const id of ["download","preview-image","cache-art"]) $(id).disabled = !data.report;
  $("forget").disabled = !data.bound && !data.report;
}
async function refresh() {
  data = await api("/api/dashboard");
  historyData = data.report ? await api("/api/history") : {snapshots:[],changes:[]};
  $("connection").textContent = data.bound ? "TapTap 已绑定" : data.report ? "离线导入" : "尚未绑定";
  $("connection").classList.toggle("bound", !!data.bound);
  $("bind").textContent = data.bound ? "账号设置" : "绑定 TapTap";
  $("account-status").textContent = data.bound ? `${data.nickname} · ${data.region === "global" ? "国际服" : "国服"} · 凭据已加密保存在本机` : "尚未绑定 TapTap。离线导入不会建立账号绑定。";
  $("region").value = data.region || "cn";
  $("dashboard").hidden = !data.report;
  updateActions();
  if (data.report) {
    const report = data.report;
    $("nickname").textContent = data.nickname;
    $("intro").textContent = data.user?.selfIntro || "只读存档 · 本地计算 · 你的节奏记录";
    $("source-label").textContent = data.source === "cloud" ? "CLOUD ARCHIVE / 云存档" : "LOCAL IMPORT / 非实时云成绩";
    $("updated").textContent = date(data.synced_at);
    $("metric-rks").textContent = report.rks.toFixed(4);
    $("cloud-rks").textContent = data.summary ? `云端 RKS ${Number(data.summary.rankingScore).toFixed(4)} · 本地按定数表重算` : "P3 + B27 · 本地计算值";
    const sum = (key) => Object.values(report.stats).reduce((total, stat) => total + stat[key], 0);
    $("metric-played").textContent = sum("played"); $("metric-phi").textContent = sum("phi"); $("metric-fc").textContent = sum("fc");
    $("stats").replaceChildren();
    for (const level of levels) {
      const stat = report.stats[level];
      const max = catalog.filter((song) => song.difficulties[level] > 0).length || 1;
      const row = document.createElement("div"); row.className = "stat-row";
      row.innerHTML = `<span class="stat-level level-${level}">${level}</span><div class="stat-track"><div class="stat-fill"></div></div><span class="stat-values">${stat.played} / ${stat.cleared} / ${stat.fc} / ${stat.phi}</span>`;
      // Inline styles are deliberately absent from HTML; CSSOM assignments are CSP-safe.
      row.querySelector(".stat-fill").style.width = `${Math.min(100,stat.played / max * 100)}%`;
      row.querySelector(".stat-fill").style.backgroundColor = colors[level];
      $("stats").append(row);
    }
    const rank = data.progress?.challengeModeRank ?? data.summary?.challengeModeRank ?? "—";
    const money = data.progress?.money;
    const summary = [["数据来源",data.source === "cloud" ? "TapTap 云存档" : "手动导入 · 非实时云档"],["课题模式编码",rank],["Data 原始分单位",Array.isArray(money) ? money.join(" / ") : "—"],["云存档更新",date(data.summary?.updatedAt)],["本地曲目表",`${data.catalog_count} 首`]];
    $("archive-summary").innerHTML = summary.map(([key,value]) => `<div><dt>${e(key)}</dt><dd>${e(value)}</dd></div>`).join("");
    $("highlights").innerHTML = report.best.slice(0,3).map((r,i) => scoreCard(r,`B${i+1}`)).join("");

    if (report.warnings.length) notice(`定数警告（${report.warnings.length}）：${report.warnings.slice(0,5).join("；")}。本地 RKS 可能与游戏不同。`,true);
  } else {
    // Clearing the backend is insufficient: remove the previous player's DOM and image too.
    for (const id of ["nickname","intro","updated","source-label","metric-rks","cloud-rks","metric-played","metric-phi","metric-fc","stats","archive-summary","highlights","record-rows","record-count","record-pages","suggestion-grid","suggestion-pages","detail-content","detail-title"]) $(id).replaceChildren();
    $("b30-image").removeAttribute("src");
    $("report-frame").src = "about:blank";
    for (const id of ["info-content","history-count","history-note","history-chart","history-rows","history-changes"]) $(id).replaceChildren();
    $("detail-dialog").close(); $("image-dialog").close();
    recordPage = suggestionPage = 0;
  }
  switchView(view);
}
function pagination(id, total, page, size, callback) {
  const pages = Math.max(1, Math.ceil(total / size));
  const container = $(id); container.replaceChildren();
  const previous = document.createElement("button"), next = document.createElement("button"), label = document.createElement("span");
  previous.textContent = "上一页"; next.textContent = "下一页";
  previous.className = next.className = "button secondary";
  previous.disabled = page <= 0; next.disabled = page >= pages-1;
  label.textContent = `${page+1} / ${pages}`;
  previous.onclick = () => callback(page-1); next.onclick = () => callback(page+1);
  container.append(previous,label,next);
}
function renderRecords() {
  const query = $("record-search").value.toLocaleLowerCase();
  let records = (data.report?.records || []).filter((r) => `${r.title} ${r.id} ${r.composer}`.toLocaleLowerCase().includes(query) && (!$("record-level").value || r.level === $("record-level").value) && (!$("record-grade").value || r.grade === $("record-grade").value));
  const sort = $("record-sort").value;
  records = records.slice().sort((a,b) => (b[sort] || 0)-(a[sort] || 0));
  $("record-count").textContent = `${records.length} 条成绩 · 点击曲名查看所有难度`;
  $("record-rows").innerHTML = records.slice(recordPage*40,recordPage*40+40).map((r) => `<tr><td><button data-song="${e(r.id)}">${e(r.title)}<small>${e(r.composer || r.id)}</small></button></td><td class="level-${e(r.level)}">${e(r.level)} ${r.difficulty?.toFixed(1) ?? "未知"}</td><td>${r.score.toLocaleString()}</td><td>${r.acc.toFixed(4)}%</td><td>${r.rks.toFixed(4)}</td><td>${e(r.grade)}</td></tr>`).join("") || '<tr><td colspan="6">没有符合条件的成绩。</td></tr>';
  pagination("record-pages",records.length,recordPage,40,(p) => {recordPage=p;renderRecords();});
}
function renderCatalog() {
  const query = $("catalog-search").value.toLocaleLowerCase(), level = $("catalog-level").value;
  const min = Number($("catalog-min").value || 0), max = Number($("catalog-max").value || 99);
  const hasRange = !!($("catalog-min").value || $("catalog-max").value);
  const songs = catalog.filter((song) => `${song.title} ${song.id} ${song.composer} ${Object.values(song.charters || {}).join(" ")}`.toLocaleLowerCase().includes(query) && (Object.entries(song.difficulties).some(([key,value]) => (!level || level===key) && value>0 && value>=min && value<=max) || (!hasRange && ["SP","LY"].includes(level) && song.videos?.[level])));
  $("catalog-count").textContent = `${songs.length} 首曲目`;
  $("catalog-grid").innerHTML = songs.slice(catalogPage*36,catalogPage*36+36).map((song) => `<article class="catalog-item"><button class="catalog-title" data-song="${e(song.id)}"><strong>${e(song.title)}</strong><small>${e(song.composer || song.id)}</small></button><div class="chart-list">${chartRows(song)}</div></article>`).join("") || '<p class="subtle">没有符合条件的曲目。</p>';
  pagination("catalog-pages",songs.length,catalogPage,36,(p) => {catalogPage=p;renderCatalog();});
}
function chartRows(song) {
  return ["EZ","HD","IN","AT","SP","LY"].filter((level) => song.difficulties?.[level] > 0 || (["SP","LY"].includes(level) && song.videos?.[level])).map((level) => {
    const value = song.difficulties?.[level], video = song.videos?.[level];
    const label = value > 0 ? value.toFixed(1) : "定数待确认";
    const charter = song.charters?.[level] || "未知";
    return `<div class="chart-row"><strong class="level-${level}">${level} ${label}</strong><span>谱师：${e(charter)}${value > 0 ? "" : " · 仅视频标题记载"}</span>${video ? `<a href="${e(video)}" target="_blank" rel="noopener noreferrer" aria-label="${e(song.title)} ${level} 的谱面确认视频">${video.includes("?p=") ? "视频" : "视频首页"} ↗</a>` : '<span class="video-missing">视频未匹配</span>'}</div>`;
  }).join("");
}
function renderSuggestions() {
  const records = data.report?.suggestions || [];
  $("suggestion-grid").innerHTML = records.slice(suggestionPage*24,suggestionPage*24+24).map((r) => `<article class="suggestion-item"><h3>${e(r.title)} <span class="level-${e(r.level)}">${r.level} ${r.difficulty.toFixed(1)}</span></h3><div class="target"><span>${r.played ? r.acc.toFixed(2)+"%" : "未游玩"} →</span><strong>${r.requires_ap ? "AP · 满分" : r.target_acc.toFixed(2)+"%"}</strong></div><small>${r.requires_ap ? "AP 后重选 P3 + B27" : "P3 + B27 联合模拟"} · +${r.gain.toFixed(4)} RKS · 独立估算</small></article>`).join("") || '<p class="subtle">暂无可用推分参考，请先导入或同步成绩。</p>';
  pagination("suggestion-pages",records.length,suggestionPage,24,(p) => {suggestionPage=p;renderSuggestions();});
}
function showSong(id) {
  const song = catalog.find((item) => item.id===id) || {id,title:id,difficulties:{}};
  $("detail-title").textContent = song.title;
  const records = (data.report?.records || []).filter((item) => item.id===id);
  $("detail-content").innerHTML = `<img src="${art(id)}" alt="曲绘"><p>${e(song.id)}<br>曲师：${e(song.composer || "未知")}<br>画师：${e(song.illustrator || "未知")}</p><div class="chart-list">${chartRows(song)}</div><dl>${Object.entries(song.difficulties).filter(([,value]) => value>0).map(([key,value]) => {const record=records.find((r)=>r.level===key);return `<div><dt class="level-${key}">${key} ${value.toFixed(1)}</dt><dd>${record ? `${record.score.toLocaleString()} / ${record.acc.toFixed(2)}% / ${e(record.grade)}` : "未游玩"}</dd></div>`;}).join("")}</dl>`;
  $("detail-dialog").showModal();
}
async function syncCloud() {
  notice("正在读取云存档，请稍候……");
  await post("/api/sync");
  notice("已同步最新云存档。查询与图片均在本地生成。");
  await refresh();
}
async function bind() {
  const generation = ++qrGeneration;
  $("qr").hidden=true; $("qr-link").hidden=true; $("qr-status").textContent="正在向 TapTap 申请二维码……";
  $("login-dialog").showModal();
  try {
    const qr = await post("/api/auth/start",{region:$("region").value});
    if (generation!==qrGeneration) return;
    $("qr").src=qr.qr_image; $("qr").hidden=false; $("qr-link").href=qr.url; $("qr-link").hidden=false;
    const expires=Date.parse(qr.expires_at);
    async function poll() {
      if (generation!==qrGeneration) return;
      const remaining=Math.ceil((expires-Date.now())/1000);
      if (remaining<=0) {$("qr-status").textContent="二维码已过期，请关闭后重新申请。";return;}
      $("qr-status").textContent=`等待扫码确认 · 剩余 ${remaining} 秒`;
      try {
        const result=await post("/api/auth/poll",{id:qr.id});
        if (generation!==qrGeneration) return;
        if (result.status==="bound") {
          ++qrGeneration; $("login-dialog").close(); notice("TapTap 已绑定，正在同步存档……");
          await refresh(); await syncCloud(); return;
        }
        qrTimer=setTimeout(poll,Math.max(2,result.interval || qr.interval)*1000);
      } catch(error) {if(generation===qrGeneration) $("qr-status").textContent=error.message; else notice(error.message,true);}
    }
    qrTimer=setTimeout(poll,qr.interval*1000);
  } catch(error) {if(generation===qrGeneration) $("qr-status").textContent=error.message;}
}
function cancelLogin() {
  ++qrGeneration; clearTimeout(qrTimer); $("login-dialog").close();
  post("/api/auth/cancel").catch((error)=>notice(error.message,true));
}

document.addEventListener("click",(event)=>{
  const navigation=event.target.closest("[data-view]"); if(navigation) switchView(navigation.dataset.view);
  const song=event.target.closest("[data-song]"); if(song) showSong(song.dataset.song);
});
$("bind").onclick=()=>data.bound ? switchView("account") : bind();
$("empty-bind").onclick=$("account-bind").onclick=bind;
$("close-login").onclick=cancelLogin;
$("login-dialog").addEventListener("cancel",(event)=>{event.preventDefault();cancelLogin();});
$("close-detail").onclick=()=>$("detail-dialog").close();
$("close-image").onclick=()=>$("image-dialog").close();
$("sync").onclick=()=>busy($("sync"),syncCloud);
$("forget").onclick=()=>{
  if(!confirm("清除本工具保存的账号凭据和成绩缓存？不会删除游戏云存档。"))return;
  busy($("forget"),async()=>{await post("/api/forget");notice("本地账号与成绩数据已清除。");await refresh();});
};
$("import").onclick=$("empty-import").onclick=()=>$("save-file").click();
$("save-file").onchange=()=>busy($("import"),async()=>{
  const file=$("save-file").files[0]; if(!file)return;
  if(file.size>8*1024*1024)throw new Error("存档不能超过 8 MiB");
  const form=new FormData();form.append("file",file);
  await api("/api/import",{method:"POST",body:form}); $("save-file").value="";
  notice("已导入本地存档；当前展示并非实时云成绩。"); await refresh(); switchView("overview");
});
$("download").onclick=()=>{
  const mode=["b30","b50","pgr"].includes(view) ? view : "b30";
  const link=document.createElement("a");link.href=`/api/report-images/${mode}.png`;link.download=`Phigros-${mode.toUpperCase()}.png`;document.body.append(link);link.click();link.remove();
};
$("preview-image").onclick=()=>{$("b30-image").src=`/api/report-images/${["b30","b50","pgr"].includes(view)?view:"b30"}.png?v=${Date.now()}`;$("image-dialog").showModal();};
$("analyze-tags").onclick=()=>{
  if(!confirm("计算需要向 PhiHub（phib19.top）发送当前存档各谱面的曲目 ID、难度、分数、ACC 和 FC 状态；不会发送账号令牌、昵称或其他个人资料。是否继续？"))return;
  busy($("analyze-tags"),async()=>{notice("正在请求谱面实力分析……");const result=await post("/api/chart-analysis");data.analysis_status=result.insufficient ? "insufficient" : "ready";notice(result.insufficient ? "分析已返回，但有效投票或成绩样本不足。" : "谱面实力分析已更新。");++artRevision;switchView("pgr");});
};
$("cache-art").onclick=()=>busy($("cache-art"),async()=>{
  notice("正在从开源资源仓库下载 B30 曲绘，首次可能需要一些时间……");
  const result=await post("/api/artwork/cache");++artRevision;
  notice(`曲绘缓存：新增 ${result.downloaded}，已有 ${result.cached}，失败 ${result.failed}${result.failed ? "。可检查网络后重试；缺图仍能生成图片。" : "。"}`);
  await refresh();
});
for(const id of ["record-search","record-level","record-grade","record-sort"])$(id).addEventListener("input",()=>{recordPage=0;renderRecords();});
for(const id of ["catalog-search","catalog-level","catalog-min","catalog-max"])$(id).addEventListener("input",()=>{catalogPage=0;renderCatalog();});
(async()=>{
  try {
    csrf=(await api("/api/session")).csrf;
    catalog=(await api("/api/catalog")).songs;
    await refresh(); renderCatalog();
  } catch(error) {notice(`初始化失败：${error.message}`,true);}
})();
