# mesh-spawn

在本机或远端的 **Rex** 会话中新开标签页，启动接入 Mesh 的 Claude Code agent。

## 安装

需要 Bash、Python 3、Rex，以及目标机上已配置 Mesh 的 Claude Code。Git 用于识别本机工作树根。将本仓库放入技能目录，例如：

```bash
git clone https://github.com/Emaj77/mesh-spawn-skill.git ~/.claude/skills/mesh-spawn
```

## 启动

```bash
rex hosts
bash ~/.claude/skills/mesh-spawn/spawn.sh \
  --on 'Mac Mini' --cwd /path/to/project \
  --project PeakNode --name peaknode-release \
  --title '接续·真机安装' --task '继续当前的 Release 构建和安装。'
```

- `--session session:…` 在已有 Rex 会话里加标签页。省略时按主机和路径复用会话。本机按 Git 工作树根归组，远端按指定的绝对启动目录归组。
- `--client client:…` 指定接收窗口的 Rex 客户端。默认优先选择启动机上的 Rex 界面，其次选唯一可用客户端。传 `--background` 可保持当前窗口。
- `--resume` 用于恢复目标机上已存在的 Claude Code 会话。首次交接用 `--task`。
- `--program` 可指定 Claude Code 的绝对路径。自定义路径启动时也载入目标机的登录和交互 Shell 配置。
- 输出中的 `session_id`、`window_id`、`block_id` 可用于管理新窗口。`visible: true` 代表 Rex 客户端接受了显示请求。请用 Mesh 的 `list_agents` 确认 agent 已上线。

## 工作区信任

Claude Code 按项目保存工作区信任。同一台机器、同一用户配置下，打开已信任的仓库通常会沿用该决定。首次打开新仓库时，在 Rex 窗口确认一次即可。工作区信任仍由 Claude Code 处理，启动脚本只识别并回报提示。详情见 [Claude Code 设置文档](https://code.claude.com/docs/en/settings#settings-files-and-who-they-affect)。

从 Herdr 迁移时，使用 Rex 的 `--client` 来选择界面，使用 `--session` 来选择已有会话。完整参数见 [SKILL.md](SKILL.md) 或 `bash spawn.sh --help`。

## 测试

```bash
bash -n spawn.sh test.sh
bash test.sh
```

见 [CHANGELOG.md](CHANGELOG.md)。[MIT](LICENSE)。
