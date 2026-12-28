# 工程内部资源

全部模型、曲线、材质、灯光和相机保存在 `01_project/meridian.blend`。内置文字对象使用 Blender 默认 Bfont，无外部字库。所有车身标记仅供辨别两辆虚构越野车。

|查找名|编辑入口|
|---|---|
|WAGON / A 与 WAGON / B|Route 的位置、朝向和四轮滚动，Suspension 的上下位移、俯仰与侧倾|
|CAST / A 与 CAST / B|乘客骨架 Performance。姿态模式下选择 Arm、Gesture、Acting 或 Core 骨骼集合|
|CAST / G1 与 CAST / G2|左右车的独立驾驶员，分别有 17 根骨骼|
|PROP / 01|在 P  Solar canteen 上修改世界空间位置及四元数。壶体、壶盖、提环、装饰分别可选|
|VALLEY|岩壁、沙丘、砾石、车辙、植物、薄云和尾尘|
|CAMERA / 4 takes|切换和编辑四个镜头。焦距、移动、焦平面距离都有动画曲线|

使用 `01_project/audit.py` 可以重查路径、骨骼与运动。脚本不负责重新生成场景。
