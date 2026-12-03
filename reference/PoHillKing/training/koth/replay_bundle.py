"""Structured match telemetry & Parquet replay bundle pipeline (Item 20).

Converts version-stamped (vYYMMDD) Unity MatchLog / ObsRecorder JSONL records into
compressed Parquet replay bundles and harvests real fall states (qpos, qvel) for
get-up policy fine-tuning.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

import pyarrow as pa
import pyarrow.parquet as pq


@dataclass
class ReplayFrame:
    version: str
    match_id: str
    step: int
    sim_time: float
    fighter_id: str
    pelvis_z: float
    inference_ms: float
    qpos: list[float]
    qvel: list[float]


REPLAY_SCHEMA = pa.schema(
    [
        ("version", pa.string()),
        ("match_id", pa.string()),
        ("step", pa.int32()),
        ("sim_time", pa.float32()),
        ("fighter_id", pa.string()),
        ("pelvis_z", pa.float32()),
        ("inference_ms", pa.float32()),
        ("qpos", pa.list_(pa.float32())),
        ("qvel", pa.list_(pa.float32())),
    ]
)


def write_replay_parquet(frames: list[ReplayFrame], out_path: str) -> int:
    """Write replay frames to a Snappy-compressed Parquet bundle. Returns row count."""
    rows = [asdict(f) for f in frames]
    table = pa.Table.from_pylist(rows, schema=REPLAY_SCHEMA)
    pq.write_table(table, out_path, compression="snappy")
    return table.num_rows


def read_replay_parquet(path: str) -> list[ReplayFrame]:
    """Read a Parquet replay bundle back into typed ReplayFrame records."""
    table = pq.read_table(path)
    return [ReplayFrame(**row) for row in table.to_pylist()]


def jsonl_to_parquet(jsonl_path: str, parquet_path: str) -> int:
    """Convert a Unity MatchLog/ObsRecorder JSONL capture into a Parquet replay bundle."""
    frames: list[ReplayFrame] = []
    with open(jsonl_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            frames.append(
                ReplayFrame(
                    version=str(obj.get("version", "v000000")),
                    match_id=str(obj.get("match_id", "local")),
                    step=int(obj.get("step", 0)),
                    sim_time=float(obj.get("sim_time", 0.0)),
                    fighter_id=str(obj.get("fighter_id", "a_")),
                    pelvis_z=float(obj.get("pelvis_z", 0.0)),
                    inference_ms=float(obj.get("inference_ms", 0.0)),
                    qpos=[float(x) for x in obj.get("qpos", [])],
                    qvel=[float(x) for x in obj.get("qvel", [])],
                )
            )
    return write_replay_parquet(frames, parquet_path)


def harvest_fall_states(
    parquet_path: str,
    fall_z_threshold: float = 0.45,
) -> list[tuple[list[float], list[float]]]:
    """Extract (qpos, qvel) states where pelvis_z fell below threshold for get-up training."""
    frames = read_replay_parquet(parquet_path)
    return [(f.qpos, f.qvel) for f in frames if f.pelvis_z <= fall_z_threshold and f.qpos]
