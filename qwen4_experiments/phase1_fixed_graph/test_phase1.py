"""Score and reporting checks. Uses synthetic answers only, never reads reference files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import score
from dashboard import reversed_edges
from report import metric, summarize
from run import SMOKE, ReplayClient, public_inputs, save, setup


class PhaseOneTests(unittest.TestCase):
    def test_default_subset_and_archive_are_explicit(self):
        with TemporaryDirectory() as root, patch("run.public_inputs",return_value=[]) as select:
            meta,_=setup(Path(root)/"run_tmp")
            select.assert_called_once_with(SMOKE)
            self.assertEqual(meta["selection"], list(SMOKE))
            self.assertEqual(len(set(SMOKE)), 7)
        for bad in ([], [SMOKE[0], SMOKE[0]]):
            with self.assertRaises(ValueError):
                public_inputs(bad)

    def test_replay_refuses_request_drift(self):
        with TemporaryDirectory() as root:
            client=ReplayClient.__new__(ReplayClient)
            path=Path(root)/"request.json"
            save(path, {"messages":["original"]})
            save(path.with_name("response.json"), {"ok":True})
            client.requests=[path]
            with self.assertRaisesRegex(ValueError,"No matching archived request"):
                client({"messages":["modified"]})
            self.assertEqual(client({"messages":["original"]}), {"ok":True})
            self.assertFalse(client.requests)

    def test_subset_also_waits_for_the_final_sample(self):
        with TemporaryDirectory() as root, patch.object(score, "score_dior") as score_dior:
            out=Path(root)
            save(out/"manifest.json",{"samples":[{"sample_id":sid} for sid in SMOKE[:2]]})
            save(out/"samples"/SMOKE[0]/"terminal.json",{})
            with self.assertRaisesRegex(RuntimeError,"1/2"):
                score.score(out)
            score_dior.assert_not_called()

    def test_unfinished_run_cannot_open_gold(self):
        with TemporaryDirectory() as root, patch.object(score,"score_dior") as score_dior:
            out=Path(root)
            save(out/"manifest.json",{"samples":[{"sample_id":str(i)} for i in range(91)]})
            with self.assertRaisesRegex(RuntimeError,"Refuse to open references"):
                score.score(out)
            score_dior.assert_not_called()

    def test_rejected_target_list_cannot_silently_become_correct(self):
        graph={"E":[{"id":"a","category":"airplane","bbox":[0,1,10,11]}]}
        answer={"status":"needs_evidence","answer_type":"objects","raw_target_ids":["a"],
                "finish_reason":"stop","strict_json_valid":True,"target_ids":None}
        r={"status":answer["status"],"answer":answer}
        self.assertEqual(score.raw_objects(answer,graph),graph["E"])
        self.assertIsNone(score.normalized({"answer_kind":"bboxes"},r))
        self.assertIsNone(score.normalized({"answer_kind":"count"},r))
        for bad in [{"finish_reason":"length"},{"strict_json_valid":False},{"raw_target_ids":["a","a"]},
                    {"raw_target_ids":["other"]}]:
            self.assertIsNone(score.raw_objects({**answer,**bad},graph))

    def test_valid_empty_set_false_and_order(self):
        a={"status":"answered","answer_type":"objects","target_ids":[]}
        r={"status":"answered","answer":a}
        self.assertIs(score.normalized({"answer_kind":"count"},r),0)
        a["target_ids"]=["o002","o001"]
        self.assertEqual(score.normalized({"answer_kind":"ordered_bboxes"},r),["o002","o001"])
        a.update(answer_type="boolean",value=False)
        self.assertIs(score.normalized({"answer_kind":"boolean"},r),False)
        self.assertIsNone(score.normalized({"answer_kind":"count"},r))
        self.assertIsNone(score.normalized({"answer_kind":"direction"},r))

    def test_measurements_respect_operation_and_units(self):
        a={"status":"answered","answer_type":"number","value":15,"unit":"pixel^2",
           "calculation":{"operation":"intersection"}}
        r={"status":"answered","answer":a}
        self.assertEqual(score.normalized({"answer_kind":"area_px2"},r),15)
        self.assertIsNone(score.normalized({"answer_kind":"area_difference_px2"},r))
        a.update(unit="meter",calculation={"operation":"dist_center_px"})
        self.assertIsNone(score.normalized({"answer_kind":"distance_px"},r))

    def test_graph_coverage_is_one_to_one(self):
        n={"category":"vehicle","bbox":[0,0,10,10]}
        self.assertFalse(score.reachable([n,n],{"E":[n]},.5))
        self.assertFalse(score.reachable([n],{"E":[dict(n,category="airplane")]},.5))
        self.assertTrue(score.reachable([n],{"E":[n,n]},.5))

    def test_reversed_edge_diagnostic_needs_both_graph_facts(self):
        claim=dict(kind="edge",source="a",relation="left",target="b")
        answer=dict(feedback=[dict(code="relation_missing")],raw_answer={"evidence":[claim]})
        first=dict(source="a",relation="right",target="b")
        second=dict(source="b",relation="left",target="a")
        self.assertEqual(reversed_edges(answer,{"V":[first]}),[])
        self.assertEqual(reversed_edges(answer,{"V":[first,second]}),[{"model":claim,"graph":first}])
        self.assertEqual(claim["relation"],"left")

    def test_scoring_denominator_includes_abstentions_and_overflow(self):
        def row(status,correct):
            return dict(status=status,correct=correct,mismatch=False,prompt=0,completion=0,calls=0,elapsed=0,runInfo={"calls":[]})
        m=metric([row("answered",True),row("needs_evidence",False),row("context_overflow",False),row("answered",None)])
        self.assertEqual((m["total"],m["eligible"],m["correct"],m["rate"],m["unscored"]),(4,3,1,1/3,1))


if __name__=="__main__":
    unittest.main()
