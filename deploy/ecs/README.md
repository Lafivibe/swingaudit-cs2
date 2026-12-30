# 阿里云部署

目标：阿里云 ECS（Ubuntu 22.04，2 核 / 2 GiB），线上 HTTPS 公开入口：**https://cs2.lafivibe.com/**。

当前采用 Python 独立环境 + systemd + Nginx（含 HTTPS 反向代理）。Docker 文件作为备用路线保留；本机房实测 Docker 官方仓库连接失败。

## 预览

在本机 PowerShell 运行 `preview.ps1`，保持连接窗口打开，再访问 http://127.0.0.1:18080 。网页实际运行在阿里云服务器，SSH 只提供私有访问通道。关闭本机后，服务器仍运行，但本机预览通道会断开。

## 服务器路径

- 当前版本：`/opt/round-observatory/current`
- 版本目录：`/opt/round-observatory/releases/ecs-20261102T153351Z`
- Python 环境：`/opt/round-observatory/venv`
- 模型配置：`/etc/round-observatory/app.env`（仅 root 可读，不随代码归档；默认使用智谱 `glm-4-flash`，填入 `ZHIPU_API_KEY=` 即可启用；如需回切实验室 `qwen3.8-27b`，设置 `ROUND_LLM_PROVIDER=lab` 与 `ROUND_LAB_BASE_URL` / `ROUND_LAB_API_KEY`，见 `deploy/ecs/app.env.example`）
- 用户研究记录：`/var/lib/round-observatory/visitors`
- 服务：`round-observatory.service`
- Nginx 配置：`/etc/nginx/conf.d/round-observatory.conf`
- 应用端口：`127.0.0.1:7860`，隔离反代入口：`8090` 与回环预览入口：`127.0.0.1:8080`
- 运行时数据：通过 `python backend/build_runtime_store.py` 生成的 `data/runtime/` 分年 Gzip 切片（云端发布包自动排除 102 MB 冗余单体 JSON，大幅降低常驻内存）
- 2 GiB 交换文件：`/swap-round-observatory`；原 fstab 已备份。

## 常用维护

```bash
systemctl status round-observatory --no-pager
journalctl -u round-observatory -n 50 --no-pager
systemctl restart round-observatory
curl -fsS http://127.0.0.1:8080/api/health
```

更新时先构建网页，再用 `package_release.py` 创建不含密钥/私人记录的归档，上传到新的版本目录。保存当前链接和服务配置后切换版本，启动并检查健康状态。出现异常时恢复之前的链接及服务配置并重启。不要覆盖持久化目录，也不要删除旧版本，直到新版本验证完成。

## GitHub Actions 每日自动同步与热更新

仓库已内置 `.github/workflows/daily-data-sync.yml`（北京时间每日 00:30 定时触发，也支持在 Actions 页手动触发）：

1. 在 GitHub 托管环境离线运行 `python backend/auto_sync_open_sources.py --rebuild`（同步 Liquipedia `HLTV/Top_20_Players`、HLTV `news-sitemap.xml`、Valve VRS GitHub 与 HTPM 开源仓），避免在 2 GiB ECS 上执行重型建模。
2. 全量通过离线单元测试后自动提交更新后的 `data/runtime/` 切片。
3. 如需自动推送到阿里云 ECS，在 GitHub 仓库 `Settings -> Secrets and variables -> Actions` 配置 `ECS_HOST`、`ECS_SSH_KEY`（可选 `ECS_USER` 默认 `root`、`ECS_PORT` 默认 `22`），工作流将自动打包 ~12 MB 发布包并执行 `deploy/ecs/hot_update_native.sh` 原子切换 `/opt/round-observatory/current` 与健康检查回滚；未配置 Secrets 时自动跳过云端步骤不报错。

## 公开上线与自动同步状态

已完成域名绑定（`https://cs2.lafivibe.com/`）、Nginx HTTPS 反向代理及 GitHub Actions Secrets（`ECS_HOST` / `ECS_USER` / `ECS_PORT` / `ECS_KNOWN_HOSTS` / `ECS_SSH_KEY`）配置，每日北京时间 `00:30` 自动执行开放上游数据同步、单测门禁与 ECS 原子热更新。

官方参考：[阿里云建站说明](https://www.alibabacloud.com/help/en/ecs/user-guide/build-a-website/)、[Docker Ubuntu 安装说明](https://docs.docker.com/engine/install/ubuntu/)。
