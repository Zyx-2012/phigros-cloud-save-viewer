# 开源来源、版本与许可

本项目复用成熟登录、解密解析及 phi-plugin 报告模板，另写本地网页和适配层；不需要部署 QQ/Yunzai。

## 随仓库保存的源码

| 上游 | 固定 commit | 使用范围 | 许可 |
|---|---|---|---|
| [wms26/Phi-CloudAction-python](https://github.com/wms26/Phi-CloudAction-python) | `28b70904e728a3337543cdf1a8cd93146a48b337` | `vendor/Phi-CloudAction-python`；云存档 ZIP 解密、gameRecord/gameProgress v6 等结构解析；`data/difficulty.tsv` 定数 | GPL-3.0-or-later，原文 `vendor/Phi-CloudAction-python/LICENSE` |
| [BL-BlueLighting/PhigrosLibrary-CSharp](https://github.com/BL-BlueLighting/PhigrosLibrary-CSharp) | `443373224830c93bb96e1ba731ac119eb874e158` | `vendor/PhigrosLibrary/python`；TapTap 设备码、轮询和 LeanCloud 令牌交换、Summary、定数读取；测试夹具创建 | GPL-3.0；原文 `vendor/PhigrosLibrary/LICENSE` 和 `python/LICENSE` |
| [Catrong/phi-plugin](https://github.com/Catrong/phi-plugin) | `4087863361d4a7bc0981bbbd5af2295ddf8d15c7` | 部分检出；使用 b19 模板、样式和分析代码并在适配层修改；`data/songs.tsv` 复制 `resources/info/info.csv`（Tab 分隔） | 代码 GPL-3.0（根 `LICENSE`）；resources 附 Apache-2.0（`resources/LICENSE`） |
| [art-template](https://github.com/aui/art-template) | 4.13.2 | 仅保存浏览器编译器 `third_party/art-template/template-web.cjs`，由 Node 使用；不依赖 npm 安装 | MIT，见 `third_party/art-template/LICENSE` |

依赖锁定在 `uv.lock`；两个实际运行上游 Python 包都由 `pyproject.toml` 的本地 path 安装，不跟随远程 HEAD 自动变化。

### 本地改动

- `vendor/Phi-CloudAction-python/PhiCloudAction/logger.py` 改为标准库命名 logger + NullHandler，避免上游导入时移除 root handlers、创建文件日志、泄露调试凭据。
- 上述修改的可复核补丁：`third_party/patches/phicloudaction-quiet-logging.patch`。
- `phi_local/data.py` 再次将该上游 logger 置于禁用输出级别；`tests/test_upstream_isolation.py` 验证导入不改变应用 root handlers。
- 仓库附带 phi-plugin 报告所用的部分源码和资源。模板的本地适配见 `scripts/render_report.cjs` 和 `web/report-local.css`。
- B30 不调用 PhiCloudAction.getBest：该实现会排除已选 Phi，而 phi-plugin 当前 `model/save/Save.js` 的 `getB19()` 允许 P3 与 B27 重复。本地在 `phi_local/scores.py` 按后者实现并回归。

## 曲绘

- [Catrong/phi-plugin-ill](https://github.com/Catrong/phi-plugin-ill)，固定 commit `5112c09b586ef12ca11dc756198c0dde092c2256`，路径 `illLow/<song-id>.png`。
- 用户点击“补全报告曲绘”后，应用按需下载并缓存曲绘。URL 固定，应用会校验曲目 ID、限制文件大小和像素数，并禁止重定向。缓存文件以曲目 ID 的 SHA-256 命名。
- **曲绘版权仍归游戏与原作者**；仓库代码许可证不自动赋予游戏素材的商业再利用权。报告使用上游提供的 PHI 字体及本机 CJK 字体。
- `data/artwork/` 是运行时生成的曲绘缓存。

## 头像与谱面标签

- 头像资源来自上述固定版本 phi-plugin 的 `resources/html/avatar/`，权利归游戏与素材原作者。
- 谱面实力由 [PhiHub](https://www.phib19.top/api-impl) 的公开分析接口计算，标签体系参考 [空游小站](https://kyou.net.cn/songs)。两者的数据许可和运营独立；该项目不复制或宣称拥有其数据库。用户确认后才上传谱面成绩，字段见 README。

## 谱面确认视频索引

- B 站 [咕的岛鸽的 Phigros 谱面确认合集](https://space.bilibili.com/521730845/channel/collectiondetail?sid=4741934)。`data/chart_videos.json` 保存公开合集标题与 BV 号，`data/chart_video_pages.json` 保存公开分 P 名称映射；不下载或分发视频。
- `scripts/fetch_chart_videos.py` 与 `scripts/fetch_chart_video_pages.py` 可手动更新公开索引，只发送合集 ID / BV 号，不发送玩家数据。曲名必须唯一且精确匹配，每个难度的视频必须唯一；无法确定的保持空缺。链接只有在用户点击时才会打开 B 站。
- 合集视频里的旧谱、SP 或 LY 不保证当前版本可游玩；视频标题不能证明定数或谱师，本地快照未提供的显示未知。

## 本项目代码

Windows 分发包另含 CPython 3.14.7（随包 `runtime/python/LICENSE.txt`）、Node.js 26.7.0（`runtime/node/LICENSE`）和 `uv.lock` 锁定的 Python 依赖（各自 `.dist-info` 内含相应许可）。未内置浏览器；没有系统 Edge 时由 Playwright 按需下载 Chromium，请遵循其相关许可。Node 可执行文件 SHA-256 与官方 26.7.0 发布清单核对。

`phi_local/`、`web/`、`run.py`、`scripts/` 和 `tests/` 按 **GPL-3.0-or-later** 提供，许可证全文见根 `LICENSE`。报告适配公开模板，不保证与所有机器人主题完全一致。

Phigros 与 TapTap 的名称属于各自权利人。本工具不是官方产品，不提供游戏修改、改分或上传存档功能。
