# Qwen3.5 本地微调方案

## 模型选择

| 模型 | 参数量 | 4-bit显存 | 推荐场景 |
|------|--------|-----------|----------|
| **Qwen3.5-4B** | 3.8B | ~2.5GB | ✅ 8GB显存首选 |
| Qwen3.5-1.5B | 1.5B | ~1.2GB | 更低显存/更快推理 |
| Qwen3.5-0.5B | 0.5B | ~0.5GB | 极限资源 |

**推荐: Qwen3.5-4B-Instruct**
- 阿里最新开源，中文能力极强
- 4B 参数，8GB显存下训练推理都充裕
- 支持 function calling，便于扩展

---

## 1. 环境配置

### 1.1 安装依赖

```bash
# 创建环境
conda create -n qwen35 python=3.10
conda activate qwen35

# PyTorch (CUDA 12.1)
pip install torch==2.4.0 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# Transformers (需要最新版支持 Qwen3.5)
pip install transformers>=4.45.0

# PEFT & 量化
pip install peft accelerate

# Windows bitsandbytes
pip install bitsandbytes-windows

# 其他
pip install datasets wandb sentencepiece protobuf
```

### 1.2 模型下载

```python
from transformers import AutoModelForCausalLM, AutoTokenizer

model_name = "Qwen/Qwen3.5-4B-Instruct"

# 会自动下载到 ~/.cache/huggingface/
tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    model_name,
    trust_remote_code=True,
    torch_dtype="auto"
)
```

---

## 2. QLoRA 配置

### 2.1 4-bit 量化配置

```python
from transformers import BitsAndBytesConfig
import torch

bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True,
)

model = AutoModelForCausalLM.from_pretrained(
    "Qwen/Qwen3.5-4B-Instruct",
    quantization_config=bnb_config,
    trust_remote_code=True,
    device_map="auto",  # 自动分配层到GPU/CPU
)
```

### 2.2 LoRA 配置

```python
from peft import LoraConfig, get_peft_model, TaskType

# Qwen3.5 的注意力层命名
lora_config = LoraConfig(
    r=32,                    # LoRA秩
    lora_alpha=64,           # 缩放因子 (通常=2*r)
    target_modules=[
        "q_proj",            # Query投影
        "k_proj",            # Key投影  
        "v_proj",            # Value投影
        "o_proj",            # Output投影
        "gate_proj",         # MLP门控
        "up_proj",           # MLP上采样
        "down_proj",         # MLP下采样
    ],
    lora_dropout=0.05,
    bias="none",
    task_type=TaskType.CAUSAL_LM,
)

model = get_peft_model(model, lora_config)
model.print_trainable_parameters()
# 预期输出: trainable params: ~50M || all params: ~4B || trainable%: 1.25%
```

---

## 3. 数据格式

### 3.1 清洗任务数据格式

```json
[
  {
    "messages": [
      {"role": "system", "content": "你是一个电商评论清洗助手。去除噪声，保留核心语义。"},
      {"role": "user", "content": "原评论: 这手机真不错👍👍👍，就是快递有点慢！！！"},
      {"role": "assistant", "content": "清洗后: 这手机真不错，就是快递有点慢。"}
    ]
  },
  {
    "messages": [
      {"role": "system", "content": "你是一个电商评论清洗助手。去除噪声，保留核心语义。"},
      {"role": "user", "content": "原评论: 质量太差了，退货！！！再也不买了[生气]"},
      {"role": "assistant", "content": "清洗后: 质量太差了，退货，再也不买了。"}
    ]
  }
]
```

### 3.2 情感分析任务数据格式

```json
[
  {
    "messages": [
      {"role": "system", "content": "你是一个电商评论情感分析助手。给出情感评分(1-5)和方面级情感。"},
      {"role": "user", "content": "评论: 手机拍照很清晰，但电池续航一般。"},
      {"role": "assistant", "content": "{\n  \"overall\": 4,\n  \"aspects\": {\n    \"camera\": {\"sentiment\": \"positive\", \"score\": 5},\n    \"battery\": {\"sentiment\": \"neutral\", \"score\": 3}\n  }\n}"}
    ]
  }
]
```

---

## 4. 训练脚本

### 4.1 完整训练代码

```python
import torch
from transformers import (
    AutoModelForCausalLM, 
    AutoTokenizer,
    TrainingArguments,
    Trainer,
    DataCollatorForSeq2Seq,
    BitsAndBytesConfig
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from datasets import load_dataset
import json

# ============ 配置 ============
MODEL_NAME = "Qwen/Qwen3.5-4B-Instruct"
OUTPUT_DIR = "./qwen35-cleaning-lora"

# ============ 1. 加载模型 ============
bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True,
)

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    quantization_config=bnb_config,
    trust_remote_code=True,
    device_map="auto",
)

# 准备模型用于训练
model = prepare_model_for_kbit_training(model)

# ============ 2. LoRA配置 ============
lora_config = LoraConfig(
    r=32,
    lora_alpha=64,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    lora_dropout=0.05,
    bias="none",
    task_type="CAUSAL_LM",
)

model = get_peft_model(model, lora_config)
model.print_trainable_parameters()

# ============ 3. 加载数据 ============
def load_jsonl(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return [json.loads(line) for line in f]

def format_chat(example):
    """将chat格式转换为模型输入"""
    text = tokenizer.apply_chat_template(
        example['messages'], 
        tokenize=False, 
        add_generation_prompt=False
    )
    return {'text': text}

# 加载数据
dataset = load_dataset('json', data_files='train_data.jsonl', split='train')
dataset = dataset.map(format_chat)

# ============ 4. Tokenize ============
def tokenize_function(examples):
    return tokenizer(
        examples['text'],
        truncation=True,
        max_length=512,
        padding='max_length',
    )

tokenized_dataset = dataset.map(tokenize_function, batched=True)

# ============ 5. 训练参数 ============
training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    num_train_epochs=3,
    per_device_train_batch_size=2,          # 8GB显存安全值
    gradient_accumulation_steps=8,          # 有效batch=16
    learning_rate=2e-4,
    warmup_steps=100,
    logging_steps=10,
    save_steps=500,
    save_total_limit=3,
    fp16=False,                             # 4-bit用bf16
    bf16=True,
    optim="paged_adamw_8bit",               # 8-bit优化器节省显存
    report_to="wandb",                      # 可选
    remove_unused_columns=False,
)

# ============ 6. 开始训练 ============
trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=tokenized_dataset,
    data_collator=DataCollatorForSeq2Seq(tokenizer, pad_to_multiple_of=8),
)

trainer.train()

# ============ 7. 保存模型 ============
model.save_pretrained(f"{OUTPUT_DIR}/final")
tokenizer.save_pretrained(f"{OUTPUT_DIR}/final")
```

---

## 5. 推理部署

### 5.1 加载微调后的模型

```python
from peft import PeftModel

# 加载基础模型
base_model = AutoModelForCausalLM.from_pretrained(
    "Qwen/Qwen3.5-4B-Instruct",
    quantization_config=bnb_config,
    trust_remote_code=True,
    device_map="auto",
)

# 加载LoRA权重
model = PeftModel.from_pretrained(base_model, "./qwen35-cleaning-lora/final")
model = model.merge_and_unload()  # 合并权重，加速推理

# 推理
def clean_comment(text):
    messages = [
        {"role": "system", "content": "你是一个电商评论清洗助手。去除噪声，保留核心语义。"},
        {"role": "user", "content": f"原评论: {text}"}
    ]
    
    input_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(input_text, return_tensors="pt").to(model.device)
    
    outputs = model.generate(
        **inputs,
        max_new_tokens=256,
        temperature=0.1,        # 低温度，确定性输出
        do_sample=False,
    )
    
    response = tokenizer.decode(outputs[0][inputs.input_ids.shape[1]:], skip_special_tokens=True)
    return response

# 测试
print(clean_comment("这手机真不错👍👍👍，就是快递有点慢！！！"))
# 输出: 清洗后: 这手机真不错，就是快递有点慢。
```

### 5.2 vLLM 加速推理（可选）

```python
from vllm import LLM, SamplingParams

# 合并后的模型可以用vLLM加速
llm = LLM(model="./qwen35-cleaning-lora/final-merged", quantization="awq")

sampling_params = SamplingParams(temperature=0.1, max_tokens=256)
outputs = llm.generate(prompts, sampling_params)
```

---

## 6. 显存占用估算

| 配置 | 显存占用 | 说明 |
|------|----------|------|
| 4-bit 基础模型 | ~2.5 GB | Qwen3.5-4B |
| LoRA 适配器 | ~50 MB | r=32 |
| 优化器状态 (8-bit) | ~100 MB | paged_adamw_8bit |
| 梯度 | ~50 MB | 可训练参数 |
| 激活值 (batch=2, seq=512) | ~1.5 GB | 峰值 |
| **总计** | **~4.2 GB** | 8GB显存充裕 |

---

## 7. Windows 特别注意事项

```python
# 如果遇到多进程错误，设置:
import os
os.environ["TOKENIZERS_PARALLELISM"] = "false"

# DataLoader设置
dataloader_num_workers=0  # Windows必须设为0
pin_memory=False

# 如果出现CUDA错误，尝试:
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
```

---

## 8. 双层Agent集成

```python
class DoubleLayerAgent:
    def __init__(self):
        # 第一层: 清洗 (本地Qwen3.5-4B)
        self.cleaning_model = load_qwen35_lora("./cleaning-lora")
        
        # 第二层: 情感分析 (可切换)
        self.sentiment_local = load_qwen35_lora("./sentiment-lora")
        self.sentiment_api = OpenAI()  # 备用
    
    def process(self, raw_comment, use_api=False):
        # 第一层: 清洗
        cleaned = self.cleaning_model.clean(raw_comment)
        
        # 第二层: 情感分析
        if use_api:
            result = self.sentiment_api.analyze(cleaned)
        else:
            result = self.sentiment_local.analyze(cleaned)
        
        return {
            "raw": raw_comment,
            "cleaned": cleaned,
            "sentiment": result
        }
```

---

**下一步**: 需要我生成完整的数据准备脚本，还是直接提供训练启动命令？