# 热风传递　MERIDIAN

用时 **15.000 秒**。两辆越野车沿峡谷公路并行。橙车乘客举起水壶，隔窗向蓝车抛去。蓝车乘客顺势接住，扬起水壶回应。

## 三个入口

- **看片**　完整解压后双击 `index.html`。播放含拟音的成片，点击 202、211、220 定位抛接。点“显示原帧”核对 16 位 PNG。浏览器若不支持本地视频，直接播放 `07_output/meridian.mp4`。
- **看工程**　使用 Blender 4.5.18 LTS 打开 `01_project/meridian.blend`。时间轴第 1、85、175、265 帧的标记各自绑定相机。切到相机视图后用左右键步进。初始视图为实色工作预览，F12 才是 Cycles 成像。使用视图右上角的叠加层按钮查看骨架、辅助物与网格。所有镜头共用一个场景。
- **对照交付**　`shotlist.csv` 的首尾帧均计入时长，中帧向下取整。时间码从 00:00:00:00 开始，出点不含该帧。`08_preview` 内每镜一支小样、一张首中尾联系表和一张同帧复渲核对图。并排图左边是交付帧，右边是复渲帧，数值基于缩放前的 RGB 数据。

## 工程与依赖

帧范围 1–360，24 fps，公制，单位比例 1。1920 × 816，100%，Cycles，32–96 自适应采样，阈值 0.0195，OpenImageDenoise，AgX / Medium High Contrast，运动模糊快门 0.158 帧。保存设备为 CPU 以便移机，正式输出用 OptiX 加速，CPU 降噪。各设备的浮点运算和结果允许有细微差别。

工程默认输出位置为 `//../04_render/S01/MR_####`。该位置是相对工程文件的首镜路径，原始交付图已经放在对应目录内。重渲时请指定一个新位置，避免把原图写掉。按下方命令分镜输出时会根据标记自动选择四个目录。Blender 内部不需安装扩展、载入外部缓存或启用自动脚本。`02_assets` 列出对象入口，`03_cache` 说明动画与仿真边界。

角色采用独立刚性分件绑定，四套表演骨架各自带有动作。乘客手上的十个指节通道可单独改动。水壶从头到尾只有一个根对象 `P  Solar canteen`，不会在切镜时复制替换。202–220 帧一共 19 个采样点、18 个时间间隔。壶心的重力项为 `0.5 × 9.81 × 0.75² × u × (1 − u)`，叠加在世界坐标中两握点之间的直线插值上。u 从 0 到 1，水壶绕竖轴旋转一圈。表演手腕在两侧采用约束位置生成的 FK 关键帧，调整时请联动修改。`01_project/audit.py` 复核离散帧的运动、横移、握点、肢段长度以及投影边界。投影边界是包围点到画框的距离，不衡量遮挡。

## 复演与检查

在项目根目录运行。`blender` 可替换为已安装 Blender 的可执行文件路径。脚本只在命令行明确指定时执行。生产端使用 Python 3.12.10、FFmpeg 9.0 与 ffprobe。媒体检查与剪辑需要 Python 3.11 或更高版本及带 libx264、AAC、SSIM 和常用图像滤镜的 FFmpeg。仅在重做拟音时需要 NumPy 及 SciPy，现成 WAV 可直接使用。不要加 Python 优化参数，以免跳过断言。

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 7 --python 01_project/audit.py
python 05_edit/verify.py
```

下面先独立重渲 4 个核对帧，再根据原交付图与独立核对图重新输出影片和预览。默认 CPU，已配置 NVIDIA OptiX 时可加 `--device OPTIX`。去掉 `--frames 42 116 211 305` 可输出完整 360 帧。输出目录使用 `render.json` 记录每帧，若修改工程或设备请换新目录。

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 7 --python 05_edit/frames.py -- --dest ../meridian-check --frames 42 116 211 305
python 05_edit/assembly.py --dest ../meridian-cut --repeat ../meridian-check
```

剪辑的源为 `04_render` 与 `06_audio/print.wav`。没有变速、插帧、外部模板或字幕。每 2,000 个 48 kHz 采样点对应一帧。合成脚本按顺序把 RGB 全范围图转成 8 位 YUV 4:2:0，使用 BT.709 矩阵、有限范围、sRGB 传递特性。主片在分镜首帧设置关键帧，小样从原图单独编码。可用 `--mix` 指向另一份等长的立体声 WAV。`--repeat` 只用于生成核对图。修改后的原帧要进入剪辑，请在一个工程副本的 `04_render` 中放入新序列。

## 轨道

`06_audio` 下的 motor、gravel、air、flask 分别为发动机、轮胎砂砾与悬挂、风声、水壶与接触拟音。各轨从画面首帧起算，时长 15 秒，双声道 PCM 16 位。等增益相加可复原 print 总线，独立量化会产生极小的末位误差。声音素材由程序合成，无配乐或旁白。以下命令将五个 WAV 重建到另一个文件夹。

```sh
python 06_audio/foley.py --dest ../meridian-sound
```

## 文件完整性与使用说明

`04_render/render.json` 记录每帧落盘时的工程版本、相机、文件和图像压缩数据摘要。每张图只去掉不需要的文本元数据和空偏移字段，保留原始 IDAT 字节。`verification.txt` 是本次核验输出。`manifest.json` 汇总工程、分镜和权利依据。完整的授权边界与工具披露见 `rights/chain.md`、`rights/asset_register.csv` 及 `rights/annex.md`。附件为草案。

```sh
python 05_edit/integrity.py
```
