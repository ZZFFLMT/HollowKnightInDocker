# 把《空洞骑士》接入 Gymnasium 和 STORM

先按[环境搭建指南](01-environment.md)手动启动游戏，再依次验证三个接口：一帧图能否读出来，一次受伤能否收到报文，一局游戏能否正确结束。三项都通了，再让训练代码接管。

## 1. 准备 Python 和实验终端

在容器里安装依赖。JupyterLab 用于调试，TensorBoard 用于观察 STORM 的日志。

```bash
python -m pip install -r /opt/hkrl/requirements.txt
python -m pip install jupyterlab tensorboard
python -c 'from hollow_knight_env import InputController, UdpEventBuffer, HKRLEnv, make_hkrl_env'
jupyter server password
bash /opt/hkrl/scripts/run_jupyter.sh
```

从其他设备访问 `http://<宿主机IP>:3389/lab`，密码在终端中交互设置。JupyterLab 打开的目录是 `/workspace`。如果要使用原始 Notebook，把它们复制到可写目录，测试单元和图片输出就都在：

```bash
mkdir -p /workspace/notebooks
cp -n /opt/hkrl/notebooks/*.ipynb /workspace/notebooks/
```

工作副本 `HollowKnightRL.ipynb` 首个导入单元仍沿用实验时的同目录模块名。把其中 `InputController` 和 `UdpEventBuffer` 两条导入换成 `from hollow_knight_env import InputController, UdpEventBuffer`。直接使用下面的包接口时可以跳过这一步。

## 2. 装插件，收到一条真实的游戏事件

手动启动过游戏后先退出，所有命令都使用同一个 Proton 前缀。实验用 BepInEx 5 Windows x64 和 `mono-devel` 编译 C#。默认安装位置如下，可覆盖 `GAME_DIR` 指向自己的游戏目录。

```bash
export STEAM_COMPAT_DATA_PATH=/workspace/compatdata/Hollow.Knight.GOG
export GAME_DIR="$STEAM_COMPAT_DATA_PATH/pfx/drive_c/GOG Games/Hollow Knight"
apt-get update
apt-get install -y mono-devel unzip
unzip /workspace/BepInEx_win_x64_5.4.23.4.zip -d "$GAME_DIR"
/opt/GE-Proton10-27/proton run winecfg
```

`GAME_DIR` 控制编译和安装插件的位置。若游戏不在默认目录，还要在第 4 步给 `make_hkrl_env` 的 `launch_cmd_proton` 传入使用实际 `.exe` 路径的参数列表，并在 `launch_env` 中指定相应前缀。

在 `winecfg` 的函数库设置中给 `winhttp` 添加覆盖，让 Wine 优先加载游戏目录中的原生 `winhttp.dll`，BepInEx 才能随游戏启动。编译脚本从游戏目录引用 BepInEx、Harmony 和 Unity 的 DLL，产物写入 `/workspace/hkrl/HKRL.dll`，再复制到 `BepInEx/plugins/HKRL/`。

```bash
bash /opt/hkrl/scripts/build_mod.sh
python /opt/hkrl/scripts/udp_listener_test.py
```

让监听器保持运行，在另一终端按上一篇的方式启动游戏。切换场景时看 `scene_changed` 的 `scene` 和 `snapshot`；挨一下或打中敌人后看 `hp_update` 顶层的 `player.hp`、`enemies`。报文带有 `seq`。这能验证游戏、插件、UDP 和 Python 接收端确实连在一起。这部分 C# 插件在原实验中借助 ChatGPT 编写，通过反射查找 `PlayerData`、`HeroController` 和 `HealthManager`。更换游戏版本后，应重新用一次真实的受伤或攻击核对读数。

默认地址是同一容器的 `127.0.0.1:28115`。插件和独立监听脚本读取 `HKRL_UDP_HOST`、`HKRL_UDP_PORT`；Gym 工厂接收的是显式 `udp_host`、`udp_port` 参数。改端口时需要同时传给两端。测试完成后 `Ctrl+C` 关掉独立监听器，把 UDP 端口让给训练环境。

## 3. 验证截屏、按键和存档

手动游戏还在运行时，可在 Jupyter 中执行以下单元。`InputController` 用 `mss` 读 Xvfb 的整个根窗口，并将 BGRA 转成 RGB；用 Xlib 的 XTEST 扩展发送键鼠事件。要试组合按键，可以使用 `InputController.ipynb` 的测试单元，观察角色是否做了预期动作。

```python
from hollow_knight_env import InputController

controller = InputController(":577")
controller.start()
try:
    print(controller.get_frame().shape)
finally:
    controller.stop()
```

实验固定使用第二个存档，起点在神居约定的椅子上。游戏先启动过一次，才会创建 `pfx/drive_c/users/` 下对应 Windows 用户的 `AppData/LocalLow/Team Cherry/Hollow Knight/`。退出游戏再放入自己的实验存档，先保留已有存档，重启确认在第二个栏位能加载。视频使用的存档见[存档分享视频](https://www.bilibili.com/video/BV1ob4y1j7Y7)。键位和出生点要能复现从椅子到三螳螂雕像的动作。

## 4. 用一次 reset 和 step 核对接口

首次 `reset()` 会自行启动 UDP 线程、Xvfb 和游戏。先结束手动测试的游戏和占着 `:577` 的 Xvfb。下面沿用 Notebook 的做法，给 `launch_env` 传入完整环境（含 Proton 前缀），并按桌面的真实宽高声明整帧观测。

```python
import os
from hollow_knight_env import make_hkrl_env

launch_env = os.environ.copy()
launch_env["STEAM_COMPAT_DATA_PATH"] = "/workspace/compatdata/Hollow.Knight.GOG"
env = make_hkrl_env(frame_size=(1280, 960), launch_env=launch_env)
try:
    obs, info = env.reset()
    print(obs.shape, env.observation_space.contains(obs))
    obs, reward, terminated, truncated, info = env.step(0)
    print(reward, terminated, truncated)
finally:
    env.close()
```

首次 `reset()` 选存档、从椅子走到雕像并发起挑战。之后每次重置沿用游戏，在雕像附近重试。两条路径都要等到 `scene_changed` 的 `scene` 为 `GG_Workshop` 才返回；没有超时。观察桌面前要把 x11vnc 接到新启动的 Xvfb。若部署步骤都对，仍卡在菜单或人物走错路，优先检查存档栏位和键位。

- **动作。** `Discrete(2**9)` 接收 `0` 到 `511`。按从低到高的位序，九位依次控制 `w a s d f j k l space`。`0` 释放这些键，`257` 同时按 `w` 与 `space`。底层控制器有 79 键和鼠标，策略只选择这九个键。
- **图像。** `frame_size` 接收 `(宽, 高)`，NumPy 输出为 `(高, 宽, 3)`。默认声明 `(256, 256, 3)`，但两处 resize 被注释，在实验桌面实际得到 `(960, 1280, 3)`。上面的例子声明整帧；若模型要小图，统一 `reset()`、`step()`、`observation_space` 和模型输入尺寸。可使用模块已有的 `_maybe_resize()`，也可在模型端处理整帧。
- **奖励与终止。** `step()` 发键、取积攒的 UDP 事件、计分和截屏，最后等待本步的目标间隔（默认约每秒 9 步）。没收到事件时奖励为零。同批事件的奖励累加，每步只返回这段增量。场景事件会释放按键并标记终止；同一步若随后还有血量事件，当前循环会以最后一条的终止标志为准，可能漏报局末。`truncated` 固定为 `False`。

| 事件 | 原型的计分方式 |
| --- | --- |
| 玩家生命下降 | 每点 `-10`，局初按 9 点普通生命计 |
| 玩家生命增加 | 恰好 1 点计 `+10`，增加 2 点及以上跳过。这避免把死亡后的零血回九血误算成 `+90` |
| 已记录敌人生命下降 | 按 ID 比较前后血量，每点 `+0.1`；新遇到的 ID 先记基线 |
| 已记录敌人生命上升 | 按可能漏掉初始血量处理，经验性补 `+2.1`，相当于假设一次 21 点伤害 |

## 5. 接入 STORM 的训练与评估

STORM 从真实交互中抽样学习画面或其表示、奖励和终止，再用世界模型预测的轨迹训练策略。先在自己的 STORM 副本里跑一次自带的 Atari 示例，确认依赖和日志都正常。以下假定源码已放在 `/workspace/STORM-main`。

```bash
cd /workspace/STORM-main
python -m pip install -r requirements.txt
sh train.sh
```

当时的版本在创建 Atari 环境前需要 `import ale_py`；旧示例的图像包装器需要 `shape=(image_size, image_size)`。实验用 `opencv-python` 4.9.0 系列配合当时的 NumPy。这些是对应版本的调整，先按自己使用的 STORM README 安装。[STORM 上游项目](https://github.com/weipu-zhang/STORM)

| 修改位置（视频所用版本） | 接入时做的改动 |
| --- | --- |
| `train.py` 的 `build_single_env` | 导入 `make_hkrl_env`，用上面已验证的参数创建一个游戏环境。移走 Atari 专用的包装、重复的限帧和对专属 `info` 字段的假设 |
| `joint_train_world_model_agent` | 将 `obs`、`action`、`reward` 和终止状态交给回放缓冲区，去掉 `replay_buffer.append` 和 logger 中读取 Atari `info` 的部分 |
| `sub_models/world_models.py` 的 `WorldModel.init_imagine_buffer` | 只把 `self.action_buffer` 从 `bfloat16` 改为 `float32`。`bfloat16` 在 256 以上不能精确区分所有相邻整数；9 位按键编码要求能分清编号 256 和 257。8 GB 显存的实验保留了其他部分的混合精度 |
| 训练循环 | 1024 帧预热后，每步训练会拖长两次按键间隔。实验改成先收一局，再按这局走过的步数集中更新 |
| `eval.py` | 评估时也改用同一游戏环境、观测尺寸及键位，环境数量设为 1 |

TensorBoard 需要实际写有 `events.out.tfevents.*` 的目录或其父目录。在另一个容器终端执行以下命令，按提示输入日志路径，然后从其他设备访问 `http://<宿主机IP>:3390`。

```bash
read -r -p 'STORM 日志目录: ' TENSORBOARD_LOGDIR
export TENSORBOARD_LOGDIR
bash /opt/hkrl/scripts/run_tensorboard.sh
```

视频里那次实验设定约 9 步/秒、约 10 万帧，经历约 200 局。约 17 小时是收集和训练合计时间，按目标步速估算，游戏交互约占三小时。策略能处理单独出场的第一只螳螂，双螳螂阶段仍过不了。仓库只包含游戏环境和插件，上述 STORM 改动及权重没有随项目分发。
