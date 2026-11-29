"""在 Windows WSL 或 Linux 的独立环境中一次性生成文字音效。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Iterable, Iterator
from contextlib import redirect_stdout
from pathlib import Path

from .strict_json import integer, number, object_fields, string

STEPS = 100


def load_request(path: Path) -> tuple[str, float, int]:
    request = object_fields(
        json.loads(path.read_text(encoding="utf-8")),
        required={"schema", "prompt", "duration_seconds", "seed"},
    )
    if request["schema"] != "moss_soundeffect_request_v1":
        raise ValueError("MOSS-SoundEffect request schema 不受支持。")
    prompt = string(request["prompt"], "prompt", maximum=1000).strip()
    if not prompt:
        raise ValueError("音效描述不能为空。")
    seconds = number(request["duration_seconds"], "duration_seconds", minimum=0.1, maximum=30)
    seed = integer(request["seed"], "seed", minimum=0, maximum=2**63 - 1)
    return prompt, round(seconds, 1), seed


def emit(**message) -> None:
    print(json.dumps(message), file=sys.__stdout__, flush=True)


def sampling_progress(timesteps: Iterable) -> Iterator:
    for step, timestep in enumerate(timesteps):
        if step % 5 == 0:
            emit(event="progress", value=0.15 + 0.75 * step / STEPS, message="正在生成音效。")
        yield timestep


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request-file", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    args = parser.parse_args()
    prompt, seconds, seed = load_request(args.request_file)
    if not (args.model_dir / "model_index.json").is_file():
        raise RuntimeError("MOSS-SoundEffect 权重未就绪，请检查节点准备状态。")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["TORCHDYNAMO_DISABLE"] = "1"
    emit(event="progress", value=0.05, message="正在加载 MOSS-SoundEffect。")
    with redirect_stdout(sys.stderr):
        import numpy as np
        import soundfile as sf
        import torch
        from moss_soundeffect_v2 import MossSoundEffectPipeline

        if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
            raise RuntimeError("MOSS-SoundEffect 需要支持 BF16 的 CUDA 节点。")
        pipeline = MossSoundEffectPipeline.from_pretrained(
            args.model_dir, torch_dtype=torch.bfloat16, device="cuda", local_files_only=True
        )
        audio = (
            pipeline(
                prompt=prompt,
                seconds=seconds,
                num_inference_steps=STEPS,
                cfg_scale=4.0,
                sigma_shift=5.0,
                seed=seed,
                progress_bar_cmd=sampling_progress,
            )[0]
            .detach()
            .float()
            .cpu()
            .numpy()
            .T
        )
        expected = (round(seconds * 48_000), 1)
        if (
            pipeline.sample_rate != 48_000
            or audio.shape != expected
            or not np.isfinite(audio).all()
        ):
            raise RuntimeError("MOSS-SoundEffect 输出的采样率、时长或波形不合法。")
        sf.write(args.request_file.parent / "output.wav", audio, 48_000, subtype="PCM_16")
    emit(event="progress", value=1.0, message="音效已写好。")
    emit(event="summary", text=f"MOSS-SoundEffect v2.0 · {seconds:g} 秒 · {STEPS} 步 · seed={seed}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        emit(event="error", message=str(exc))
        raise SystemExit(1) from exc
