"""Inference-only row sharding for Qwen4's large n-gram lookup table.

The native n-gram module reads ``embedding.weight.device`` before lookup. The
weight property below exposes the first shard for that device query only;
state_dict/named_parameters expose all real shards individually. It must not
be used as a dense full-table weight or for training/saving a native checkpoint.
"""
from __future__ import annotations

import torch
from torch import nn


def row_ranges(rows, parts):
    if type(rows) is not int or type(parts) is not int or not 1 <= parts <= rows:
        raise ValueError("Row sharding needs 1 <= parts <= rows")
    return [(rows*i//parts, rows*(i+1)//parts) for i in range(parts)]


class RowShardedEmbedding(nn.Module):
    def __init__(self, embedding, devices):
        super().__init__()
        if not isinstance(embedding, nn.Embedding) or embedding.weight.device.type != "cpu":
            raise ValueError("Stage the native embedding on CPU before GPU row sharding")
        if (embedding.padding_idx is not None or embedding.max_norm is not None
                or embedding.scale_grad_by_freq or embedding.sparse):
            raise ValueError("Only the native plain inference embedding is supported")
        self.num_embeddings, self.embedding_dim = embedding.weight.shape
        self.ranges = row_ranges(self.num_embeddings, len(devices))
        self.parts = nn.ModuleList()
        for (start, stop), device in zip(self.ranges, devices):
            # Copy each contiguous row slice directly to its target; never
            # materialize the complete 38 GiB tensor on any CUDA device.
            weight = embedding.weight.detach()[start:stop].to(device=device, copy=True)
            self.parts.append(nn.Embedding.from_pretrained(weight, freeze=True))

    @property
    def weight(self):
        """First-shard device anchor for native Qwen4's lookup protocol."""
        return self.parts[0].weight

    def forward(self, indices):
        if indices.dtype not in (torch.int32, torch.int64):
            raise TypeError("Embedding indices must be int32 or int64")
        flat = indices.reshape(-1)
        if flat.numel() and bool(((flat < 0) | (flat >= self.num_embeddings)).any()):
            raise IndexError("Embedding index out of range")
        output = torch.empty((flat.numel(), self.embedding_dim), dtype=self.weight.dtype, device=indices.device)
        for part, (start, stop) in zip(self.parts, self.ranges):
            positions = ((flat >= start) & (flat < stop)).nonzero(as_tuple=True)[0]
            if positions.numel():
                values = part((flat[positions]-start).to(part.weight.device)).to(output.device)
                output.index_copy_(0, positions, values)
        return output.reshape(*indices.shape, self.embedding_dim)


def shard_loaded_embedding(model, module_path, devices):
    """Replace the CPU staging table only after strict native checkpoint load."""
    original = model.get_submodule(module_path)
    sharded = RowShardedEmbedding(original, devices)
    model.set_submodule(module_path, sharded)
    return [{"module": f"{module_path}.parts.{i}", "device": str(part.weight.device),
             "row_start": start, "row_stop": stop, "shape": list(part.weight.shape),
             "weight_gib": part.weight.numel()*part.weight.element_size()/2**30}
            for i, (part, (start, stop)) in enumerate(zip(sharded.parts, sharded.ranges))]
