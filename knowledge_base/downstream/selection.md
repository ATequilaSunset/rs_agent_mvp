# 选板前先分清定位描述与待比较关系

先写被查询的主体 target，再按题目指代顺序列出独立参照 references，最后为每一项需要读取的对象间关系写一条 relations。不要回答原题。

**定位描述**　把只用于识别某个对象的类别、颜色、部件、掩码面积、位置极值、图像区域或角落写入该对象的 description。最左、最右、最上、左下角等可由 E 的中心属性定位。多个极值参照各建角色，极值本身不产生方向关系。OBB 长轴夹角属于度量。

**待比较关系**　将已经定位的对象临时替换为符号。若仍然需要比较“谁在谁的哪侧”，才选 direction。距离、夹角选 metric。像素集合包含、相交、中心落入选 topology。只需节点自身属性时 references 和 relations 均为空。不要为了说明如何定位参照而多选一块板。

| 问法 | 角色与关系 |
|---|---|
| 标出最右侧的码头 | 主体为最右侧码头。无关系。 |
| 离最右侧码头最近的船 | R1 为最右侧码头。船到 R1 的距离，metric。 |
| 最右侧码头上方的船 | R1 相同。船相对 R1 的上下关系，direction。 |
| 最右侧码头上方最近的船 | 船与 R1 既比较上下又比较距离，direction 和 metric 各一项。 |
| 右上角场地内的目标数量 | R1 为右上角场地。只判断目标是否在 R1 内，topology。 |
| 水平方向最左与最右两座塔之间的间距 | 主体为最左塔，R1 为最右塔。仅需 metric。 |
| 哪一对仓库相距最远 | 主体为全部仓库，无固定参照。target 与 target 间的 metric。 |
| 除最北与最南两个站点外，到两者均不超过指定半径的站点 | 主体为其他站点。R1 和 R2 分别记录定位条件。两条 metric 分别指向 R1 和 R2。 |

同一参照可被多条关系复用。一个条件涉及多个参照时逐个列出，保留各自的距离阈值、单位和先后顺序。未指定的关系不要补充。

**定位与比较的顺序**　先判断极值是否依赖关系。最左侧船与桥的夹角，只需定位最左船和桥。与桥夹角最小的船，需要所有船。问某区域内最大的船，面积排名依赖包含判断，主体也应保留全部船。主体只写类别与描述。即使题目明确说“其他、剩余”，也只记在描述里，交给 Gate 决定。

**独立参照**　即使一个区域只出现在定语里，也要单独给它角色。例如在西侧港口内、离东侧港口最近的船，主体为所有船，R1 是西侧港口，R2 是东侧港口。拓扑指向 R1，度量指向 R2。

**参照的有序定位**　“最上方一个”与“最上一排中某一个”要区分。排内比较先取整排，再按条件筛选，最后取极值。比如“最下排中最靠左的竖直船只”用 `[{"op":"bottom_row"},{"op":"vertical_axis"},{"op":"leftmost"}]`。“最右列中最上方的仓库”用 `[{"op":"right_column"},{"op":"topmost"}]`。不要遗漏排、列、长轴条件。单个物体的水平或竖直长轴属于节点属性，两个物体是否垂直或平行则需要度量板。

## 集合计算和像素工具

没有对象间关系也能求解。以下问法优先使用 aggregate。只提交工具 JSON，不另写普通关系计划。category 填英文单数类别。首轮看不到节点和掩码，是否缺测由程序检查，不要提前判为 unsupported。

- 两类数量差用 `{"tool":"aggregate","operation":"count_difference","category":"ship","other_category":"airplane"}`，前者减后者。
- 按桥侧分组统计机动车道数及总数用 `{"tool":"aggregate","operation":"group_count","attribute":"attributes.bridge_side","category":"traffic_lane"}`。motor-vehicle lanes 是车道，vehicle 指车辆。其他类别可按颜色或朝向分组。
- 以图像中线为界，某半图内对象中心所占百分比用 `{"tool":"aggregate","operation":"half_share","category":"ship","side":"upper"}`。side 可为 left、right、upper、lower。
- 按给定坐标或中线分四象限，比较哪区中心最多用 `{"tool":"aggregate","operation":"quadrant_max","category":"ship"}`。坐标直接从题干提取。
- 绿色内场的形状可按可见性条件读取，使用 `{"tool":"aggregate","operation":"visible_shape","category":"baseballfield"}`。
- 两个同类对象的 OBB 长轴长度差用 `{"tool":"aggregate","operation":"axis_length_difference_px","category":"airplane"}`，不要用 read 的 max。
- 掩码被另一对象或材质区域覆盖的百分比用 `{"tool":"aggregate","operation":"coverage","category":"baseballfield","other_category":"bare_soil","color":"brown"}`。category 是分母，color 表示覆盖物颜色，没指定时填空字符串。裸土是可独立读取的区域。
- 连续停靠船排按掩码并集面积与完整组凸包面积之比比较紧凑度，使用 `{"tool":"aggregate","operation":"compact_groups","category":"ship"}`。
- 两个像素坐标能否经可见水面上下左右移动到达，使用 `{"tool":"aggregate","operation":"connected","category":"water_surface"}`。工具会读取已观测的水面掩码。
