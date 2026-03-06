# 英文评论清洗 Agent 设计方案

## 针对数据发现的问题

### 1. Soft Labels 校准

需要重新标注的低质量样本：

| review_id | rating | 当前分布 | 建议分布 | 原因 |
|-----------|--------|----------|----------|------|
| review_8972 | 1星 | 0.33/0.33/0.33 | **0.05/0.15/0.80** | 标题"Not enough sticking power" + "worst" + "not purchase again" |
| review_295 | 1星 | 0.33/0.33/0.33 | **0.05/0.15/0.80** | "looks awkward", "shorter than advertised", "have to style it yourself" |
| review_11043 | 1星 | 0.33/0.33/0.33 | **0.05/0.15/0.80** | "Look unnatural" |
| review_19227 | 2星 | 0.33/0.33/0.33 | **0.15/0.20/0.65** | "Hard to apply", "look unnatural", "Too dark" |
| review_19146 | 2星 | 0.33/0.33/0.33 | **0.15/0.25/0.60** | "NOT satin lined", "overpriced" |

### 2. 英文评论清洗任务定义

#### 2.1 清洗目标

**输入**: 原始英文评论（带噪声、缩写、口语化）
**输出**: 规范化英文评论（语法正确、结构清晰）

#### 2.2 具体清洗操作

| 类型 | 示例 | 清洗后 |
|------|------|--------|
| **缩写展开** | doesnt, its, wasnt | doesn't, it's, wasn't |
| **连接词规范化** | Although now, I... / But it... | However, I... / Nevertheless, it... |
| **大小写规范化** | Smells Good! / THE BEST | Smells good! / The best |
| **冗余标点** | !! , ...,  | ! , . |
| **口语化连接** | So, I wanted... / Anyway I found... | Therefore, I wanted... / In any case, I found... |
| **重复表达** | very very pale | very pale |
| **缺失主语** | Doesnt file them at all | It doesn't file them at all |

### 3. 训练数据格式

```json
{
  "messages": [
    {
      "role": "system",
      "content": "You are an English text cleaner for e-commerce reviews. Normalize grammar, expand contractions, and improve readability while preserving the original meaning and sentiment."
    },
    {
      "role": "user",
      "content": "Original: This doesnt do a thing to my nails, its doesnt file them at all, its useless, and the small tips are hard to put on. Either is too loose or to tight."
    },
    {
      "role": "assistant",
      "content": "Cleaned: This doesn't do a thing to my nails; it doesn't file them at all. It's useless, and the small tips are hard to put on. Either they're too loose or too tight."
    }
  ],
  "annotations": {
    "changes": [
      {"type": "contraction", "from": "doesnt", "to": "doesn't"},
      {"type": "contraction", "from": "its", "to": "it's"},
      {"type": "punctuation", "from": ", its useless", "to": ". It's useless"},
      {"type": "grammar", "from": "Either is", "to": "Either they're"},
      {"type": "spelling", "from": "to tight", "to": "too tight"}
    ]
  }
}
```

### 4. 双层 Agent 架构（英文版）

```
原始英文评论
    ↓
[Layer 1: Base Cleaner - 规则]
- HTML decode
- URL/Email removal
- Whitespace normalize
    ↓
[Layer 2: Semantic Cleaner - Qwen3.5]
- Contraction expansion
- Grammar correction
- Punctuation normalization
- Colloquial → Formal
    ↓
清洗后英文评论
    ↓
[Sentiment Analyzer]
- API or local model
- 输出软标注
```

### 5. 标注质量修复脚本

```python
def recalibrate_soft_labels(rating, text, title):
    """基于rating和文本内容重新计算soft labels"""
    
    # 基础分布
    if rating == 5:
        base = {"positive": 0.85, "neutral": 0.10, "negative": 0.05}
    elif rating == 4:
        base = {"positive": 0.70, "neutral": 0.20, "negative": 0.10}
    elif rating == 3:
        base = {"positive": 0.30, "neutral": 0.50, "negative": 0.20}
    elif rating == 2:
        base = {"positive": 0.15, "neutral": 0.25, "negative": 0.60}
    else:  # rating == 1
        base = {"positive": 0.05, "neutral": 0.15, "negative": 0.80}
    
    # 关键词调整
    negative_words = ['not', 'never', 'worst', 'useless', 'disappointed', 'awkward', 'doesnt work']
    positive_words = ['love', 'best', 'great', 'excellent', 'amazing', 'perfect']
    
    text_lower = (title + " " + text).lower()
    
    neg_count = sum(1 for w in negative_words if w in text_lower)
    pos_count = sum(1 for w in positive_words if w in text_lower)
    
    # 简单调整
    if neg_count > pos_count + 1:
        base["negative"] += 0.10
        base["positive"] -= 0.10
    elif pos_count > neg_count + 1:
        base["positive"] += 0.10
        base["negative"] -= 0.10
    
    # 归一化
    total = sum(base.values())
    return {k: round(v/total, 2) for k, v in base.items()}
```

### 6. 下一步建议

1. **优先修复 soft labels** - 特别是1-2星的负面评论
2. **生成清洗训练数据** - 用 GPT-4 生成500-1000条带标注的清洗样本
3. **微调 Qwen3.5** - 英文评论清洗任务
4. **验证清洗效果** - 清洗后的评论情感一致性检查

需要我先帮你修复这批数据的 soft labels，还是直接开始生成清洗训练数据？