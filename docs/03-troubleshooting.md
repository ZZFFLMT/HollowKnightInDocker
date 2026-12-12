# 按症状排查实验环境

先记下最后一个确实工作的环节。能在浏览器看见 xterm 说明 X11 和观看链路已连通；成功收到一条手工发送的 UDP 报文，只能说明 Python 正在收包。下面的检查把这些情况分别定位到具体组件。

## 容器内查询不到显卡，或者游戏使用了软件渲染

- 先在宿主机和容器内分别运行 `nvidia-smi`。只有容器内失败时，检查 NVIDIA Container Toolkit，以及 `compose.yaml` 的 `gpus` 列表是否向 `nvidia` 驱动申请了 `count: all`。可先在宿主机运行 `docker compose config` 检查 Compose 是否能解析配置。
- `nvidia-smi` 正常后，在容器里运行 `vulkaninfo --summary`，查看列出的设备。对比 `env -u VK_ICD_FILENAMES vulkaninfo --summary` 和使用指定清单的结果，可以判断是否指错 ICD。若只有软件设备，先确认 `graphics` 驱动能力、清单路径及清单引用的库。
- `vkcube` 窗口能显示且选中了预期的 NVIDIA 设备，再启动游戏。若只有 `vkcube` 的窗口看不见，先查 `DISPLAY` 和 Xvfb。详细命令见[环境搭建指南](01-environment.md)。

## 浏览器打不开，或能打开网页但看不到桌面

在宿主机运行 `docker compose ps`，确认 `6080`、`3389`、`3390` 均已发布到宿主机。另一台设备要填**宿主机**可达的 IP。若宿主机本地能访问而远端不能，核对所用地址、路由及防火墙放行的端口。

| 现象 | 排查顺序 |
| --- | --- |
| `6080` 能打开页面，点击连接却失败 | 直接打开 `http://<宿主机IP>:6080/vnc.html`。检查 websockify 是否转发到容器内 `127.0.0.1:5900`，再看 x11vnc 是否连到 `:577` |
| noVNC 已接通，但桌面空白 | 在容器执行 `xdpyinfo -display :577`，再看使用相同显示号的 xterm、Openbox 和游戏进程。最小桌面本身没有任务栏 |
| 手动测试能看见游戏，`reset()` 后画面断开 | Gym 首次启动自己的 Xvfb。结束占用同一显示号的手动实例，待新屏幕就绪后将 x11vnc 重新连接到该屏幕 |
| `3389` 不能打开 Notebook | 确认 JupyterLab 已通过脚本启动并监听 `0.0.0.0:3389`，访问 `/lab`。需要重新设置密码时，在容器运行 `jupyter server password`，再重启 JupyterLab |
| `3390` 能打开，但没有曲线 | 确认 `TENSORBOARD_LOGDIR` 指向当前 STORM 训练写入 `events.out.tfevents.*` 的目录或父目录。TensorBoard 读取已有日志，自己不会生成训练曲线 |

手动启动服务时，日志分别在 `/tmp/xvfb.log`、`/tmp/openbox.log`、`/tmp/x11vnc.log` 和 `/tmp/novnc.log`。可以在容器中用 `ps -ef` 查看进程，在宿主机用 `docker compose port hkrl-lab 6080` 等命令看实际映射。环境里按 `-nopw` 启动的 noVNC 允许可到达 `6080` 的设备操作桌面。

## 游戏打不开，或者在存档菜单看不到第二个存档

1. 在启动游戏的终端检查 `DISPLAY`、`STEAM_COMPAT_DATA_PATH` 和 `/etc/machine-id`，确认前缀下有 `pfx`，可执行文件的路径含有空格时已加引号。
2. 先直接运行 `winecfg` 和游戏，把缺失的 DLL、32 位运行库或 Vulkan 错误留在终端查看。Gym 启动子进程时会丢弃标准输出和错误输出，隐藏了这一步的重要线索。
3. 游戏先运行一次并退出，检查当前前缀 `pfx/drive_c/users/` 下对应 Windows 用户的 `AppData/LocalLow/Team Cherry/Hollow Knight/`。备份已有存档后，再按实验需要放入对应栏位，重新打开游戏确认。从另一个前缀启动，看见的也是另一套存档。

## 插件没有报文，或者 reset() 一直等待

先在容器启动 `python /opt/hkrl/scripts/udp_listener_test.py`。下面的测试适用于默认地址，从同一容器的第二个终端发送一条样本：

```bash
python - <<'PY'
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.sendto(b'{"probe":1}', ("127.0.0.1", 28115))
PY
```

- **收不到样本。** 确认监听器已经打印监听地址，收发两端端口一致，且独立监听器和 Gym 没有同时抢占 `28115`。接收对象必须是有效 JSON 字典，`UdpEventBuffer` 会忽略其他内容。
- **收到样本，收不到游戏事件。** 检查游戏目录中 `BepInEx/plugins/HKRL/HKRL.dll`、`winhttp.dll` 的 Wine 加载顺序，以及 `BepInEx/LogOutput.log` 里的 `[HKRL] UDP target` 或错误。改了目的地址时，对照插件的 `HKRL_UDP_HOST`、`HKRL_UDP_PORT` 与工厂的 `udp_host`、`udp_port`。进入场景后实际受一次伤，核对两类报文的字段。
- **刚调用 reset 就出现 `DisplayConnectionError`。** 初次启动 Xvfb 后，代码会立即建立 Xlib 连接，菜单前的等待发生在建立连接之后。先查 `:577` 是否被其他进程占用。换了显示号时，同时核对 Python 进程的 `DISPLAY` 和工厂的 `display`，控制器最初查询屏幕尺寸时会读取进程环境。若只在冷启动时失败，检查连接发生时 Xvfb 是否已就绪。
- **能收游戏事件，首次 reset 仍不返回。** 先关掉诊断监听器。看 noVNC，若角色停在菜单或走错位置，检查第二个存档、出生椅子和按键布局；若角色已经行动，检查 `scene_changed` 的 `scene` 是否为 `GG_Workshop`。原型对这个事件的等待没有超时。若 `close()` 后还有实例，检查启动时是否像示例一样传入含正确 `STEAM_COMPAT_DATA_PATH` 的 `launch_env`，跳过这个参数会影响清理。

## 得分出现 +90，或者看上去打完了还没结束

玩家从 0 回到 9 时，直接将血量差乘 10 会给出 `+90`。当前代码只奖励刚好回 1 点血。若仍见异常，按 `seq` 对照 `hp_update` 里 `player.hp` 的前后差值和运行时加载的模块。敌人要按 `id` 对照：血量意外上升时的 `+2.1` 是估计值，换阶段或漏掉初始读数都会影响它。

`scene_changed` 会触发释放按键和终止标志。同一步积攒多条事件时，循环返回最后一条事件处理后的标志；若场景事件后紧跟血量事件，调用方可能没看到终止。可以先记录该步的报文顺序，区分场景包丢失和标志被后续包覆盖。

## STORM 示例报错或训练画面形状不对

- 创建 Atari 示例时报 `ALE not found`，先确认示例版本的 `ale_py` 已安装并在创建环境前导入。旧版图像包装器要将 `shape` 传成 `(image_size, image_size)`。
- `cv2` 和 NumPy 报二进制兼容错误时，在实际运行训练的解释器里查看 NumPy、`opencv-python` 的版本，并对照 STORM 的依赖要求。实验使用的是 OpenCV 4.9.0 系列，版本需要成套匹配。
- 在 `reset()` 和 `step()` 后分别检查 `obs.shape` 与 `env.observation_space.contains(obs)`。原始屏幕实际是 `(960, 1280, 3)`，工厂默认声明 `(256, 256, 3)`。统一模型输入尺寸和真正输出的像素，光改配置不会缩放图像。
- 若混合精度下动作异常，检查 `WorldModel.init_imagine_buffer` 的 `action_buffer`：实验用 `float32` 精确保存 `0` 到 `511`，其余部分保留混合精度，以适应 8 GB 显存。

## 浏览器卡顿或实际步速低于 9

分别观察 DXVK 的游戏渲染 FPS、Python 相邻两次 `step()` 的间隔、noVNC 的刷新。它们对应不同的工作。环境的 `option_frame=9` 只能让快的步等到目标时刻，慢的步会直接进入下一次。

先看 1024 帧预热前后是否有明显变化。若预热时正常，开始更新模型后按键间隔变长，可以对照实验中的处理：收集完整一局，再按本局步数集中更新。这会把等待时间移到局与局之间。训练和对接位置见[STORM 对接指南](02-storm-integration.md)。
