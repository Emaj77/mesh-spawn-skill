---
name: mesh-spawn
description: 在 Rex 本机或远程主机的新标签页启动接入 Mesh 的 Claude Code agent。用户要求开一个 mesh agent、在指定机器开 agent，或把当前任务交接到另一个 Rex 会话时使用。
---

# mesh-spawn

用 `bash ~/.claude/skills/mesh-spawn/spawn.sh` 启动。脚本从 Claude Code 的 Mesh 插件读取频道，通过 Rex 创建窗口，并设置 Mesh 会话名。它会尽量切换当前 Rex 客户端到新窗口。

## 启动

```sh
rex hosts
rex -S 'Mac Mini' ls --json

bash ~/.claude/skills/mesh-spawn/spawn.sh \
  --on 'Mac Mini' --cwd /Users/cyh/projects/peaknode-app \
  --project PeakNode --name peaknode-ios-build --title '接续·iPhone 安装' \
  --task '交接目标、当前状态、已试验结果、待确认事项和验收条件。'
```

- `--on` 默认本机。远端用 `rex hosts` 里的名称，支持大小写和分隔符差异，例如 `macmini` 可匹配 `Mac Mini`。
- `--cwd` 指启动目录。远端传该机器上的绝对路径。本机缺省用当前目录，远端缺省由 Rex 使用远端用户家目录。
- 默认按主机和路径复用 Rex 会话。本机用 Git 工作树根，远端用指定的绝对启动目录。同一远端项目请持续传同一工作树路径。
- 若已经有构建或日志窗口，传 `--session session:…` 在同一个会话中加标签页。
- `--name` 是 Mesh 会话名，使用 1–32 位小写字母、数字、下划线或连字符。启动前避免和已有活动会话同名。标签页显示 `--title`。
- `--resume` 只用于恢复目标机上已存在的 Claude Code 会话。跨工具交接用 `--task` 传摘要。
- `--client` 可指定连接到目标 Rex 服务的客户端标签或 ID。默认优先选本机界面；只有一个可用客户端时选它。有多个匹配时保留窗口并在结果说明。用 `rex -S 'Mac Mini' client ls --json` 查看。
- `--background` 保持已打开的 Rex 窗口。目标机找不到 Claude Code 时，可用 `--program` 指定该机的 Claude Code 绝对路径。

## 启动后核对

- 输出包含 `session_id`、`window_id`、`block_id` 和 `visible`。`visible: true` 表示 Rex 客户端接受了显示请求。
- 用 `rex -S 'Mac Mini' capture -b block:… --trim` 核对标签页画面。遇到首次信任提示，请用户在该 Rex 标签页确认。脚本只识别提示，保留窗口等待操作。Claude Code 在目标机的用户配置中保存项目级信任，使用相同账号和配置打开已信任的仓库时会复用。
- 窗口创建和 Mesh 上线是两个步骤。工作区确认后，通过 Mesh 的 `list_agents` 核对 `--name` 是否已上线。账号频道不可用时，在 Rex 标签页报告并直接交接，避免声称 Mesh 已连接。
- 若 `visible: false`，在目标 Rex 客户端打开相应会话，或用 `rex -S 'Mac Mini' -C CLIENT do session.select session_id=session:… window_id=window:…` 显示已创建的窗口。启动命令超时时，先查看会话窗口，避免重复启动。
- 用户明确要求结束时，按返回的窗口 ID 核对并仅关闭该标签页。从 Herdr 迁移时，改用 `--client` 选择 Rex 界面。
