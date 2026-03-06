# Amazon Reviews Sentiment Annotation

使用 DeepSeek V3 进行情感标注的 Amazon 评论数据集。

## 数据集

- **来源**: Amazon Product Reviews
- **数量**: 500 条 (已标注)
- **标注模型**: DeepSeek V3 (deepseek-chat)

## 标注格式

每条评论包含以下字段：

```json
{
  "review_id": "review_0",
  "title": "评论标题",
  "review": "评论内容（截断）",
  "rating": 4,
  "annotation": {
    "sentiment": {
      "positive": 0.7,
      "neutral": 0.2,
      "negative": 0.1
    },
    "confidence": 0.85,
    "reasoning": "中文分析理由"
  },
  "cost_cny": 0.0005,
  "tokens": {
    "input": 120,
    "output": 80
  },
  "annotated_at": "2026-03-06T14:00:00"
}
```

## 标注说明

- **sentiment**: 三种情感的概率分布，总和为 1.0
- **confidence**: 模型对标注结果的置信度
- **reasoning**: 中文分析理由（30字以内）
- **cost_cny**: 单条标注成本（人民币）

## 使用方式

```python
import json

# 读取标注数据
with open('output/deepseek_annotated_full.jsonl', 'r') as f:
    for line in f:
        data = json.loads(line)
        print(data['annotation']['sentiment'])
```

## 成本

- 平均每条评论: ¥0.0004
- 500条总成本: ~¥0.20

## License

MIT
