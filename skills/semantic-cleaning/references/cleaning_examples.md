# Semantic Cleaning Examples - Full Format

## Example 1: Positive Review (5 stars)

**Input**:
```json
{
  "review_id": "review_3725",
  "text": "Fast Delivery- Stellar Customer Service.. Much appreciated..",
  "title": "Thankyou.. Superb Quality",
  "rating": 5
}
```

**Output**:
```json
{
  "review_id": "review_3725",
  "original_text": "Thankyou.. Superb Quality Fast Delivery- Stellar Customer Service.. Much appreciated..",
  "title": "Thankyou.. Superb Quality",
  "rating": 5,
  "cleaned_text": "Thank you. Superb Quality. Fast Delivery - Stellar Customer Service. Much appreciated.",
  "soft_labels": {
    "sentiment": {
      "negative": 0.0,
      "neutral": 0.05,
      "positive": 0.95
    },
    "confidence": 0.95,
    "entropy": 0.29
  },
  "hard_label": "positive",
  "reasoning": "评论整体表达积极情感。物流、客服、产品质量评价正面，用户满意度高，无负面反馈。",
  "cleaning_log": [
    {"type": "punctuation_normalization", "from": "..", "to": "."},
    {"type": "grammar_fix", "from": "Thankyou", "to": "Thank you"}
  ],
  "metadata": {
    "input_tokens": 202,
    "output_tokens": 139,
    "cost_yuan": 0.0031,
    "annotated_at": "2026-03-06T13:43:41Z"
  }
}
```

---

## Example 2: Negative Review (1 star)

**Input**:
```json
{
  "review_id": "review_11043",
  "text": "Look unnatural.",
  "title": "False lashes",
  "rating": 1
}
```

**Output**:
```json
{
  "review_id": "review_11043",
  "original_text": "False lashes Look unnatural.",
  "title": "False lashes",
  "rating": 1,
  "cleaned_text": "False lashes. Look unnatural.",
  "soft_labels": {
    "sentiment": {
      "negative": 0.95,
      "neutral": 0.05,
      "positive": 0.0
    },
    "confidence": 0.92,
    "entropy": 0.29
  },
  "hard_label": "negative",
  "reasoning": "评论'Look unnatural'（看起来不自然）直接表达了对假睫毛效果的负面评价。'Unnatural'是明确的负面形容词，暗示产品效果虚假、不逼真，情感倾向明确为负面。",
  "cleaning_log": [
    {"type": "punctuation_normalization", "from": "missing period", "to": "."}
  ],
  "metadata": {
    "input_tokens": 190,
    "output_tokens": 140,
    "cost_yuan": 0.0030,
    "annotated_at": "2026-03-06T13:43:31Z"
  }
}
```

---

## Example 3: Mixed Review (3 stars)

**Input**:
```json
{
  "review_id": "review_5886",
  "text": "I like the way the bottle sprays when it has water in it. I wanted to use it for other product, but it clogs the sprayer.",
  "title": "Only for Water",
  "rating": 3
}
```

**Output**:
```json
{
  "review_id": "review_5886",
  "original_text": "Only for Water I like the way the bottle sprays when it has water in it. I wanted to use it for other product, but it clogs the sprayer.",
  "title": "Only for Water",
  "rating": 3,
  "cleaned_text": "Only for Water. I like the way the bottle sprays when it has water in it. I wanted to use it for other product, but it clogs the sprayer.",
  "soft_labels": {
    "sentiment": {
      "negative": 0.55,
      "neutral": 0.35,
      "positive": 0.10
    },
    "confidence": 0.75,
    "entropy": 1.34
  },
  "hard_label": "negative",
  "reasoning": "评论包含明显的矛盾情感：前半句'I like...'表达正面（喷水效果好），但后半句'but it clogs'用转折词but引出核心问题——无法用于其他产品。整体而言，用户的实际需求未被满足，负面信息占主导。",
  "cleaning_log": [
    {"type": "punctuation_normalization", "from": "missing period", "to": "."}
  ],
  "metadata": {
    "input_tokens": 219,
    "output_tokens": 154,
    "cost_yuan": 0.0034,
    "annotated_at": "2026-03-06T13:43:37Z"
  }
}
```

---

## Example 4: Complex Review with Grammar Issues

**Input**:
```json
{
  "review_id": "review_10608",
  "text": "These only fit on a standard sized house key with a round top. I bought it to go on a car key with a small black plastic top and it would not close over it. It broke at the top seam easily WITHOUT forcing it to close.",
  "title": "Only fits on round standard sized house keys. Very cheaply made.",
  "rating": 2
}
```

**Output**:
```json
{
  "review_id": "review_10608",
  "original_text": "Only fits on round standard sized house keys. Very cheaply made. These only fit on a standard sized house key with a round top...",
  "title": "Only fits on round standard sized house keys. Very cheaply made.",
  "rating": 2,
  "cleaned_text": "Only fits on round standard-sized house keys. Very cheaply made. These only fit on a standard-sized house key with a round top...",
  "soft_labels": {
    "sentiment": {
      "negative": 0.85,
      "neutral": 0.10,
      "positive": 0.05
    },
    "confidence": 0.90,
    "entropy": 0.75
  },
  "hard_label": "negative",
  "reasoning": "评论标题明确指出'Very cheaply made'（制作非常廉价），内容包含多个负面要素：产品适用性受限、易碎断裂、对特定人群不友好。全文无正面评价，情感倾向明确为负面。",
  "cleaning_log": [
    {"type": "grammar_fix", "from": "standard sized", "to": "standard-sized"},
    {"type": "grammar_fix", "from": "standard sized", "to": "standard-sized"}
  ],
  "metadata": {
    "input_tokens": 265,
    "output_tokens": 177,
    "cost_yuan": 0.0040,
    "annotated_at": "2026-03-06T13:43:47Z"
  }
}
```

---

## Field Explanations

### soft_labels

| Sub-field | Range | Description |
|-----------|-------|-------------|
| `sentiment.negative` | 0.0-1.0 | Negative sentiment probability |
| `sentiment.neutral` | 0.0-1.0 | Neutral sentiment probability |
| `sentiment.positive` | 0.0-1.0 | Positive sentiment probability |
| `confidence` | 0.0-1.0 | Confidence in hard_label (max probability) |
| `entropy` | 0.0-~1.6 | Uncertainty measure (0 = certain, higher = more uncertain) |

**Entropy Calculation**:
```
entropy = -sum(p * log2(p)) for p in [negative, neutral, positive] if p > 0
```

### hard_label

The dominant sentiment category based on soft_labels probabilities.

### reasoning (Chinese)

50-150 character explanation of:
- Key sentiment indicators in the text
- Aspect-specific sentiments (product, logistics, service)
- Any negation or转折 words
- Why the final label was chosen

### metadata

| Field | Description |
|-------|-------------|
| `input_tokens` | Number of tokens in the input (for cost tracking) |
| `output_tokens` | Number of tokens in the output (for cost tracking) |
| `cost_yuan` | Estimated cost in RMB (based on GPT-4 pricing) |
| `annotated_at` | ISO 8601 timestamp of annotation |

### cleaning_log

List of all cleaning operations applied:
- `type`: Operation category (emoji_to_text, contraction_expansion, etc.)
- `from`: Original text before change
- `to`: Text after change

---

## Quality Validation Checklist

Before accepting an annotated record:

- [ ] Sentiment probabilities sum to 1.0 (±0.01)
- [ ] Hard_label matches the highest probability
- [ ] Confidence equals the probability of hard_label
- [ ] Entropy is calculated correctly
- [ ] Reasoning is in Chinese and explains the sentiment
- [ ] Cleaning_log accurately reflects changes made
- [ ] Metadata includes all required fields
- [ ] Cleaned_text preserves original meaning
- [ ] Rating and hard_label are consistent (1-2★ → negative, 4-5★ → positive, 3★ → mixed)
