#!/usr/bin/env python3
"""train_lora.py — LoRA fine-tune on sft.jsonl ({"prompt","completion"} per line).

Refuses a base model not on allowed_models.json and data without a license manifest (guard.py).
NOT RUN in the sandbox that produced it (no GPU, no PyTorch). Modeled on Betelgeuse's
os/train/v2_sft_train.py (TRL SFTTrainer, LoRA r=32, completion-only loss). Expect to adjust
versions and batch size for your hardware.

    pip install torch transformers trl peft datasets pyyaml
    accelerate launch train_lora.py --config sft_config.yaml
"""
import argparse, json, yaml
from datasets import Dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import guard
ap = argparse.ArgumentParser(); ap.add_argument("--config", default="sft_config.yaml")
ap.add_argument("--allow-unlisted-model", action="store_true")
a = ap.parse_args()
c = yaml.safe_load(open(a.config))
print(guard.check_model(c["model"]["name_or_path"], a.allow_unlisted_model))
print(guard.check_data(Path(c["dataset"]["train_jsonl"])))
rows = [json.loads(l) for l in open(c["dataset"]["train_jsonl"]) if l.strip()]
split = int(len(rows) * 0.95)
tok = AutoTokenizer.from_pretrained(c["model"]["name_or_path"])
model = AutoModelForCausalLM.from_pretrained(c["model"]["name_or_path"], torch_dtype="bfloat16")
cfg = SFTConfig(output_dir=c["training"]["output_dir"], num_train_epochs=c["training"]["epochs"],
                per_device_train_batch_size=c["training"]["batch_size"],
                gradient_accumulation_steps=c["training"]["grad_accum"],
                learning_rate=c["training"]["lr"], lr_scheduler_type="cosine", warmup_ratio=0.05,
                bf16=True, gradient_checkpointing=True, max_length=c["dataset"]["max_seq_len"],
                completion_only_loss=True, logging_steps=5, eval_strategy="steps", eval_steps=50,
                save_steps=100, seed=42)
SFTTrainer(model=model, args=cfg, processing_class=tok,
           train_dataset=Dataset.from_list(rows[:split]), eval_dataset=Dataset.from_list(rows[split:]),
           peft_config=LoraConfig(r=32, lora_alpha=64, lora_dropout=0.05, task_type="CAUSAL_LM",
                                  target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])).train()
