"""Exact lookup parity and deployment planning; no large weights or CUDA needed."""
import copy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch
from torch import nn

from rs_agent.ngram_sharding import RowShardedEmbedding, row_ranges, shard_loaded_embedding
from rs_agent.vlm_backend import qwen4_placement


class ShardedLookupTests(unittest.TestCase):
    def test_lookup_is_exact_for_odd_boundaries_duplicates_and_noncontiguous_inputs(self):
        for dtype in (torch.float32, torch.bfloat16):
            for parts in (2, 3, 4):
                with self.subTest(dtype=dtype, parts=parts):
                    original = nn.Embedding.from_pretrained(torch.arange(17*5).reshape(17, 5).to(dtype))
                    sharded = RowShardedEmbedding(original, ["cpu"]*parts)
                    ids = torch.tensor([[0, 16, 8, 0], [7, 8, 9, 16]]).T
                    self.assertTrue(torch.equal(original(ids), sharded(ids)))
                    self.assertEqual(sharded(ids).dtype, dtype)
                    self.assertEqual(sum(p.numel() for p in sharded.parameters()), original.weight.numel())
                    self.assertTrue(all(not p.requires_grad for p in sharded.parameters()))

    def test_invalid_indices_and_empty_batches(self):
        sharded = RowShardedEmbedding(nn.Embedding(5, 3), ["cpu", "cpu"])
        self.assertEqual(sharded(torch.empty((2, 0), dtype=torch.long)).shape, (2, 0, 3))
        for ids in (torch.tensor([-1]), torch.tensor([5])):
            with self.assertRaises(IndexError):
                sharded(ids)
        with self.assertRaises(TypeError):
            sharded(torch.tensor([1.0]))
        for rows, parts in ((0, 1), (2, 3), (2, 0), (2, True)):
            with self.assertRaises(ValueError):
                row_ranges(rows, parts)

    def test_replaces_only_named_embedding_and_keeps_individual_real_weights(self):
        model = nn.Module()
        model.lookup = nn.Embedding(17, 4)
        model.other = nn.Linear(4, 4)
        before = copy.deepcopy(model.other.state_dict())
        original = model.lookup(torch.tensor([0, 8, 16])).detach()
        audit = shard_loaded_embedding(model, "lookup", ["cpu", "cpu"])
        self.assertTrue(torch.equal(model.lookup(torch.tensor([0, 8, 16])), original))
        self.assertEqual([a["row_start"] for a in audit], [0, 8])
        self.assertEqual([a["row_stop"] for a in audit], [8, 17])
        self.assertEqual(set(model.lookup.state_dict()), {"parts.0.weight", "parts.1.weight"})
        for k, value in before.items():
            self.assertTrue(torch.equal(value, model.other.state_dict()[k]))

    def test_native_qwen_ngram_forward_keeps_hashing_and_lookup_results(self):
        from transformers.models.qwen4_moe.modeling_qwen4_moe import Qwen4MoeTextNGramEmbedding
        config = SimpleNamespace(ngram_size=3, heads_per_ngram=2, vocab_size=32,
            ngram_vocab_size_base=11, seed=42, eos_token_id=0, make_ngram_vocab_size_divisible_by=8)
        module = Qwen4MoeTextNGramEmbedding(config, embedding_dim=16, layer_idx=1)
        ids = torch.tensor([[1, 2, 3, 0, 4, 5], [6, 0, 7, 8, 9, 10]])
        original = module(ids, cache=None).detach()
        module.ngram_embedding = RowShardedEmbedding(module.ngram_embedding, ["cpu", "cpu", "cpu"])
        self.assertTrue(torch.equal(module(ids, cache=None), original))


class TinyModel(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.model = nn.Module()
        self.model.visual = nn.Linear(2, 2)
        self.model.language_model = nn.Module()
        language = self.model.language_model
        language.embed_tokens = nn.Embedding(4, 2)
        language.layers = nn.ModuleList([nn.Linear(2, 2) for _ in range(4)])
        language.layers[1].ple = nn.Module()
        language.layers[1].ple.ngram_embedding = nn.Embedding(17, 4)
        language.hyper_connection_mixer = nn.Linear(2, 2)
        self.lm_head = nn.Linear(2, 4)


class PlacementTests(unittest.TestCase):
    def plan(self, visible, shards):
        with patch.object(torch.cuda, "device_count", return_value=visible), \
             patch.object(torch.cuda, "mem_get_info", return_value=(128*2**30, 128*2**30)):
            return qwen4_placement(SimpleNamespace(text_config=SimpleNamespace(num_hidden_layers=4)),
                                   torch, TinyModel, ngram_gpu_count=shards)

    def test_six_cards_plan_four_backbone_and_two_row_shards(self):
        mapping, plan = self.plan(6, 2)
        self.assertEqual(plan["backbone_gpu_count"], 4)
        self.assertEqual(plan["ngram_shard_devices"], ["cuda:4", "cuda:5"])
        self.assertEqual(mapping[plan["ngram_module"]], "cpu")
        self.assertEqual(len(plan["weight_gib"]), 6)
        self.assertAlmostEqual(sum(plan["weight_gib"][-2:]), 17*4*2/2**30)

    def test_default_four_and_two_card_modes_keep_previous_ngram_placement(self):
        for visible, expected in ((4, "cuda:3"), (2, "cpu")):
            mapping, plan = self.plan(visible, 1)
            self.assertEqual(mapping[plan["ngram_module"]], expected)
            self.assertFalse(plan["ngram_shard_devices"])

    def test_rejects_invalid_gpu_counts_and_insufficient_staging_memory(self):
        for visible, shards in ((2, 2), (4, 4), (6, True)):
            with self.subTest(visible=visible, shards=shards), self.assertRaises(ValueError):
                self.plan(visible, shards)
        with patch("rs_agent.vlm_backend.Path.read_text", return_value="MemAvailable: 1 kB\n"), \
             self.assertRaisesRegex(RuntimeError, "host memory"):
            self.plan(6, 2)


if __name__ == "__main__":
    unittest.main()
