# Idea 4: 知识蒸馏驱动的轻量级清洗 (DistillClean)

## 核心思想
利用大型教师模型（API）生成高质量清洗样本，蒸馏到本地7B清洗Agent，实现高效轻量级清洗。

## 技术方案

### 蒸馏框架
```
教师: GPT-4/Claude API (高质量清洗)
    ↓ 生成清洗样本对
学生: 7B 本地模型 (QLoRA微调)
    ↓ 学习清洗策略
部署: 轻量级清洗Agent (8GB显存)
```

### 创新点
1. **清洗任务知识蒸馏**: 将API的清洗能力蒸馏到本地小模型
2. **数据增强蒸馏**: 教师生成多样化噪声-清洗样本对
3. **层次化蒸馏**: 先蒸馏清洗策略，再蒸馏情感分析

### 关键方法

**清洗样本生成 (教师)**
```python
def generate_cleaning_pairs(raw_comments, n_augment=5):
    pairs = []
    for comment in raw_comments:
        # 原始清洗
        clean = api_clean(comment)
        pairs.append((comment, clean))
        
        # 数据增强: 添加不同类型噪声
        for _ in range(n_augment):
            noisy = add_noise(comment, noise_type=random.choice(TYPES))
            clean_augmented = api_clean(noisy)
            pairs.append((noisy, clean_augmented))
    return pairs
```

**蒸馏损失设计**
```
L_distill = α · L_token(学生输出, 教师输出) + 
            β · L_hidden(学生隐藏层, 教师隐藏层) +
            γ · L_attention(学生注意力, 教师注意力)
```

参考 **DistillLens** (2602.13567) 的对称蒸馏思想。

**渐进式蒸馏**
- Stage 1: 冻结学生大部分参数，只训练LoRA适配器
- Stage 2: 解冻更多层，精细调整
- Stage 3: 在真实数据上微调

## 文献支撑
- **DistillLens** (2602.13567): 对称知识蒸馏
- **MiniLLM** (EMNLP 2023): 生成式模型蒸馏
- **QLoRA** (2305.14314): 高效微调

## 可行性评估
| 维度 | 评分 | 说明 |
|------|------|------|
| 创新性 | 3/5 | 知识蒸馏成熟，应用于清洗任务较新 |
| 可行性 | 5/5 | 技术路线清晰，实现难度低 |
| 影响力 | 4/5 | 可降低API依赖，提升部署效率 |

## 预期效果
- 本地清洗质量达到API的85-90%
- API调用量减少 60-70%
- 推理延迟降低 50%

## 下一步
- 构建清洗样本对数据集
- 实现渐进式蒸馏流程
- 评估蒸馏后模型效果
