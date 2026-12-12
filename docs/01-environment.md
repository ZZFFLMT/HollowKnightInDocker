# 在 Docker 中运行 Windows 版《空洞骑士》

这篇指南走到游戏标题画面为止。Xvfb 提供内存中的 X11 屏幕，游戏向这块屏幕绘图。后续 Python 直接从中截帧，再用 XTEST 发送输入。宿主机可以运行 Wayland，也可以没有物理显示器。想看画面时，浏览器通过 noVNC 连接同一块屏幕。

## 1. 在宿主机准备文件和容器

实验使用 Debian 13 和 NVIDIA GPU。宿主机需要 NVIDIA 驱动、NVIDIA Container Toolkit 和支持 `gpus: all` 的 Docker Compose。把自己持有的游戏文件和 `GE-Proton10-27.tar.gz` 放进项目的 `workspace/`，后面用到的 BepInEx 和 STORM 也可以先放在这里。在项目根目录运行：

```bash
docker compose up -d
docker compose exec hkrl-lab bash
```

以下命令在容器里执行。检查 `nvidia-smi` 是否显示预期的 GPU。镜像使用 `pytorch/pytorch:2.2.0-cuda12.1-cudnn8-devel`，除了计算能力，Compose 还向容器提供 `graphics`、`display` 和 `compat32` 等驱动能力。项目挂在 `/opt/hkrl`，游戏和要保存的数据放在 `/workspace`。

## 2. 给容器建一块 X11 桌面

```bash
apt-get update
apt-get install -y --no-install-recommends \
  xvfb x11-apps x11-utils xfonts-base procps \
  x11vnc novnc websockify openbox xterm

export DISPLAY=:577
Xvfb "$DISPLAY" -screen 0 1280x960x24 -ac -nolisten tcp >/tmp/xvfb.log 2>&1 &
```

`1280x960x24` 依次是屏幕宽、高和色深。先执行 `xdpyinfo -display "$DISPLAY"`，看到实际尺寸后再启动使用屏幕的程序。Openbox 管理窗口，xterm 用来确认窗口已经出现。

```bash
openbox >/tmp/openbox.log 2>&1 &
xterm >/tmp/xterm.log 2>&1 &
x11vnc -display "$DISPLAY" -listen 127.0.0.1 -rfbport 5900 -forever -shared -nopw \
  -noxdamage -o /tmp/x11vnc.log >/dev/null 2>&1 &
websockify --web=/usr/share/novnc 6080 127.0.0.1:5900 >/tmp/novnc.log 2>&1 &
```

从另一台设备打开 `http://<宿主机IP>:6080/vnc.html` 并点击连接。本机也可以用 `http://127.0.0.1:6080/vnc.html`。正常时能看到 xterm，单击桌面右键能打开 Openbox 菜单。容器内的 x11vnc 用 `5900` 提供 VNC，websockify 在 `6080` 提供 noVNC 静态页面并转发 WebSocket。**外部设备直连宿主机的 `6080`**。这条示例命令使用 `-nopw`，能连上该端口的设备就能控制桌面。

## 3. 验证 Vulkan 实际使用了哪块设备

```bash
apt-get install -y --no-install-recommends vulkan-tools libvulkan1 mesa-vulkan-drivers
env -u VK_ICD_FILENAMES vulkaninfo --summary
```

先看自动发现的设备中有没有 NVIDIA。若系统自带的清单已经可用，可以在启动游戏的同一终端执行 `unset VK_ICD_FILENAMES` 使用自动发现，或将它设为已验证的清单路径。Compose 默认指定 `/usr/share/vulkan/icd.d/nvidia_icd.json`，新开的容器终端会继承这一默认值。

实验那台机器能找到驱动库 `libGLX_nvidia.so.0`，却缺少对应的 NVIDIA ICD 清单，于是补了下面的文件。先确认容器里有这个库，已有的清单应保留。

```bash
ldconfig -p | grep -F libGLX_nvidia.so.0
if [ ! -e /usr/share/vulkan/icd.d/nvidia_icd.json ]; then
  cat >/usr/share/vulkan/icd.d/nvidia_icd.json <<'JSON'
{"file_format_version":"1.0.0","ICD":{"library_path":"libGLX_nvidia.so.0","api_version":"1.3.0"}}
JSON
fi
export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.json
```

使用选好的清单后，再运行：

```bash
vulkaninfo --summary
vkcube
```

检查列出的设备和 `vkcube` 选中的设备名，再到 noVNC 里找旋转的立方体。只看到 Mesa 的软件设备时，还不能说明游戏会使用 NVIDIA 渲染。按 `Ctrl+C` 停止 `vkcube`。

## 4. 准备 Proton 前缀并启动游戏

Wine 前缀里有游戏看到的 C 盘和 Windows 用户目录。前缀保存在 `/workspace` 下，同一份游戏、插件和存档可以供手动测试和 Gym 环境共用。

```bash
tar -xzf /workspace/GE-Proton10-27.tar.gz -C /opt
export STEAM_COMPAT_CLIENT_INSTALL_PATH=/tmp/steam-empty
export STEAM_COMPAT_DATA_PATH=/workspace/compatdata/Hollow.Knight.GOG
export DXVK_HUD=devinfo,fps
mkdir -p "$STEAM_COMPAT_CLIENT_INSTALL_PATH" "$STEAM_COMPAT_DATA_PATH"
```

若容器的机器标识为空，生成一次即可：

```bash
if [ ! -s /etc/machine-id ]; then
  python3 -c 'import uuid; print(uuid.uuid4().hex)' > /etc/machine-id
fi
```

游戏主程序为 64 位，实验也给 Wine/Proton 补了 32 位运行库：

```bash
dpkg --add-architecture i386
apt-get update
apt-get install -y --no-install-recommends \
  libstdc++6:i386 libgcc-s1:i386 zlib1g:i386 \
  libx11-6:i386 libxext6:i386 libxrandr2:i386 libxrender1:i386 \
  libxi6:i386 libxfixes3:i386 libasound2:i386 libpulse0:i386 \
  libfreetype6:i386 libfontconfig1:i386 libc6:i386
/opt/GE-Proton10-27/proton run winecfg
```

在 `winecfg` 的图形设置中启用 `1280×960` 虚拟桌面。若持有安装包，在同一终端用 `/opt/GE-Proton10-27/proton run` 启动对应的安装程序。已经有完整游戏目录的，可以直接运行其中的可执行文件。下面是实验使用的 GOG 安装路径，路径中含空格，需要保留引号。

```bash
/opt/GE-Proton10-27/proton run explorer \
  /desktop=HK1,1280x960 \
  "$STEAM_COMPAT_DATA_PATH/pfx/drive_c/GOG Games/Hollow Knight/Hollow Knight.exe"
```

在浏览器中确认标题画面能持续更新，核对左上角 DXVK 显示的设备名和 FPS。游戏画面经 Xvfb、x11vnc 的读取编码、websockify 和网络到达浏览器，观看时的卡顿不能用来推算 Python 的截帧速度。视频里提到的 Sunshine/Moonlight 是改善人工观看体验的另一种选择，实验训练仍然直接对 X11 读图和发按键。

手动测试期间可以一直使用这块桌面。接下来调用 Gym 环境时，首次 `reset()` 会自行启动 Xvfb 和游戏。先结束手动测试的游戏和占用 `:577` 的 Xvfb，避免两个实例争用显示号；训练用的新屏幕启动后，可将 x11vnc 接到该显示再观察。插件、存档和最小测试见[下一篇](02-storm-integration.md)。
