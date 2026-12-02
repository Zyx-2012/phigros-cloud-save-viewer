# Phi Local · Phigros 云存档信息查询

Phi Local（Phigros Cloud Save Viewer）是在自己电脑上运行的 Phigros 查分工具。你可以用 TapTap 扫码查询已上传的云存档，也可以导入本地存档离线查看成绩。打开浏览器即可查看 RKS、B30、B50、谱面信息和历史成绩，并导出 PNG 长图。

## Windows 便携版

1. 到 [GitHub Releases](https://github.com/Zyx-2012/phigros-cloud-save-viewer/releases) 下载 `phigros-cloud-save-viewer-v1.0.0-windows-x64.zip`。
2. 将整个 ZIP 解压到有写入权限的目录，双击 `start.bat`。浏览器会打开 [http://127.0.0.1:8765](http://127.0.0.1:8765)。
3. 使用期间保留启动窗口。按 Ctrl+C 或关闭窗口可停止服务。

便携版面向 Windows x64，自带 Python、Node.js 和应用依赖。导出 PNG 优先使用系统 Microsoft Edge。若未安装 Edge，便携版会尝试联网下载 Playwright Chromium 到解压目录的 `runtime/browsers/`。下载失败时仍可启动网页，PNG 导出可能不可用。

## 查询与导入

### 查询云存档

先在 Phigros 内手动上传最新云存档，再在网页点击「绑定 TapTap」，用 TapTap App 扫码确认。绑定后会尝试读取云存档，也可手动点「同步云存档」刷新，间隔至少 30 秒。国际服入口为实验功能，当前可用性尚未确认。

### 导入本地存档

点击「导入本地存档」，选择云存档 ZIP / `.save`，或由 PhiCloudAction 解析的 JSON。下面是一个可用于试用的合成成绩示例。

```json
{
  "gameRecord": {
    "Credits.Frums": {
      "IN": { "score": 950000, "acc": 98.5, "fc": false }
    }
  }
}
```

导入支持离线使用。界面会标记存档来源，后续同步已绑定账号时会切换回该账号的云存档。

## 功能

- **成绩概览与检索**　查看云端 RKS、本地重算 RKS、通关统计和课题模式信息，按难度、评级、分数、ACC 或定数查询全曲成绩。
- **B30、B50 和 PGR 报告**　预览并导出 1200 像素宽的 PNG 长图。首次可点击「补全报告曲绘」按需下载配图。
- **推分参考**　模拟目标 ACC 或 AP 后的 RKS 变化。B30 总 RKS 为 `(P3 + B27) / 30`，P3 曲目可同时入选 B27。B50 展示扩展成绩，沿用 B30 的 RKS 算法。
- **图鉴与历史**　查询曲目、谱师、定数与已匹配的 B 站谱面确认视频。历史页保留本机实际读取的同来源存档快照，最多 100 条。

本地计算使用随项目附带的定数快照。游戏调整定数或新增曲目后，若云端 RKS 与重算结果有出入，请核对定数版本和存档更新时间。

## 数据与联网

- 服务监听本机回环地址 `127.0.0.1`，适用于个人本机使用。扫码授权用于登录和读取本人云存档，应用没有修改成绩或上传游戏存档的入口。
- 凭据与成绩缓存在 `.local/`。Windows 使用当前用户的 DPAPI，其他系统使用 Fernet 和本地密钥文件。解绑会清除本工具的本地账号与成绩。需要分享程序时，请发送原始发行 ZIP。
- 扫码、同步和补全曲绘需要联网。PGR 的「计算谱面实力」经确认后向 PhiHub 提交谱面 ID、难度、分数、ACC 和 FC。报告的其余计算和本地 PNG 渲染可离线进行。

## 从源码启动

需要 Python 3.11+ 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。报告模板需要 PATH 上的 Node.js，PNG 导出默认使用 Microsoft Edge。

```sh
uv sync --locked --no-dev
uv run --no-sync python run.py
```

访问 [http://127.0.0.1:8765](http://127.0.0.1:8765)。端口冲突时可用 `uv run --no-sync python run.py --port 8766`。Windows 实机验证使用 x64，其他平台的运行情况尚未验证。

运行源码测试可执行 `uv sync --locked` 和 `uv run --no-sync pytest`。Windows 便携包构建入口为 `scripts/build_windows_release.py`，使用 Windows x64 CPython 3.14.7 和官方 Node.js 26.7.0 Windows x64 ZIP 内的 `node.exe`，并校验 Node SHA-256。

## 许可

项目代码采用 GPL-3.0-or-later，曲绘、头像等游戏素材的权利归各自权利人。本项目是社区工具，与 Pigeon Games、TapTap 无官方隶属关系。上游版本、组件及许可见 [THIRD_PARTY.md](THIRD_PARTY.md)，完整许可见 [LICENSE](LICENSE)。
