"""Synthetic code tests only: no real dataset scoring or model calls."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from wrj_scripts.spatial_adaptive_pipeline_v9 import prepare_spatial_plan_v9,run_spatial_pipeline_v9,step2_messages_v9
from wrj_scripts.run_exp9_spatial import execute_case,summarize
from wrj_scripts.spatial_query_roles_v9 import parse_spatial_query_v9
from wrj_scripts.spatial_projection_v9 import project_attribute_graph_v9,project_landmark_graph_v9
from rs_agent.geometry import build_edges
from rs_agent.spatial_graph import DEFAULT_POLICY,CENTER_DIRECTION,validate_spatial_graph


def graph_fixture():
    nodes=[]
    for i,category,x,y in [("a","basketballcourt",10,10),("b","tenniscourt",70,50),("c","vehicle",35,25),("d","vehicle",5,35),("e","ship",40,45),("f","ship",90,45)]:
        nodes.append({"id":i,"category":category,"center":[x,y],"bbox":[x-2,y-2,x+2,y+2],"attributes":{"axis_status":"missing","axis_reason":"obb_corners_missing"}})
    edges=[]
    for a,r,b,*tail in build_edges(nodes,direction_mode="center"):
        e={"source":a,"relation":r,"target":b}
        if tail:e.update(value=tail[0],unit="pixel")
        edges.append(e)
    g={"schema_version":"spatial_v2","E":nodes,"V":edges,"metadata":{"policy":DEFAULT_POLICY.copy(),"direction_convention":CENTER_DIRECTION}}
    validate_spatial_graph(g);return g


def query(text="找到那个篮球场右侧的所有车辆。",kind="bboxes"):
    return {"sample_id":"synthetic","image_id":"mock","source_dataset":"center50","query":text,"answer_kind":kind}


def response(obj):
    return {"choices":[{"finish_reason":"stop","message":{"content":json.dumps(obj,ensure_ascii=False)}}],"usage":{"prompt_tokens":100,"completion_tokens":20,"total_tokens":120}}


def locator(value="a"):
    return response({"status":"found","landmarks":{"L1":value}})


def objects(value=("c",)):
    return response({"answer_type":"objects","answer":list(value),"reference_ids":["a"],"relation":None,
                     "evidence":[{"kind":"edge","source":i,"relation":"right","target":"a"} for i in value],"reason":"模拟对象答案"})


def count_tokens(messages):return len(json.dumps(messages,ensure_ascii=False))//20+1


class FakeResponse:
    def __init__(self,data):self.data=data
    def model_dump(self,mode):return copy.deepcopy(self.data)


class FakeClient:
    def __init__(self,outputs):
        self.outputs=list(outputs);self.calls=[];self.chat=self;self.completions=self
    def create(self,**request):
        self.calls.append(copy.deepcopy(request));value=self.outputs.pop(0)
        if isinstance(value,Exception):raise value
        return FakeResponse(value)


class TestExp9Pipeline(unittest.TestCase):
    def test_direct_identical(self):
        g=graph_fixture();q=query();p=[prepare_spatial_plan_v9(q,g,c,max_edges=1000,max_nodes=100) for c in ("A_full","B_landmark","C_optimized")]
        self.assertTrue(all(x["route"]=="direct" for x in p));self.assertEqual(p[0]["messages"],p[1]["messages"]);self.assertEqual(p[1]["messages"],p[2]["messages"])

    def test_locator_scope_and_wrong_binding_stop(self):
        g=graph_fixture();q=query();b=prepare_spatial_plan_v9(q,g,"B_landmark",max_nodes=0);c=prepare_spatial_plan_v9(q,g,"C_optimized",max_nodes=0)
        self.assertEqual(b["messages"],c["messages"])
        data=json.loads(b["messages"][1]["content"])
        self.assertNotIn("query",data);self.assertNotIn("V",data);self.assertNotIn("vehicle",json.dumps(data,ensure_ascii=False))
        calls=[]
        r=run_spatial_pipeline_v9(q,g,"C_optimized",lambda m,b,s:calls.append(s) or locator("c"),max_nodes=0)
        self.assertEqual(calls,["landmark"]);self.assertNotEqual(r["status"],"completed");self.assertEqual(r["landmarks"],{})

    def test_attribute_only_no_fake_landmark(self):
        g=graph_fixture();q=query("找出图中最大的一艘船。")
        p=prepare_spatial_plan_v9(q,g,"C_optimized",max_nodes=0)
        self.assertEqual(p["route"],"attribute_only")
        self.assertEqual(p["answer_view"]["V"],[]);self.assertEqual([n["id"] for n in p["answer_view"]["E"]],["e","f"])
        # Both ships have missing mask area; the model is allowed to abstain.
        calls=[]
        r=run_spatial_pipeline_v9(q,g,"C_optimized",lambda m,b,s:calls.append(s) or response({"answer_type":"objects","answer":None,"evidence":[],"reason":"缺少真实掩膜面积"}),max_nodes=0)
        self.assertEqual(calls,["answer"]);self.assertEqual(r["status"],"completed_null")

    def test_multi_target_union(self):
        g=graph_fixture();original=copy.deepcopy(g);q=query("找到最左侧篮球场右侧的所有车辆；找到最右侧网球场左侧的所有船；合并输出所有目标。")
        p=prepare_spatial_plan_v9(q,g,"C_optimized",max_nodes=0)
        self.assertEqual(p["route"],"multi_landmark")
        bindings={"L1":"a","L2":"b"}
        v,audit=project_landmark_graph_v9(g,bindings,p["task"],optimized=True)
        self.assertEqual(g,original);self.assertEqual(v["E"],g["E"]);self.assertEqual([g["V"][i] for i in audit["retained_edge_indices"]],v["V"])
        self.assertTrue(any(e["source"]=="c" and e["target"]=="a" for e in v["V"]))
        self.assertTrue(any(e["source"]=="e" and e["target"]=="b" for e in v["V"]))
        self.assertFalse(any({e["source"],e["target"]}=={"c","b"} for e in v["V"]))

    def test_shared_locator_physical_and_logical_usage(self):
        g=graph_fixture();q=query();options={"max_nodes":0};common={"model":"mock","temperature":.6,"top_p":.95,"seed":42,"thinking":True}
        client=FakeClient([locator(),objects(),objects()]);cache={}
        with TemporaryDirectory() as tmp:
            rows=[]
            for c in ("B_landmark","C_optimized"):
                p=prepare_spatial_plan_v9(q,g,c,token_counter=count_tokens,**options)
                rows.append(execute_case(q,g,c,p,Path(tmp)/c,common,count_tokens,options,client,cache))
            self.assertEqual(len(client.calls),3)
            self.assertTrue(all(r["status"]=="completed" for r in rows),str([(r["status"],r.get("error")) for r in rows]))
            self.assertEqual(rows[0]["landmarks"],rows[1]["landmarks"])
            self.assertEqual(summarize(rows[1:])["physical_usage"]["requests"],1)
            self.assertEqual(summarize(rows[1:])["standalone_composed_usage"]["requests"],2)

    def test_shared_failed_locator_no_retry(self):
        g=graph_fixture();q=query();options={"max_nodes":0};common={"model":"mock","temperature":.6,"top_p":.95,"seed":42,"thinking":True};cache={};client=FakeClient([RuntimeError("mock outage")])
        with TemporaryDirectory() as tmp:
            rows=[]
            for c in ("B_landmark","C_optimized"):
                p=prepare_spatial_plan_v9(q,g,c,token_counter=count_tokens,**options)
                rows.append(execute_case(q,g,c,p,Path(tmp)/c,common,count_tokens,options,client,cache))
            self.assertEqual(len(client.calls),1)
            self.assertTrue(all(r["status"]=="api_error" for r in rows))
            self.assertEqual(rows[1]["actual_completion_attempts"][0]["status"],"reused_api_error")


if __name__=="__main__":unittest.main()
