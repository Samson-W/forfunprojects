# SCOPE-AI Content Director

**Version:** 3.0.0  
**Release date:** 2027-01-03  
**Language:** Chinese-first, cross-platform Agent Skills package

SCOPE-AI 是一套模块化的 AI 短视频内容导演系统，帮助创作者把原始灵感转化为可执行的选题、脚本、审核报告和拍摄方案。

> 核心原则：Audience First。不要为了让观众看你而创作，要为了让观众有所收获而创作。注意力是观众给你的，价值是你应该交付的，信任是长期积累的。

## 本版本更新

- 将 **Audience First** 明确为最高层原则，并加入 V0 Audience Value Check。
- 保留 SCOPE 五维评分：S 20 / C 20 / O 25 / P 20 / E 15。
- 将开头钩子归纳为五大类型：价值利益、痛点共鸣、认知反差、好奇悬念、故事代入。
- 增加对比安全规则，避免通过羞辱、群体贬低或虚假焦虑吸引注意。
- 增加 O 维度的可选递进结构：能力、问题、认知、决策阶梯。
- 增加 E 维度的低门槛互动与连续内容设计；下一集悬念不得替代本集兑现。
- 增加 Authentic Urgency Principle：可以放大问题的重要性，但不能夸大问题本身。
- 增加讲解方法库：生活场景、连续类比、概念对比、认知参与、真实案例、原理拆解、实操演示。
- 增加按 60–75 秒、90–120 秒、2–3 分钟的时长适配建议。
- 保留“内容密度优先于结构完整”，SCOPE 不是固定五段式模板。
- 拆分为一个主控 Skill + 四个独立子 Skill，可单独调用或串联。
- 提供 Linux/macOS Shell 与 Windows PowerShell 安装脚本，以及平台路径说明。

## 目录结构

```text
SCOPE-AI-v3.0.0/
├── README.md
├── CHANGELOG.md
├── install.sh
├── install.ps1
├── skills/
│   ├── scope-ai-director/
│   │   ├── SKILL.md
│   │   └── references/
│   │       ├── method-library.md
│   │       └── scoring-rubric.md
│   ├── idea-strategist/
│   │   └── SKILL.md
│   ├── script-creator/
│   │   └── SKILL.md
│   ├── scope-reviewer/
│   │   └── SKILL.md
│   └── video-producer/
│       └── SKILL.md
└── examples/
    └── invocation-examples.md
```

## 安装方式

### 方式一：使用安装脚本（推荐）

Linux/macOS：

```bash
unzip SCOPE-AI-v3.0.0.zip
cd SCOPE-AI-v3.0.0
chmod +x install.sh
./install.sh --client codex --scope user
```

Windows PowerShell：

```powershell
Expand-Archive .\SCOPE-AI-v3.0.0.zip
cd .\SCOPE-AI-v3.0.0
.\install.ps1 -Client codex -Scope user
```

可选 `--client` / `-Client`：

- `codex`
- `claude`
- `opencode`
- `gemini`
- `agents`（安装到通用 `.agents/skills` 目录）
- `all`（按已知路径复制到多个客户端目录）

可选 `--scope` / `-Scope`：

- `user`：安装到当前用户目录
- `project`：安装到当前工作目录
- `both`：同时安装到用户目录和当前项目目录

例如：

```bash
./install.sh --client opencode --scope project
./install.sh --client claude --scope user
./install.sh --client all --scope both
```

### 方式二：手动安装

将 `skills/` 下需要的 Skill 文件夹复制到对应平台的 Skills 根目录。目录中必须保留 `SKILL.md` 和 `references/` 等相对结构。

| 平台 | 用户级 Skills 目录 | 项目级 Skills 目录 |
|---|---|---|
| Codex | `~/.agents/skills/` | `.agents/skills/` |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| OpenCode | `~/.config/opencode/skills/` | `.opencode/skills/` |
| Gemini CLI | `~/.gemini/skills/` | `.gemini/skills/` |
| 通用 Agent Skills 约定 | `~/.agents/skills/` | `.agents/skills/` |

不同版本和运行环境可能调整发现路径、激活方式和权限规则。若平台文档与本表不同，以平台当前官方文档为准。把文件复制到目录并不代表 Skill 一定已被激活。

### 方式三：只安装一个模块

如果只需要脚本审核，把 `skills/scope-reviewer/` 整个目录复制到平台 Skills 根目录即可。其他模块同理。

## 调用方式

不同平台的手动调用语法不同。以下是通用自然语言示例：

```text
使用 scope-ai-director：
我只有一个模糊想法，请先分析观众价值，再帮我策划成短视频。
```

```text
使用 idea-strategist：
围绕“普通人如何安全使用第三方 AI Skill”给我策划 3 个不同切入角度。
```

```text
使用 script-creator：
把这个选题写成 75 秒真人口播稿，适合普通观众理解。
```

```text
使用 scope-reviewer：
请按 SCOPE 五维标准审核这份脚本，列出证据、扣分原因和修改建议。
```

```text
使用 video-producer：
把这份脚本拆成镜头、口播、屏幕录制、字幕和剪辑节奏。
```

## 模块说明

| Skill | 用途 |
|---|---|
| `scope-ai-director` | 主控：识别任务、安排阶段、调用/读取子 Skill、检查交付质量 |
| `idea-strategist` | 创意理解、Audience Value Check、选题策划 |
| `script-creator` | 内容架构、Hook、讲解方法、口播脚本 |
| `scope-reviewer` | SCOPE 评分、关键问题识别、优化与复评 |
| `video-producer` | 标题封面、分镜、拍摄、演示与剪辑方案 |

## 设计原则

1. Audience First 是最高原则，V0 不计入 SCOPE 的 100 分。
2. SCOPE 是内容质量检查框架，不是平台官方算法或流量预测公式。
3. 内容密度优先于结构完整；不机械堆砌 S/C/O/P/E。
4. 真实性、准确性和承诺兑现是硬性底线，不能被总分抵消。
5. 生活类比用于降低理解门槛，必须指出类比边界，不能替代技术定义。
6. 个人经历只能来自创作者本人提供或确认的素材。
7. 可以提醒真实风险，但不能制造虚假焦虑。
8. 互动应给观众实际收获，不为评论量布置无意义任务。
9. 不承诺爆款、播放量、涨粉或转化结果。
10. AI 评分是编辑判断，必须有可观察依据，不能伪装成真实观众测试数据。

## 验证建议

首次安装后，建议用同一个选题分别执行：
1. 选题策划；
2. 口播脚本创作；
3. SCOPE 审核；
4. 视频制作规划。

先检查 Skill 是否被平台发现，再检查它是否按要求读取子模块。平台之间的自动调用能力不同，必要时直接指定子 Skill 名称，或要求主控读取相应 `SKILL.md`。

## 许可

当前版本未预设开源许可证。若计划公开发布到 GitHub 或允许他人再分发，请先由项目维护者选择并添加合适的许可证文件。
