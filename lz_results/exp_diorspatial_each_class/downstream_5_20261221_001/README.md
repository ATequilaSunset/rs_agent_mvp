# DIOR Spatial 五题下游选样与能力分析

从 `/data/lz/Bench/DIOR_Spatial_each_class/graphs/inputs.jsonl` 逐行原样抽取。使用固定标注图，仅分析下游。保留英语原题，中文译文仅供阅读。未启动模型、离线测试或回放。

[原始图输入](inputs.jsonl) · [抽题清单](selection.json)

建议首轮走原生全图 workflow。以下为静态判断，图协议校验、实际上下文预算和准确率均待真实运行确认。Exp9 会提前规划所选问题，不能直接把含 C03 的五题文件交给该入口。

## 01 · dior-center-15624 · 距离排序选目标

Find the two basketball courts below and to the right of the leftmost basketball court that are closest to it.

在最左侧的篮球场右下方，找出与它中心距离最近的 2 个篮球场。

图像 15624，8 个节点，448 条边，题库类型 `bboxes`。

按最左侧参照、右下方筛选、最近两项的顺序检查。原生可返回 ID，需复核是否漏选更近的球场。Exp9 B/C 超过 200 条边，英文原题无法匹配现有方位排序模板。

## 09 · dior-spatial-SR31 · 单项计数

How many vehicles are in the service area at the lower left?

左下方服务区内有多少辆车？

图像 06113，10 个节点，713 条边，题库类型 `count`。

两处服务区与六辆车间有 12 条 center_in_mask 记录。应选左下服务区并按车的 HBB 中心计数，不附加桥面覆盖率门槛。原生应返回车辆 ID 并按长度计数。英文问法不会自动触发中文区域计数算子，Exp9 B/C 也缺少对应复杂图计划。

## 12 · dior-spatial-C03 · 中心距离

Assuming a ground sampling distance of 0.5 meters per pixel, what is the center-to-center distance between the two airplanes with clearly visible red wing markings, in meters? Round to two decimal places.

假设地面采样距离为 0.5 米/像素，两架机翼上有明显红色标记的飞机的中心相距多少米？结果保留两位小数。

图像 20899，4 个节点，96 条边，题库类型 `distance_m`。

四架飞机有 red_wing_markings_visible 属性。原生可按 dist_center_px 乘题给 GSD，校验米制数值。另需核实是否选对飞机。Exp9 不接受 distance_m，整批预建计划会受到影响。

## 13 · dior-spatial-SR01 · 面积、交集与面积差

By how many square pixels is the lower storage tank larger than the upper storage tank?

下方储罐的面积比上方储罐大多少平方像素？

图像 03308，2 个节点，16 条边，题库类型 `area_difference_px2`。

图中两座储罐均有真实面积。原生支持 subtract，核对两个面积引用与差值。需确认操作数顺序为下方减上方。Exp9 预计全图直答。

## 25 · dior-difficult-A2 · 双参照定位

Use the rightmost boat in the upper half (center y < 400) and the bottommost boat in the entire image as references. Which other boat is at most 350 pixels from each reference? Use Euclidean distances between horizontal bounding box centers. Return its horizontal bounding box as [xmin, ymin, xmax, ymax].

以上半幅（中心 y < 400）最右侧的船和全图最下方的船为参照。其余船中，哪艘船到两个参照的水平框中心欧氏距离均不超过 350 像素？返回其水平框 [xmin, ymin, xmax, ymax]。

图像 08776，5 个节点，70 条边，题库类型 `bboxes`。

先在 y < 400 的船中选最右侧，再在全图选最下方。排除参照船，逐一核对两条中心距离均不超过 350 像素。原生按 ID 取图中 bbox。Exp9 预计全图直答，不能据此验证分步定位模块。
