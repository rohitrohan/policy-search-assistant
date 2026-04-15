import tempfile

import numpy as np

from engine.store import VectorStore
from schema import PlanType


def _rand_vec(dim=128):
    return np.random.randn(dim).astype(np.float32).tolist()


def test_add_and_search(make_chunk):
    store = VectorStore(dimension=128)
    chunks = [make_chunk(chunk_id="c%d" % i) for i in range(5)]
    vecs = [_rand_vec() for _ in range(5)]
    store.add(chunks, vecs)

    assert store.size == 5
    results = store.search(vecs[0], top_k=3)
    assert len(results) == 3
    assert results[0][1] >= results[1][1]


def test_plan_type_filter(make_chunk):
    store = VectorStore(dimension=128)
    ma = make_chunk(chunk_id="ma1", plan_types=[PlanType.medicare_advantage])
    med = make_chunk(chunk_id="med1", plan_types=[PlanType.medicaid])
    both = make_chunk(chunk_id="both1", plan_types=[PlanType.medicare_advantage, PlanType.medicaid])

    vecs = [_rand_vec() for _ in range(3)]
    store.add([ma, med, both], vecs)

    results = store.search(vecs[1], top_k=10, plan_type_filter=PlanType.medicaid)
    ids = {r[0].chunk_id for r in results}
    assert "med1" in ids
    assert "both1" in ids
    assert "ma1" not in ids


def test_save_load_round_trip(make_chunk):
    store = VectorStore(dimension=64)
    chunks = [make_chunk(chunk_id="c%d" % i) for i in range(3)]
    vecs = [_rand_vec(64) for _ in range(3)]
    store.add(chunks, vecs)

    with tempfile.TemporaryDirectory() as td:
        store.save(td)
        loaded = VectorStore.load(td)
        assert loaded.size == 3
        results = loaded.search(vecs[0], top_k=1)
        assert len(results) == 1
        assert results[0][0].chunk_id == "c0"


def test_empty_store_search():
    store = VectorStore(dimension=128)
    assert store.search(_rand_vec(), top_k=5) == []
