"""Tool-level feasibility probes only; no Planner, downstream, or source edits."""
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
REPO=Path('/data/lz/pythonProjects/OpenRSD')
CHECKPOINT=Path('/data/lz/models/OpenRSD/epoch_24.pth')
SUPPORT=Path('/data/lz/models/OpenRSD/Step5_3_Prepare_Visual_Text_DINOv2_support.pkl')
sys.path.insert(0,str(ROOT/'src'))
from rs_agent.trace import save_json,sha256
from rs_agent.extraction import ExtractionState,category_name,validate_extractions
from rs_agent.extraction_graph import extractions_to_graph
from rs_agent.spatial_graph import axis_attributes,validate_spatial_graph
from PIL import Image

spec=importlib.util.spec_from_file_location('openrsd_single',REPO/'SimpleRun/inference_single_image.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
import torch


def main():
    support=module.load_support(SUPPORT)
    save_json(BASE/'environment.json',{'python':sys.executable,'torch':torch.__version__,'torch_cuda':torch.version.cuda,
        'physical_gpus':os.environ.get('CUDA_VISIBLE_DEVICES'),'support_classes':list(support),
        'text_dimensions':list(next(iter(support.values()))['text_embeds'].shape),
        'novel_classes_available':{c:c in support for c in ['above-ground swimming pool','domestic garbage','building structure']},
        'purpose':'known-class functional probes; not a zero-shot accuracy benchmark or native harness run'})
    if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable for the standalone probe')
    torch.cuda.set_device(0)
    records=[]
    for qid,category in [('q0193','airplane'),('q0420','ship')]:
        image=ROOT/'lz_results/exp_thinkgeo/q0051_q0193_q0297_q0420_q0432/inputs/images'/(qid+'.jpg')
        out=BASE/qid
        sys.argv=[str(REPO/'SimpleRun/inference_single_image.py'),'--image',str(image),'--checkpoint',str(CHECKPOINT),
            '--support',str(SUPPORT),'--classes',category,'--prompt-type','text','--head','align','--support-shot','8',
            '--img-size','800','--score-thr','0.3','--device','cuda:0','--seed','42','--out-dir',str(out)]
        save_json(BASE/(qid+'_command.json'),{'argv':sys.argv,'physical_gpu':6,'cwd':str(Path.cwd())})
        torch.cuda.reset_peak_memory_stats(0)
        started=time.monotonic();module.main();elapsed=time.monotonic()-started
        peak={'allocated_gib':torch.cuda.max_memory_allocated(0)/2**30,'reserved_gib':torch.cuda.max_memory_reserved(0)/2**30}
        raw= json.loads((out/(qid+'.json')).read_text())
        with Image.open(image) as im:size={'width':im.width,'height':im.height}
        detections=[]
        for i,d in enumerate(raw['detections']):
            quad=d['polygon'];attrs=axis_attributes({'obb_corners':quad},0)
            x=[p[0] for p in quad];y=[p[1] for p in quad]
            box=[max(0.,min(size['width'],min(x))),max(0.,min(size['height'],min(y))),
                 max(0.,min(size['width'],max(x))),max(0.,min(size['height'],max(y)))]
            assert box[0]<box[2] and box[1]<box[3]
            assert raw['classes'][d['label']]==d['class_name']==category
            detections.append({'source_id':f'obb_detect:{i}','raw_class_id':d['label'],'raw_class_name':d['class_name'],
                'category':category_name(d['class_name']),'bbox':box,'confidence':d['score'],
                'obb_corners':quad,'axis_orientation_deg':attrs['axis_orientation_deg'],
                'axis_length_px':attrs['axis_length_px'],'minor_axis_length_px':attrs['minor_axis_length_px'],
                'axis_orientation_ambiguous':attrs['axis_aspect_ratio']<1.05})
        obs={'tool':'obb_detect','backend':'openrsd_feasibility_probe','status':'ok','image_size':size,'image_sha256':sha256(image),
            'model_path':str(CHECKPOINT),'support_path':str(SUPPORT),'classes':raw['classes'],
            'raw_prediction_file':str(out/(qid+'.json')),'raw_prediction_sha256':sha256(out/(qid+'.json')),
            'detections':detections,'angle_note':'longest polygon edge modulo 180, not directed heading'}
        path=out/'observation.json';save_json(path,obs)
        state=ExtractionState({'path':str(image),'sha256':sha256(image),**size})
        state.set_requirements([{'category':category,'attributes':['bbox','axis_orientation_deg']}])
        state.ingest_detections('obs_01',obs,path,[category]);validate_extractions(state.export())
        save_json(out/'extraction_results.json',state.export())
        graph=extractions_to_graph(state.export());validate_spatial_graph(graph,size['width'],size['height'])
        save_json(out/'graph.json',graph)
        row={'qid':qid,'categories':[category],'detections':len(detections),'image_size':size,
             'inference_seconds':raw['inference_seconds'],'build_load_inference_seconds':elapsed,'peak_gpu_memory':peak,
             'spatial_v2_validation_passed':True,'missing_evidence':state.missing(),
             'scores':[d['confidence'] for d in detections],'axes_deg':[d['axis_orientation_deg'] for d in detections],
             'scope':'fixed single-tool probe; main harness configuration unchanged'}
        records.append(row);save_json(BASE/'probe_summary.json',{'cases':records,'planner_called':False,'downstream_called':False})
        print('PROBE_RESULT '+json.dumps(row),flush=True)
        torch.cuda.empty_cache()


if __name__=='__main__':main()
