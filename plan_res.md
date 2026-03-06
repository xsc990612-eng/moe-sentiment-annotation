# Implementation Plan: DistillClean

## 项目概述
利用 GPT-4/Claude API 作为教师模型生成高质量清洗样本，通过知识蒸馏训练本地 7B 清洗 Agent，实现电商评论的高效轻量级清洗。

---

## 1. Dataset Plan

### 1.1 数据来源
- **主要数据集**: 电商评论数据集
  - 选项A: Amazon Product Reviews (公开数据集)
  - 选项B: 自建电商评论数据集
  - 选项C: JD/Taobao 评论数据 (需脱敏处理)

### 1.2 数据集规模
- **原始数据**: 10,000+ 条电商评论
- **数据分布**: 
  - 正向评论: 40%
  - 中性评论: 20%
  - 负向评论: 40%
- **平均长度**: 50-200 字符

### 1.3 数据预处理流程

**Step 1: 噪声类型定义**
```python
NOISE_TYPES = {
    "special_chars": "添加特殊符号和表情",
    "duplication": "重复字符和词语",
    "grammar_error": "语法错误和错别字",
    "code_mixed": "中英文混合",
    "incomplete": "不完整的句子",
    "spam": "广告和无关内容"
}
```

**Step 2: 数据增强策略**
- 每条原始评论生成 5 个噪声变体
- 噪声强度: 轻度(20%)、中度(50%)、重度(80%)
- 总样本量: 10,000 × 6 = 60,000 条

**Step 3: 教师标注**
- 使用 GPT-4 API 清洗所有样本
- 提示词工程确保清洗质量一致
- 保存清洗前后的样本对

### 1.4 DataLoader 设计

```python
class CleaningDataset(Dataset):
    def __init__(self, noisy_texts, clean_texts, tokenizer, max_length=512):
        self.noisy_texts = noisy_texts
        self.clean_texts = clean_texts
        self.tokenizer = tokenizer
        self.max_length = max_length
    
    def __getitem__(self, idx):
        # 输入: 噪声文本
        # 输出: 清洗后文本 (作为生成目标)
        encoding = self.tokenizer(
            self.noisy_texts[idx],
            max_length=self.max_length,
            padding='max_length',
            truncation=True,
            return_tensors='pt'
        )
        labels = self.tokenizer(
            self.clean_texts[idx],
            max_length=self.max_length,
            padding='max_length',
            truncation=True,
            return_tensors='pt'
        )['input_ids']
        
        return {
            'input_ids': encoding['input_ids'].squeeze(),
            'attention_mask': encoding['attention_mask'].squeeze(),
            'labels': labels.squeeze()
        }
```

**DataLoader 参数:**
- batch_size: 4 (8GB显存安全值)
- gradient_accumulation_steps: 4 (有效batch=16)
- num_workers: 0 (Windows建议，避免多进程问题)
- pin_memory: False (Windows兼容)

---

## 2. Model Plan

### 2.1 架构概述
基于 QLoRA 的模型微调，使用 LoRA 适配器学习清洗任务。根据显存约束提供 3B 和 1.3B 两个版本。

### 2.2 模型选择（基于显存约束）

| 模型 | 参数量 | 4-bit显存 | 推荐场景 |
|------|--------|-----------|----------|
| **Phi-2 (3B)** | 2.7B | ~2.0 GB | ✅ 8GB显存首选 |
| Qwen2.5 (1.5B) | 1.5B | ~1.2 GB | 更低显存 |
| TinyLlama (1.1B) | 1.1B | ~0.9 GB | 极限显存 |

**⚠️ 重要调整**: 原计划的 7B 模型在 8GB 显存下训练会 OOM（需要 ~10GB+），改用 **Phi-2 (3B)** 模型。

### 2.3 组件列表

| 组件 | 对应公式 | 参考代码 | 输入 → 输出 |
|------|----------|----------|-------------|
| 基础模型 | Phi-2 3B 4-bit NF4 | `transformers.AutoModelForCausalLM` | [B, L] → [B, L, V] |
| LoRA Adapter | $W = W_0 + \frac{\alpha}{r}BA$ | `peft.LoraConfig` | 隐状态适配 |
| Tokenizer | BPE Tokenization | `transformers.AutoTokenizer` | 文本 → IDs |
| 生成解码 | Greedy/Beam Search | `model.generate()` | 隐状态 → 文本 |

### 2.4 QLoRA 配置

```python
from peft import LoraConfig, get_peft_model

lora_config = LoraConfig(
    r=32,                    # LoRA 秩（3B模型适当减小）
    lora_alpha=16,           # 缩放因子
    target_modules=[         # Phi-2 目标模块
        "q_proj", "k_proj", "v_proj", "dense"
    ],
    lora_dropout=0.05,       # Dropout
    bias="none",
    task_type="CAUSAL_LM"
)

# 4-bit 量化配置
from transformers import BitsAndBytesConfig

bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",           # NormalFloat4
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True       # Double Quantization
)
```

### 2.5 显存占用估算（Phi-2 3B）

| 组件 | 参数量 | 显存占用 |
|------|--------|----------|
| 基础模型 (4-bit) | 2.7B × 0.5 = 1.35GB | ~1.6 GB |
| LoRA 适配器 | ~40M | ~0.1 GB |
| 优化器状态 (8-bit Adam) | ~80M | ~0.2 GB |
| 梯度 | ~40M | ~0.1 GB |
| 激活值 (batch=4, seq=256) | - | ~1.5 GB |
| **总计** | - | **~3.5 GB** |

✅ 8GB 显存充裕，可支持 batch_size=4 训练

### 2.6 Windows 环境配置

**⚠️ Windows 特殊注意事项：**

1. **CUDA 版本**: 需要 CUDA 11.8+ (推荐 12.1)
2. **bitsandbytes**: Windows 需要特殊安装
   ```bash
   pip install bitsandbytes-windows
   # 或
   pip install https://github.com/jllllll/bitsandbytes-windows-webui/releases/download/wheels/bitsandbytes-0.41.1-py3-none-win_amd64.whl
   ```
3. **flash-attention**: Windows 编译困难，建议禁用
   ```python
   # 在模型加载时
   model = AutoModelForCausalLM.from_pretrained(
       model_name,
       attn_implementation="eager"  # 不使用 flash_attention
   )
   ```
4. **WSL2 推荐**: 如果原生 Windows 遇到问题，建议使用 WSL2 + Ubuntu

**Windows 安装脚本：**
```bash
# 创建 conda 环境
conda create -n distillclean python=3.10
conda activate distillclean

# 安装 PyTorch (CUDA 12.1)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 安装 transformers 和 peft
pip install transformers peft accelerate

# Windows 版 bitsandbytes
pip install bitsandbytes-windows

# 其他依赖
pip install datasets wandb scikit-learn
```

---

## 3. Training Plan

### 3.1 蒸馏损失函数

**Token-level KL 散度:**
```
L_distill = -Σ p_teacher(y|x) · log p_student(y|x)
```

**完整损失:**
```python
def distillation_loss(student_logits, teacher_logits, labels, alpha=0.5, temperature=2.0):
    # Soft targets from teacher
    soft_targets = F.softmax(teacher_logits / temperature, dim=-1)
    soft_predictions = F.log_softmax(student_logits / temperature, dim=-1)
    
    # KL divergence loss
    distill_loss = F.kl_div(
        soft_predictions, 
        soft_targets, 
        reduction='batchmean'
    ) * (temperature ** 2)
    
    # Hard target cross-entropy
    ce_loss = F.cross_entropy(
        student_logits.view(-1, student_logits.size(-1)),
        labels.view(-1),
        ignore_index=-100
    )
    
    return alpha * distill_loss + (1 - alpha) * ce_loss
```

### 3.2 渐进式蒸馏策略

**Stage 1: LoRA 适配器训练 (冻结基础模型)**
- 模型: Phi-2 3B (4-bit)
- Epochs: 5 (小模型需要更多epoch)
- Learning rate: 2e-4
- Batch size: 4 (8GB显存安全值)
- Gradient accumulation: 4 steps (有效batch=16)
- 只训练 LoRA 参数 (~40M)

**Stage 2: 全模型微调 (可选)**
- Epochs: 2
- Learning rate: 1e-5
- Batch size: 2 (显存限制)
- 训练全部参数

**Stage 3: 任务特定微调**
- Epochs: 2
- Learning rate: 5e-6
- 在真实电商数据上微调

### 3.3 优化器配置

```python
from transformers import AdamW, get_cosine_schedule_with_warmup

optimizer = AdamW(
    model.parameters(),
    lr=2e-4,
    betas=(0.9, 0.999),
    eps=1e-8,
    weight_decay=0.01
)

scheduler = get_cosine_schedule_with_warmup(
    optimizer,
    num_warmup_steps=100,
    num_training_steps=total_steps
)
```

### 3.4 训练监控

**Wandb 日志:**
- train/loss
- train/learning_rate
- eval/loss
- eval/token_accuracy
- eval/bleu_score
- eval/rouge_score
- system/gpu_memory

**早停策略:**
- patience: 3
- 监控指标: eval/loss
- 保存最佳模型

---

## 4. Testing Plan

### 4.1 评估指标

| 指标 | 公式/描述 | 期望范围 |
|------|-----------|----------|
| Token Accuracy | 预测token与清洗文本匹配率 | > 85% |
| BLEU-4 | 生成质量 | > 0.70 |
| ROUGE-L | 召回率导向的F1 | > 0.75 |
| 人工评分 | 1-5分清洗质量 | > 4.0 |
| 推理延迟 | 单条评论处理时间 | < 100ms |
| 显存占用 | GPU内存使用 | < 7.5GB |

### 4.2 对比基线

| 方法 | 描述 |
|------|------|
| Rule-based | 基于规则的清洗 (正则表达式) |
| GPT-4 API | 教师模型 (全量API调用) |
| Full Fine-tune | 全参数微调 (16-bit) |
| LoRA Only | 仅LoRA微调 (无蒸馏) |
| **DistillClean (Ours)** | 知识蒸馏 + QLoRA |

### 4.3 消融实验

**实验 1: 蒸馏 vs 无蒸馏**
- 对比使用教师标签 vs 仅使用硬标签
- 验证蒸馏效果

**实验 2: 不同 LoRA 秩**
- r=16, 32, 64, 128
- 分析秩对性能和效率的影响

**实验 3: 数据增强策略**
- 无增强 vs 轻度增强 vs 重度增强
- 验证数据增强效果

**实验 4: 量化精度对比**
- 4-bit NF4 vs 8-bit vs 16-bit
- 分析量化对清洗质量的影响

### 4.4 部署测试

**压力测试:**
- 并发请求: 1, 5, 10
- 吞吐量: 请求/秒
- 内存稳定性: 长时间运行

**成本对比:**
- API调用成本 vs 本地推理成本
- 计算资源成本分析

---

## 5. 项目结构

```
distillclean/
├── data/
│   ├── raw/                    # 原始评论数据
│   ├── processed/              # 处理后数据
│   └── distilled/              # 教师标注数据
├── src/
│   ├── models/                 # 模型定义
│   ├── trainers/               # 训练逻辑
│   ├── data/                   # 数据加载
│   └── utils/                  # 工具函数
├── configs/
│   ├── qlora_config.yaml       # QLoRA配置
│   └── train_config.yaml       # 训练配置
├── scripts/
│   ├── prepare_data.py         # 数据准备
│   ├── generate_teacher.py     # 教师标注
│   ├── train.py                # 训练脚本
│   └── evaluate.py             # 评估脚本
├── checkpoints/                # 模型检查点
└── logs/                       # 训练日志
```

---

## 6. 时间线

| 阶段 | 任务 | 预计时间 |
|------|------|----------|
| Week 1 | 数据收集与预处理 | 3天 |
| Week 1 | 教师标注 (API调用) | 2天 |
| Week 2 | Stage 1 蒸馏训练 | 3天 |
| Week 2 | Stage 2 微调 | 2天 |
| Week 3 | 评估与消融实验 | 3天 |
| Week 3 | 部署测试 | 2天 |

**总计: 3周**

---

## 7. 风险与缓解

| 风险 | 影响 | 缓解策略 |
|------|------|----------|
| API成本过高 | 高 | 限制教师样本量至10K; 使用缓存 |
| 显存溢出 | 高 | 减小batch_size; 使用gradient checkpointing |
| 清洗质量不达标 | 中 | 增加教师标注质量检查; 调整蒸馏温度 |
| 推理延迟过高 | 中 | 使用vLLM加速; 模型量化优化 |

---

## 8. 模型对比与选择建议

| 模型 | 显存需求 | 清洗质量 | 推理速度 | 推荐度 |
|------|----------|----------|----------|--------|
| **Phi-2 (3B)** | ~3.5GB | 高 | 快 | ⭐⭐⭐⭐⭐ |
| Qwen2.5 (1.5B) | ~2.0GB | 中高 | 很快 | ⭐⭐⭐⭐ |
| TinyLlama (1.1B) | ~1.5GB | 中等 | 极快 | ⭐⭐⭐ |
| LLaMA-2-7B | ~10GB+ | 很高 | 中等 | ❌ 超出预算 |

**最终推荐: Phi-2 (3B)**
- 微软开源，中文支持好
- 3B 参数但性能接近 7B 模型
- 8GB 显存下训练推理都充裕
- Windows 兼容性良好

1. **数据准备**: 收集电商评论数据
2. **环境搭建**: 安装 transformers, peft, bitsandbytes
3. **教师标注**: 编写 GPT-4 提示词并生成清洗样本
4. **基线训练**: 先训练 Rule-based 和 LoRA-only 基线

---

**参考文献:**
- QLoRA (2305.14314): 4-bit量化与LoRA微调
- DistillLens (2602.13567): 对称知识蒸馏
- MiniLLM (EMNLP 2023): 生成式模型蒸馏
