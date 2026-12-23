# q0019 · SC-M01 改写版

## 英文题干

Use the center of each airplane's horizontal bounding box (HBB) for all positions and distances. From the full set of airplanes in the image, independently identify three references: R1 is the leftmost airplane, R2 is the rightmost airplane, and R3 is the topmost airplane. These position descriptions apply only to the references. Exclude the three reference airplanes and consider every remaining airplane. Which airplane satisfies all three conditions simultaneously: its Euclidean center-to-center distance is at most 425 pixels from R1, at most 400 pixels from R2, and at most 425 pixels from R3? Return the matching airplane's HBB as [xmin, ymin, xmax, ymax].

## 中文对照

所有位置和距离均以飞机的水平包围框（HBB）中心为准。从全图所有飞机中分别确定三个参照物。R1 是最左侧的飞机，R2 是最右侧的飞机，R3 是最上方的飞机。这三个方位条件仅用于确定参照物。排除这三架参照飞机后，逐一考察其余每一架飞机。哪架飞机的中心到 R1、R2、R3 中心的欧氏距离同时满足以下条件？到 R1 不超过 425 像素，到 R2 不超过 400 像素，到 R3 不超过 425 像素。请以 [xmin, ymin, xmax, ymax] 返回该飞机的水平包围框。

## 使用说明

[固定图输入](inputs.jsonl)沿用原样本 ID 和原始图，仅修改英文 query。与原题对照时分开运行，避免重复 ID。
