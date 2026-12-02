/* Bridge only: actual cards, panels and histogram come from pinned phi-plugin. */
const fs = require("node:fs");
const path = require("node:path");
const template = require("../third_party/art-template/template-web.cjs");
const { version } = require("../package.json");
const root = path.resolve(__dirname, "..");
const upstream = path.join(root, "vendor/phi-plugin");

async function main() {
  const input = JSON.parse(fs.readFileSync(0, "utf8"));
  const source = fs.readFileSync(path.join(upstream, "model/game/b30Analysis.js"), "utf8");
  const {buildRksHistogram, getB30AnalysisRecords} = await import("data:text/javascript;base64," + Buffer.from(source).toString("base64"));
  let markup = fs.readFileSync(path.join(upstream, "resources/html/b19/b19.art"), "utf8");
  markup = markup.replace("{{extend defaultLayout}}", "");
  markup = markup.replace(/{{block 'css'}}([\s\S]*?){{\/block}}/, (_, css) => css);
  markup = markup.replace("{{block 'main'}}", "").replace(/{{\/block}}\s*$/, "");
  // Upstream player ID uses raw HTML. Local names must always be escaped by the engine.
  markup = markup.replace("{{#gameuser.PlayerId}}", "{{gameuser.PlayerId}}");
  markup = markup.replace(/<p>维度标签体系参考自 @空游小站（kyou.net.cn）<\/p>\s*<p>有效选票或逐标签成绩样本不足，请前往 phib19.top 或使用 \/settag 进行谱面标签投票<\/p>/,
    '<p>本地没有谱面投票数据，或上游返回的有效票与样本不足。</p><p>请使用“计算谱面实力”；标签体系参考空游小站，计算由 PhiHub 提供。</p>');
  if (input.mode === "b50") markup = markup.replace("B30 数据分析", "B50 扩展成绩 · RKS 仍按 P3+B27");
  const histogram = buildRksHistogram(getB30AnalysisRecords(input));
  const data = {
    ...input, themeInfo:null, theme:"default", renderNoJs:true,
    _res_path:"/report-assets/", _plugin:"Phi Local · Phi-Plugin template", Version:{ver:`v${version}`},
    b30Analysis:{histogram, tagAnalysis:input.tagAnalysis || null, showTags:input.mode === "pgr", histogramWide:input.mode !== "pgr"}
  };
  const html = template.render(markup, data, {cache:false, minimize:false, escape:true});
  const banner = input.testonly ? '<p class="local-note">合成测试数据 · 所有成绩、RKS 与统计均为测试生成，不代表真实玩家记录</p>' : '';
  process.stdout.write('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>Phi Local '+input.mode.toUpperCase()+'</title><link rel="stylesheet" href="/report-assets/html/common/common.css"></head><body><div class="background"><img src="'+input.background+'" alt="background"></div>'+banner+html+'<link rel="stylesheet" href="/static/report-local.css"><p class="local-note">'+ (input.source === "cloud" ? '本地云档报告' : '离线导入 · 非实时云成绩') +'<br>无全服平均 ACC，不显示 Avg 顶签；图中 AVG 仅为有效槽位 RKS 均值。<br>RKS 固定除以 30；Overflow 不参与计算；曲绘缺失时显示占位。</p></body></html>');
}
main().catch(() => { process.stderr.write("Local template rendering failed\n"); process.exitCode=1; });
