"""Train with GRPO using mathcheck as the reward. pip install mathcheck trl datasets"""

from datasets import load_dataset
from trl import GRPOConfig, GRPOTrainer

from mathcheck import math_reward

# any dataset with a "prompt" column and an "answer" (or "solution") column
ds = load_dataset("openai/gsm8k", "main", split="train")
ds = ds.map(lambda x: {"prompt": x["question"] + "\nPut the final answer in \\boxed{}.", "answer": x["answer"].split("####")[-1].strip()})

trainer = GRPOTrainer(
    model="Qwen/Qwen2.5-0.5B-Instruct",
    reward_funcs=[math_reward],  # 1.0 if the boxed answer matches, else 0.0
    args=GRPOConfig(output_dir="grpo-mathcheck"),
    train_dataset=ds,
)
trainer.train()
