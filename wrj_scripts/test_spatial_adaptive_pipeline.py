"""Exp8 integration tests using saved predicted Graphs, no LLM or Gold."""
from pathlib import Path
import copy
import json
import unittest

from wrj_scripts.spatial_adaptive_pipeline import (
    CONDITIONS, prepare_spatial_plan, run_spatial_pipeline, step2_messages,
    parse_typed_answer,
)
from wrj_scripts.run_exp8_unified import bbox_match, load_frozen_dataset, preview_dataset
from wrj_scripts.spatial_subgraph_projection import decode_spatial_edges

ROOT=Path(__file__).resolve().parents[1]


def sr29():
    path=ROOT/"lz_results/exp2/refinement_01/upstream/graph.jsonl"
    for line in path.read_text().splitlines():
        row=json.loads(line)
        if row["id"]=="dior-spatial-SR29":
            data=json.loads(row["messages"][1]["content"])
            return {"sample_id":row["id"],"task_id":"SR29","image_id":"18404","query":data["query"],"answer_kind":"bboxes"},data["TEXT"]
    raise ValueError("Missing structural test graph")


def response(obj,finish="stop"):
    return {"choices":[{"finish_reason":finish,"message":{"content":json.dumps(obj,ensure_ascii=False)}}]}


def typed(kind,value,evidence=None,**extra):
    return response({"answer_type":kind,"answer":value,"evidence":evidence or [],"reason":"模拟结构验证",**extra})


class TestExp8Integration(unittest.TestCase):
    def test_small_direct_identical(self):
        q,g=sr29()
        plans=[prepare_spatial_plan(q,g,c,max_nodes=100,max_edges=10000) for c in CONDITIONS]
        self.assertTrue(all(p["route"]=="direct" for p in plans))
        self.assertEqual(plans[0]["messages"],plans[1]["messages"])
        self.assertEqual(plans[0]["messages"],plans[2]["messages"])

    def test_complex_shared_locator(self):
        q,g=sr29()
        b=prepare_spatial_plan(q,g,"B_landmark");c=prepare_spatial_plan(q,g,"C_optimized")
        self.assertEqual((b["route"],c["route"]),("multi_landmark","multi_landmark"))
        self.assertEqual(b["messages"],c["messages"])
        user=json.loads(b["messages"][1]["content"])
        self.assertEqual(set(user),{"landmark_queries","TEXT"})
        self.assertEqual(set(user["TEXT"]),{"E"});self.assertEqual(user["TEXT"]["E"],g["E"])
        self.assertNotIn("vehicle",json.dumps(user["landmark_queries"]))

    def test_sr29_real_exact_projection(self):
        q,g=sr29();original=copy.deepcopy(g)
        task=prepare_spatial_plan(q,g,"B_landmark")["task"]
        bmsg,b,_=step2_messages(q,g,{"L1":"o001","L2":"o002"},task,"B_landmark")
        cmsg,c,a=step2_messages(q,g,{"L1":"o001","L2":"o002"},task,"C_optimized")
        self.assertEqual(len(b["V"]),170)
        # Role-specific evidence stays selected; all endpoints and measurements
        # originate in the real graph (no guessed containment or ranking).
        self.assertLess(len(c["V"]),len(b["V"]))
        self.assertTrue(all(e in g["V"] for e in c["V"]))
        self.assertEqual(g,original);self.assertEqual(c["E"],g["E"])
        wire=json.loads(cmsg[1]["content"])["TEXT"]["V"]
        self.assertEqual(decode_spatial_edges(wire),c["V"])
        self.assertTrue(a["transport"]["roundtrip_exact"])

    def test_two_steps_mock_and_exposed_evidence(self):
        q,g=sr29();calls=[]
        def complete(m,b,s):
            calls.append(s)
            if s=="landmark":return response({"status":"found","landmarks":{"L1":"o001","L2":"o002"}})
            return typed("objects",["o007"],[{"kind":"edge","source":"o007","relation":"intersection_area_px2","target":"o001","value":218,"unit":"pixel^2"}],relation="mask_inside",reference_ids=["o001"])
        result=run_spatial_pipeline(q,g,"C_optimized",complete)
        self.assertEqual(calls,["landmark","answer"])
        self.assertEqual(result["status"],"completed")
        self.assertEqual(result["answer"],["o007"])
        with self.assertRaises(ValueError):
            parse_typed_answer(typed("objects",["o007"],[{"kind":"edge","source":"o007","relation":"mask_inside","target":"o002"}]),"bboxes",result["TEXT_star"])

    def test_typed_contract(self):
        _,g=sr29()
        for kind,atype,value,extra in [("count","count",0,{}),("direction","direction","左上方",{}),("distance_px","distance",12.3,{"unit":"pixel"}),("bboxes","objects",[],{})]:
            self.assertEqual(parse_typed_answer(typed(atype,value,**extra),kind,g)["answer"],value)
        evidence=[{"kind":"edge","source":"o004","relation":"intersection_area_px2","target":"o001","value":0,"unit":"pixel^2"}]
        self.assertEqual(parse_typed_answer(typed("boolean",False,evidence,relation="mask_inside"),"boolean",g)["answer"],False)
        evidence=[{"kind":"node","object_id":i,"attribute":"category","value":"vehicle"} for i in ("o003","o004")]
        self.assertEqual(parse_typed_answer(typed("objects",["o003","o004"],evidence),"ordered_bboxes",g)["answer"],["o003","o004"])
        evidence=[{"kind":"edge","source":"o007","relation":"intersection_area_px2","target":"o001","value":218,"unit":"pixel^2"}]
        self.assertEqual(parse_typed_answer(typed("number",218,evidence,unit="pixel^2",calculation={"operation":"intersection","operand_ids":["o001","o007"]}),"area_px2",g)["answer"],218)
        for kind,atype,value,extra in [("count","count",True,{}),("bboxes","objects",["missing"],{}),("direction","direction","unknown",{}),("boolean","boolean","false",{}),("distance_px","distance",-1,{"unit":"pixel"})]:
            with self.assertRaises(ValueError):parse_typed_answer(typed(atype,value,**extra),kind,g)

    def test_deferred_and_context(self):
        q,g=sr29();q["query"]="找出图中最大的一艘船。"
        called=[];r=run_spatial_pipeline(q,g,"B_landmark",lambda *a:called.append(a))
        self.assertEqual(r["status"],"unsupported_query");self.assertEqual(called,[])
        q,g=sr29();r=run_spatial_pipeline(q,g,"A_full",lambda *a:called.append(a),token_counter=lambda _:10000,max_model_len=8000)
        self.assertEqual(r["status"],"context_overflow");self.assertEqual(called,[])

    def test_bbox_order_and_preview_guards(self):
        a,b=[0,0,10,10],[20,20,30,30]
        self.assertTrue(bbox_match([b,a],[a,b],False,.5));self.assertFalse(bbox_match([b,a],[a,b],True,.5))
        self.assertFalse(bbox_match([a,a],[a,b],False,.5))
        with self.assertRaises(FileNotFoundError):load_frozen_dataset("nonexistent_test_version")
        queries,graphs,info=preview_dataset()
        self.assertEqual((len(queries),len(graphs)),(36,14))
        self.assertEqual(info["covered_queries_by_source"],{"center50":9,"pilot27":27})
        self.assertEqual(len(info["uncovered_query_ids"]),41)
        self.assertEqual(info["kind"],"nonformal_existing_graph_preview")


if __name__=="__main__":unittest.main()
