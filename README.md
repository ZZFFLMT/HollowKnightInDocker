# HollowKnightInDocker

让强化学习程序在 Linux 容器里玩 Windows 版《空洞骑士》，练习神居的三螳螂挑战。程序从 Xvfb 读取画面，用 XTEST 按键，再根据游戏插件发来的血量和场景事件计算奖励。训练端通过 Gymnasium 的 `reset()`、`step()` 和 `close()` 使用这个环境。

## 准备与启动

1. 准备一台带 NVIDIA GPU 的 Linux 主机、可用的 NVIDIA 驱动、NVIDIA Container Toolkit，以及支持服务级 `gpus` 列表的 Docker Compose V2。实验宿主机使用 Debian 13。
2. 将自己持有的 Windows 游戏文件、`GE-Proton10-27.tar.gz`、BepInEx 5 Windows x64 压缩包和 STORM 源码放进 `workspace/`。复现雕像挑战还需要与命令和键位匹配的存档。仓库不分发这些外部资源。
3. 在宿主机的项目根目录启动容器，再进入容器终端。

   ```bash
   docker compose up -d
   docker compose exec hkrl-lab bash
   ```

4. 按[环境搭建指南](docs/01-environment.md)启动 Xvfb、检查 Vulkan，并手动把游戏开到标题画面。Compose 只负责容器、挂载和端口，各服务按指南另行启动。
5. 按[Gymnasium 与 STORM 对接指南](docs/02-storm-integration.md)配置存档和键位、编译插件、验证一条真实游戏事件，再跑一次 `reset()` 和 `step()`。上游 STORM 的训练和评估改动记录在指南里，需应用到自己的 STORM 副本。遇到黑屏、没有奖励或 `reset()` 一直等待，可以按[排错指南](docs/03-troubleshooting.md)定位。

## 从其他设备查看实验

三个 TCP 端口均发布到宿主机所有网卡。把下面的 `<宿主机IP>` 换成访问设备能到达的宿主机地址。本机访问可用 `127.0.0.1`。

| 服务 | 浏览器地址 | 用途 |
| --- | --- | --- |
| noVNC | `http://<宿主机IP>:6080/vnc.html` | 查看或操作 Xvfb 桌面 |
| JupyterLab | `http://<宿主机IP>:3389/lab` | 运行 Notebook、测试输入与观测 |
| TensorBoard | `http://<宿主机IP>:3390` | 查看 STORM 写出的训练曲线 |

JupyterLab 的密码用 `jupyter server password` 交互设置。示例中的 noVNC 没有密码，能到达 `6080` 的设备可以操作游戏。插件和 Python 都在一个容器内，二者之间的 UDP 默认走 `127.0.0.1:28115`。

## 到哪里找代码

| 位置 | 内容 |
| --- | --- |
| [compose.yaml](compose.yaml) | PyTorch CUDA 容器、GPU、端口、宿主机挂载 |
| [hollow_knight_env/](hollow_knight_env/) | 可导入的 Python 包，含截屏与输入、UDP 队列、环境和奖励函数 |
| [mod/Plugin.cs](mod/Plugin.cs) | BepInEx/Harmony 游戏插件 |
| [notebooks/](notebooks/) | 三份原始实验 Notebook，保留测试单元和输出 |
| [scripts/](scripts/) | 插件编译、UDP 监听测试、JupyterLab 与 TensorBoard 启动脚本 |
| [requirements.txt](requirements.txt) | 环境包和 Notebook 的 Python 依赖 |
| [workspace/](workspace/) | 可写的持久目录，游戏、Wine 前缀、STORM 和训练日志放在这里 |

项目文件在容器里位于 `/opt/hkrl`（只读），`workspace/` 另挂载到 `/workspace`（可写）。容器内通过 apt 或 pip 安装的依赖保存在该容器中，重新创建容器后要重新安装。

## 读训练结果前要知道的三件事

- 环境把 `w a s d f j k l space` 编成一个 `0` 到 `511` 的整数，按目标约 9 步/秒交互。首次 `reset()` 固定选择第二个存档，从约定的椅子走到雕像，并等待 `GG_Workshop` 场景事件。
- 默认声明 `(256, 256, 3)` 的观测空间，实际从 `1280×960` 桌面返回 `(960, 1280, 3)`。Notebook 和提取出的模块都保留了当时注释掉的缩放。将真实尺寸传给环境工厂可对齐整帧声明，模型所需的缩放还要单独处理。
- 玩家掉一滴血记 `-10`，恰好回一滴记 `+10`，敌人每掉一点血记 `+0.1`。插件靠反射读取游戏字段，敌人血量异常上升时还有 `+2.1` 的经验修正。视频里那次训练约 17 小时，能应付单只螳螂，未通过双螳螂阶段。

## 视频与上游项目

- [作者的 B 站视频列表](https://space.bilibili.com/3546571509598879/upload/video)
- [实验使用的存档分享视频](https://www.bilibili.com/video/BV1ob4y1j7Y7)
- [STORM](https://github.com/weipu-zhang/STORM)
- [BepInEx Releases](https://github.com/BepInEx/BepInEx/releases)
