"""Q0345 upstream visual diagnostics: frozen HBB and neutral image crops."""
import hashlib,json,math,os,shutil,sys
from pathlib import Path

EXP=Path(__file__).resolve().parent
ROOT=EXP.parents[1]
sys.path.insert(0,str(ROOT/'src'))
os.environ.update(CUDA_VISIBLE_DEVICES='6',CUDA_DEVICE_ORDER='PCI_BUS_ID',PYTHONDONTWRITEBYTECODE='1')
from PIL import Image
from rs_agent.cli import load_config,tool_registry
from rs_agent.spatial_graph import spatial_nodes,build_spatial_graph,validate_spatial_graph
from rs_agent.trace import save_json


def crop(image,box,path):
    x1,y1,x2,y2=box;dx=(x2-x1)*.25;dy=(y2-y1)*.25
    region=[max(0,math.floor(x1-dx)),max(0,math.floor(y1-dy)),min(image.width,math.ceil(x2+dx)),min(image.height,math.ceil(y2+dy))]
    image.crop(region).save(path)
    return {'original_bbox':box,'crop_region_xyxy':region,'padding_fraction_per_side':.25,
            'crop_size':[region[2]-region[0],region[3]-region[1]],'file':str(path.relative_to(EXP)),
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    inputs=EXP/'inputs';inputs.mkdir(exist_ok=False)
    source=Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster/image/002.jpg')
    shutil.copyfile(source,inputs/'original.jpg')
    image=Image.open(inputs/'original.jpg').convert('RGB')
    config=load_config(ROOT/'configs/spatial_v2.yaml')
    # This arm intentionally requests all aircraft; no color/GT is passed to HBB.
    with tool_registry(config) as registry:
        observation=registry.call('hbb_detect',str(inputs/'original.jpg'),{'categories':['airplane']},EXP/'hbb')
        save_json(EXP/'hbb/observation.json',observation)
    graph=build_spatial_graph(spatial_nodes([observation]),measurement_sources=['hbb_detect'],
                              image_size={'width':image.width,'height':image.height})
    validate_spatial_graph(graph,image.width,image.height)
    save_json(EXP/'hbb/graph.json',graph)
    crops=EXP/'crops';crops.mkdir()
    candidates=[]
    for n in graph['E']:
        record=crop(image,n['bbox'],crops/(n['id']+'.png'))
        record.update(object_id=n['id'],category=n['category'],source='real_hbb')
        candidates.append(record)
    # User-authorized GT diagnostic only, isolated from detector inputs.
    gt=[575.,114.,635.,162.]
    diagnostic=crop(image,gt,crops/'diagnostic.png')
    diagnostic.update(source='benchmark_gt_diagnostic_only',not_available_to_hbb=True)
    save_json(EXP/'inputs/manifest.json',{'sample_id':'thinkgeo-Q0345','question':'Detect the plane with blue fuselage.',
         'source_image':str(source),'original_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
         'image_size':list(image.size),'candidate_crops':candidates,'gt_diagnostic':diagnostic,
         'crop_policy':'25 percent bbox width/height padding per side; clipped to image; lossless PNG; no marks or crop labels sent to VLM',
         'formal_graph_protocol':'spatial_v2','vlm_outputs':'Raw visual perception diagnostics; no new graph or answer protocol.'})
    print(json.dumps({'image_size':list(image.size),'real_hbb_objects':len(candidates),'crop_count':len(candidates)+1}),flush=True)


if __name__=='__main__':main()
