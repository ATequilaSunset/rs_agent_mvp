"""Fresh q0405 inference, with a conditional GT-neighborhood input condition."""
from datetime import datetime
import json
import math
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]
DATA = Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster')


def save(name, value):
    p = BASE/name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')


def reference_bbox():
    row = json.loads((DATA/'ThinkGeoBench.json').read_text())['405']
    text = next(d['content']['content'] for d in row['dialogs']
                if d['role'] == 'tool' and d['name'] == 'TextToBbox')
    match = re.search(r'\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)', text)
    if match is None:
        raise ValueError('q0405 source has no reference bbox')
    return list(map(int, match.groups()))


def iou(a, b):
    intersection = max(0, min(a[2],b[2])-max(a[0],b[0])) * max(0,min(a[3],b[3])-max(a[1],b[1]))
    union = (a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection
    return intersection/union if union else 0


def inspect_run(name, sample_id, offset=(0, 0)):
    run = BASE/name
    up = run/'samples'/sample_id/'upstream'
    status = json.loads((up/'status.json').read_text())
    extraction_path = up/('extraction_results.json' if status['status']=='completed' else 'extraction_results.partial.json')
    extraction = json.loads(extraction_path.read_text())
    gt = reference_bbox()  # Evaluation only, after the real generation.
    matches = []
    for obj in extraction['objects']:
        if obj['category'] != 'airplane':
            continue
        box = [v+offset[i%2] for i,v in enumerate(obj['bbox'])]
        matches.append({'id':obj['id'], 'bbox_on_original':box, 'reference_iou':iou(box,gt)})
    target_pass = any(m['reference_iou'] >= .5 for m in matches)
    native = json.loads((run/'validation.json').read_text())
    passed = status['status']=='completed' and native['passed'] and target_pass
    result = {'sample_id':sample_id, 'status':status, 'native_validation':native,
              'target_detection_pass':target_pass, 'airplane_matches':matches,
              'upstream_and_target_pass':passed, 'directed_heading_tested':False}
    save(name+'/post_generation_diagnostic.json', result)
    return result


def prepare_crop():
    """Oracle location preprocessing only; the actual bbox is never model input."""
    original = BASE/'inputs/full/images/q0405.png'
    bbox = reference_bbox()
    cx,cy = (bbox[0]+bbox[2])/2, (bbox[1]+bbox[3])/2
    side = max(320, 4*max(bbox[2]-bbox[0],bbox[3]-bbox[1]))
    with Image.open(original) as im:
        width,height = im.size
        region = [max(0,math.floor(cx-side/2)),max(0,math.floor(cy-side/2)),
                  min(width,math.floor(cx-side/2)+side),min(height,math.floor(cy-side/2)+side)]
        crop = im.convert('RGB').crop(region)
        folder = BASE/'inputs/crop/images'
        folder.mkdir(parents=True, exist_ok=False)
        crop.save(folder/'q0405.png')
        locator = im.convert('RGB')
        draw = ImageDraw.Draw(locator)
        draw.rectangle(region,outline='#ff4040',width=4)
        draw.rectangle(bbox,outline='#00ffff',width=3)
        locator.save(BASE/'crop_location.png')
    row = json.loads((BASE/'inputs/full/inputs.jsonl').read_text())
    row.update(sample_id='thinkgeo_q0405_crop',image_size={'width':crop.width,'height':crop.height})
    (BASE/'inputs/crop/inputs.jsonl').write_text(json.dumps(row,ensure_ascii=False)+'\n')
    metadata = {'condition':'GT-neighborhood oracle crop; not ordinary full-image performance',
                'source':str(original),'source_size':[width,height], 'reference_bbox_on_original':bbox,
                'reference_source':'ThinkGeoBench.json q0405 dialog TextToBbox tool observation',
                'crop_region_xyxy_on_original':region, 'crop_size':list(crop.size),
                'reference_bbox_on_crop':[v-region[i%2] for i,v in enumerate(bbox)],
                'resized':False,'rotated':False,'question_changed':False,
                'model_receives':['cropped unannotated pixels','original question','sample_id','image_size'],
                'model_does_not_receive':['reference bbox','reference heading','historical outputs']}
    save('crop_metadata.json',metadata)
    return region[:2]


def main():
    from rs_agent.cli import load_config
    from rs_agent.upstream_cli import configure_environment, read_public_inputs, run_samples
    from rs_agent.vlm_backend import Qwen4Backend
    config = load_config(BASE/'config.yaml')
    configure_environment(config)
    save('inference_started.json',{'at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat()})
    with Qwen4Backend(config['upstream']['backend'],BASE/'shared_runtime') as backend:
        code = run_samples(config,read_public_inputs(BASE/'inputs/full/inputs.jsonl'),BASE/'run_full',backend=backend)
        full = inspect_run('run_full','thinkgeo_q0405')
        save('full_stage_completed.json',{'native_exit_code':code,'result':full})
        if not full['upstream_and_target_pass']:
            print('FULL_NOT_PASSED_PREPARING_GT_NEIGHBORHOOD_CROP',flush=True)
            offset = prepare_crop()
            code = run_samples(config,read_public_inputs(BASE/'inputs/crop/inputs.jsonl'),BASE/'run_crop',backend=backend)
            cropped = inspect_run('run_crop','thinkgeo_q0405_crop',offset)
            save('crop_stage_completed.json',{'native_exit_code':code,'result':cropped})
        else:
            save('crop_stage_skipped.json',{'reason':'full-image upstream and target-detection diagnostic passed'})
    print('Q0405_EXPERIMENT_FINISHED',flush=True)


if __name__=='__main__':
    main()
