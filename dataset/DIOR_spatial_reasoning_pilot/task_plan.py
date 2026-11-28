"""Natural-language questions and their private, ID-free binding expressions."""

IMAGE_IDS = [
    '03308', '06113', '06232', '06967', '07674', '12011', '12091', '12129',
    '12301', '12996', '13775', '13930', '14762', '17162', '18404',
]

BRANCHES = {
    'semantic': '语义属性', 'position': '空间位置：坐标', 'area': '几何属性：面积',
    'distance': '度量关系：距离', 'direction': '方向关系：相对方位',
    'orientation': '方向关系：长轴朝向', 'containment': '拓扑关系：包含',
    'disjoint': '拓扑关系：相离', 'overlap': '拓扑关系：重叠',
}


def op(name, **kwargs):
    return {'op': name, **kwargs}


def cat(name):
    return op('category', category=name)


def unique(expression):
    return op('unique', items=cat(expression) if isinstance(expression, str) else expression)


def extreme(category, side):
    return op('extreme', items=cat(category), side=side)


def direction(items, reference, value):
    return op('filter_direction', items=items, reference=reference, direction=value)


def ranked(items, reference, rank='nearest', k=1, ordered=False):
    return op('rank_distance', items=items, reference=reference, rank=rank, k=k, ordered=ordered)


def parallel(items, reference):
    return op('filter_axis', items=items, reference=reference, relation='parallel')


def inside(items, region):
    return op('filter_inside', items=items, region=region)


def partial(items, reference):
    return op('filter_partial', items=items, reference=reference)


def disjoint(items, reference):
    return op('filter_disjoint', items=items, reference=reference)


def largest(items):
    return op('rank_area', items=items)


def bboxes(items):
    return op('bboxes', items=items)


def count(items):
    return op('count', items=items)


def base_question_plan():
    tasks = []

    def add(image_id, question, expression, answer_kind):
        tasks.append({'task_id': f'SR{len(tasks) + 1:02d}', 'image_id': image_id,
                      'question': question, 'expression': expression, 'answer_kind': answer_kind})

    tank_top, tank_bottom = extreme('storagetank', 'top'), extreme('storagetank', 'bottom')
    add('03308', '下方储罐的面积比上方储罐大多少平方像素？',
        op('area_difference', a=tank_bottom, b=tank_top), 'area_difference_px2')
    add('03308', '面积较大的储罐中心位于另一座储罐的哪个象限？两座储罐的中心距离是多少像素？距离保留两位小数。',
        op('larger_pair_relation', items=cat('storagetank')), 'direction_and_distance')

    crossing = unique('overpass')
    upper_service = extreme('expresswayservicearea', 'top')
    overlapping_services = partial(cat('expresswayservicearea'), crossing)
    lower_overlapping = unique(direction(overlapping_services, crossing, 'below'))
    add('06113', '与立交桥部分重叠、且中心位于立交桥上方的服务区有几处？',
        count(direction(overlapping_services, crossing, 'above')), 'count')
    add('06113', '与立交桥部分重叠、且中心位于立交桥下方的服务区，是否与最上方的服务区完全相离？',
        op('boolean_disjoint', a=lower_overlapping, b=upper_service), 'boolean')

    basketball = unique('basketballcourt')
    nearest_tennis = unique(ranked(cat('tenniscourt'), basketball))
    add('06232', '那块篮球场与中心距离它最近的网球场，是否完全相离？',
        op('boolean_disjoint', a=basketball, b=nearest_tennis), 'boolean')
    add('06232', '完整位于围栏运动场区内、且长轴与篮球场平行的网球场有几块？',
        count(parallel(inside(cat('tenniscourt'), unique('fenced_sports_area')), basketball)), 'count')

    dam, bridge = unique('dam'), unique('bridge')
    river_above = unique(direction(cat('river_corridor'), dam, 'above'))
    add('06967', '水坝上方的河道范围与那座桥梁是否部分重叠？',
        op('boolean_partial', a=river_above, b=bridge), 'boolean')
    add('06967', '水坝上方的河道范围与桥梁相交的区域，面积是多少平方像素？',
        op('intersection_area', a=river_above, b=bridge), 'area_px2')

    lower_bridge = unique(direction(cat('bridge'), unique('dam'), 'right+below'))
    lower_river = unique(direction(cat('river_corridor'), unique('dam'), 'right+below'))
    add('07674', '位于水坝右下方的那座桥梁，是否与水坝右下方的河道范围部分重叠？',
        op('boolean_partial', a=lower_bridge, b=lower_river), 'boolean')
    add('07674', '水坝右下方的河道范围内，与水坝右下方那座桥梁相交的区域面积是多少平方像素？',
        op('intersection_area', a=lower_river, b=lower_bridge), 'area_px2')

    track = unique('groundtrackfield')
    add('12011', '找到田径场上方、中心距离它最近的一块棒球场，并给出边界框。',
        bboxes(ranked(direction(cat('baseballfield'), track, 'above'), track)), 'bboxes')
    add('12011', '田径场下方那块棒球场与田径场的中心距离是多少像素？保留两位小数。',
        op('center_distance', a=unique(direction(cat('baseballfield'), track, 'below')), b=track), 'distance_px')

    basketball = unique('basketballcourt')
    lower_nearest_tennis = unique(ranked(direction(cat('tenniscourt'), basketball, 'right+below'), basketball))
    add('12091', '中心位于篮球场右下方、且中心距离它最近的网球场，长轴是否与篮球场垂直？',
        op('boolean_axis', a=lower_nearest_tennis, b=basketball, relation='perpendicular'), 'boolean')
    basketball_region = unique(op('regions_containing', items=cat('fenced_sports_area'), subject=basketball))
    add('12091', '完整位于篮球场所在围栏运动场区内、且长轴与篮球场垂直的网球场有几块？',
        count(op('filter_axis', items=inside(cat('tenniscourt'), basketball_region), reference=basketball, relation='perpendicular')), 'count')

    bottom_ship = extreme('ship', 'bottom')
    add('12129', '中心距离最下方那艘船最近的另一艘船，长轴是否与它平行？',
        op('boolean_axis', a=unique(ranked(cat('ship'), bottom_ship)), b=bottom_ship, relation='parallel'), 'boolean')
    add('12129', '最下方那艘船左侧的其他船中，哪一艘面积最大？给出边界框。',
        bboxes(largest(direction(cat('ship'), bottom_ship, 'left'))), 'bboxes')

    left_court = extreme('basketballcourt', 'left')
    bottom_court = extreme('basketballcourt', 'bottom')
    add('12301', '最左侧篮球场下方的其他篮球场中，中心距离它最近的是哪一块？给出边界框。',
        bboxes(ranked(direction(cat('basketballcourt'), left_court, 'below'), left_court)), 'bboxes')
    add('12301', '中心距离最下方篮球场最近的车辆，中心位于该篮球场的哪个象限？',
        op('quadrant', subject=unique(ranked(cat('vehicle'), bottom_court)), reference=bottom_court), 'direction')

    right_tank = extreme('storagetank', 'right')
    add('12996', '最右侧储罐左上方、中心距离它最远的储罐是哪一座？给出边界框。',
        bboxes(ranked(direction(cat('storagetank'), right_tank, 'left+above'), right_tank, rank='farthest')), 'bboxes')
    add('12996', '在最右侧储罐左下方的储罐中，面积较大的一座到最右侧储罐中心的距离是多少像素？保留两位小数。',
        op('center_distance', a=unique(largest(direction(cat('storagetank'), right_tank, 'left+below'))), b=right_tank), 'distance_px')

    bottom_plane, top_plane = extreme('airplane', 'bottom'), extreme('airplane', 'top')
    add('13775', '找到最下方飞机右上方、中心距离它最近的另一架飞机，并给出边界框。',
        bboxes(ranked(direction(cat('airplane'), bottom_plane, 'right+above'), bottom_plane)), 'bboxes')
    add('13775', '中心距离最上方飞机最近的另一架飞机，中心位于最下方飞机的哪个象限？',
        op('quadrant', subject=unique(ranked(cat('airplane'), top_plane)), reference=bottom_plane), 'direction')

    basketball = unique('basketballcourt')
    below_tennis = direction(cat('tenniscourt'), basketball, 'left+below')
    add('13930', '找到篮球场左下方、中心距离它最远的两块网球场，按从远到近输出边界框。',
        bboxes(ranked(below_tennis, basketball, rank='farthest', k=2, ordered=True)), 'ordered_bboxes')
    nearest_below_tennis = unique(ranked(below_tennis, basketball))
    add('13930', '篮球场上方的网球场中，与篮球场左下方最近那块网球场长轴平行的有几块？这里的最近按中心距离判断。',
        count(parallel(direction(cat('tenniscourt'), basketball, 'above'), nearest_below_tennis)), 'count')

    left_windmill, right_windmill = extreme('windmill', 'left'), extreme('windmill', 'right')
    add('14762', '找到最左侧风力发电机右上方、中心距离它最近的两台风力发电机，按从近到远输出边界框。',
        bboxes(ranked(direction(cat('windmill'), left_windmill, 'right+above'), left_windmill, k=2, ordered=True)), 'ordered_bboxes')
    add('14762', '中心距离最左侧风力发电机最近的另一台风力发电机，中心位于最右侧风力发电机的哪个象限？',
        op('quadrant', subject=unique(ranked(cat('windmill'), left_windmill)), reference=right_windmill), 'direction')

    top_ship = extreme('ship', 'top')
    add('17162', '找到最上方那艘船上方、中心距离它最近的两辆车，按从近到远输出边界框。',
        bboxes(ranked(direction(cat('vehicle'), top_ship, 'above'), top_ship, k=2, ordered=True)), 'ordered_bboxes')
    add('17162', '长轴与最上方那艘船平行、且中心位于它下方的车辆有几辆？',
        count(parallel(direction(cat('vehicle'), top_ship, 'below'), top_ship)), 'count')

    upper_service, lower_service = extreme('expresswayservicearea', 'top'), extreme('expresswayservicearea', 'bottom')
    add('18404', '完整位于上方服务区内的车辆中，中心距离下方服务区最近的一辆车是哪辆？给出边界框。',
        bboxes(ranked(inside(cat('vehicle'), upper_service), lower_service)), 'bboxes')
    add('18404', '与下方服务区完全相离的车辆中，面积较大的一辆车是哪辆？给出边界框。',
        bboxes(largest(disjoint(cat('vehicle'), lower_service))), 'bboxes')
    return tasks


def question_plan():
    from pathlib import Path
    from user_revisions import apply_user_revisions
    return apply_user_revisions(base_question_plan(), Path(__file__).resolve().parent)


REGION_REQUESTS = {
    '06232': [
        {'id': 'r001', 'category': 'fenced_sports_area', 'category_zh': '围栏运动场区',
         'description': '包含两块网球场与一块篮球场的完整围栏运动场区',
         'bbox_hint_only': [90, 48, 754, 695]},
    ],
    '12091': [
        {'id': 'r001', 'category': 'fenced_sports_area', 'category_zh': '围栏运动场区',
         'description': '图中左侧、包含篮球场及其下方两块网球场的围栏运动场区',
         'bbox_hint_only': [8, 33, 265, 416]},
        {'id': 'r002', 'category': 'fenced_sports_area', 'category_zh': '围栏运动场区',
         'description': '图中右侧、包含四块网球场的围栏运动场区',
         'bbox_hint_only': [276, 33, 540, 516]},
    ],
    '06967': [
        {'id': 'r001', 'category': 'river_corridor', 'category_zh': '河道范围',
         'description': '水坝上方、被桥梁跨越的完整河道平面范围，按河岸为界，包含河床和桥下遮挡段',
         'bbox_hint_only': [275, 0, 615, 500]},
    ],
    '07674': [
        {'id': 'r001', 'category': 'river_corridor', 'category_zh': '河道范围',
         'description': '水坝右下方、被下方桥梁跨越的完整河道平面范围，按河岸为界，包含桥下遮挡段',
         'bbox_hint_only': [300, 390, 800, 800]},
    ],
}
