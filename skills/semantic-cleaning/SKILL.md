---
name: semantic-cleaning
description: "Use when user needs to clean and normalize e-commerce review text for sentiment analysis. Handles emoji-to-text conversion, contraction expansion, colloquial-to-formal conversion, grammar correction, and text normalization while preserving semantic meaning. Supports both Chinese and English reviews."
metadata:
  {
    "openclaw":
      {
        "emoji": "🧹",
        "requires": { "bins": ["python3"] },
      },
  }
---

# Semantic Text Cleaning

**Don't ask permission. Just do it.**

Clean and normalize e-commerce review text for downstream sentiment analysis. Focus on semantic preservation while removing noise.

---

## Overview

This skill implements **Layer 1: Semantic Cleaning** of a three-layer cleaning pipeline:

- **Layer 0 (Rule-based)**: HTML decode, URL removal, whitespace normalization
- **Layer 1 (Semantic)**: 🎯 **This skill** - LLM-based semantic cleaning
- **Layer 2 (ML-specific)**: Tokenization, stopword removal, stemming

### Supported Operations

| Operation | Input Example | Output Example |
|-----------|---------------|----------------|
| **Emoji → Text** | 真不错👍👍👍 | 真不错，推荐购买 |
| **Contraction Expansion** | doesnt, its, wasnt | doesn't, it's, wasn't |
| **Colloquial → Formal** | 这玩意儿真不赖 | 这个产品很好 |
| **Typo Correction** | 质亮很好 | 质量很好 |
| **Mixed Language** | 这个phone不错 | 这个手机不错 |
| **Grammar Fix** | Either is too loose | Either they're too loose |
| **Repeat Normalization** | 好好好好好 | 很好 |
| **Punctuation Fix** | !! , ... | ! , . |

---

## Workflow

### Step 1: Check Input Data

```bash
# Expected input format
INPUT_FILE="reviews.jsonl"  # One review per line

# Check file exists
if [ ! -f "$INPUT_FILE" ]; then
    echo "Error: Input file not found: $INPUT_FILE"
    exit 1
fi

# Count records
wc -l "$INPUT_FILE"
```

**Input Format**:
```json
{"review_id": "123", "text": "原始评论内容", "title": "标题", "rating": 5}
```

### Step 2: Run Semantic Cleaning

Use the provided Python script or LLM API to clean text:

```python
from semantic_cleaner import SemanticCleaner

cleaner = SemanticCleaner(language="zh")  # or "en"
cleaned = cleaner.clean(text)
```

**Cleaning Rules**:
1. Preserve original sentiment
2. Maintain aspect information (product, logistics, service)
3. Keep negation words (not, no, never)
4. Normalize but don't over-sanitize

### Step 3: Output Format

**Standard Output Structure** (with sentiment annotation):
```json
{
  "review_id": "review_6210",
  "text": "Similar consistency to NOW, different flavor...",
  "title": "Hydrating skin",
  "rating": 4,
  "cleaned_text": "Similar consistency to NOW, different flavor. Main use is...",
  "soft_labels": {
    "sentiment": {
      "negative": 0.05,
      "neutral": 0.15,
      "positive": 0.80
    },
    "confidence": 0.85,
    "entropy": 0.8841837197791889
  },
  "hard_label": "positive",
  "reasoning": "评论整体表达积极情感。用户分享了具体使用场景...",
  "cleaning_log": [
    {"type": "contraction_expansion", "from": "it's", "to": "it is"},
    {"type": "punctuation_normalization", "from": "...", "to": "."}
  ],
  "metadata": {
    "input_tokens": 257,
    "output_tokens": 140,
    "cost_yuan": 0.0036,
    "annotated_at": "2026-03-06T13:43:27Z"
  }
}
```

**Field Requirements**:

| Field | Type | Description |
|-------|------|-------------|
| `review_id` | string | Unique identifier |
| `text` | string | Original review text |
| `title` | string | Review title |
| `rating` | int | Star rating (1-5) |
| `cleaned_text` | string | Semantically cleaned text |
| `soft_labels.sentiment` | object | Probability distribution (sum=1) |
| `soft_labels.confidence` | float | Annotation confidence (0-1) |
| `soft_labels.entropy` | float | Uncertainty measure |
| `hard_label` | string | Dominant sentiment |
| `reasoning` | string | Chinese explanation of sentiment analysis |
| `cleaning_log` | array | List of cleaning operations applied |
| `metadata` | object | Token count, cost, timestamp |

---

## Language-Specific Guidelines

### Chinese Reviews

**Focus Areas**:
- 表情符号 → 情感文字
- 口语化表达 → 书面语
- 错别字纠正
- 中英文混杂处理

**Examples**:
```
Input:  这手机真不错👍👍👍，就是快递有点慢！！！
Output: 这手机真不错，推荐购买。就是快递有点慢。

Input:  质量太差了，退货！！！再也不买了[生气]
Output: 质量太差了，退货，再也不买了。

Input:  这玩意儿真不赖，性价比杠杠的
Output: 这个产品很好，性价比很高。
```

### English Reviews

**Focus Areas**:
- Contraction expansion (doesn't → does not, if needed)
- Grammar correction
- Colloquial → formal
- Punctuation normalization

**Examples**:
```
Input:  This doesnt do a thing to my nails, its doesnt file them at all!!!
Output: This doesn't do a thing to my nails; it doesn't file them at all.

Input:  The hair was nice quality and it was fairly quick... I am on oxygen...
Output: The hair was of nice quality and it was fairly quick. I am on oxygen...
```

---

## Quality Standards

### Sentiment Annotation Guidelines

**Soft Labels Distribution Rules**:
1. Probabilities must sum to 1.0: `negative + neutral + positive = 1.0`
2. Confidence should reflect certainty:
   - Clear sentiment: 0.85-0.95
   - Mixed sentiment: 0.60-0.80
   - Ambiguous: 0.50-0.60
3. Entropy formula: `-sum(p * log2(p))` for p > 0

**Rating-Based Baseline** (adjust based on text content):

| Rating | negative | neutral | positive | Typical Confidence |
|--------|----------|---------|----------|-------------------|
| 5★ | 0.05 | 0.10 | 0.85 | 0.90-0.95 |
| 4★ | 0.10 | 0.20 | 0.70 | 0.80-0.90 |
| 3★ | 0.25 | 0.50 | 0.25 | 0.60-0.75 |
| 2★ | 0.65 | 0.25 | 0.10 | 0.75-0.85 |
| 1★ | 0.85 | 0.10 | 0.05 | 0.90-0.95 |

**Reasoning Requirements** (Chinese):
- 50-150 characters
- Explain key sentiment indicators
- Mention any negation or转折 words
- Note aspect-specific sentiments if present

### Cost Estimation

| Component | Tokens | Cost (per 1K items) |
|-----------|--------|---------------------|
| Input (text + prompt) | ~250 | ~¥2.50 |
| Output (cleaning + labels + reasoning) | ~400 | ~¥4.00 |
| **Total** | **~650** | **~¥6.50** |

*Based on GPT-4 pricing: $0.03/1K input, $0.06/1K output (~¥0.22/¥0.43 per 1K tokens)*

---

## Batch Processing

### Option 1: Rule-based Processing (Fast, No API Cost)

Use the provided Python script for quick cleaning and annotation:

```bash
python scripts/semantic_cleaner_full.py \
    input_reviews.jsonl \
    output_annotated.jsonl \
    en
```

### Option 2: LLM-based Processing (Higher Quality)

For production-quality annotations, use GPT-4/Claude API:

```python
import openai
import json

def annotate_with_llm(review_data):
    prompt = f"""
Clean and annotate the following e-commerce review.

Review ID: {review_data['review_id']}
Title: {review_data['title']}
Text: {review_data['text']}
Rating: {review_data['rating']} stars

Tasks:
1. Clean the text (fix grammar, expand contractions, normalize punctuation)
2. Generate soft_labels with sentiment probabilities (negative, neutral, positive)
3. Determine hard_label
4. Write reasoning in Chinese (50-150 chars)

Output JSON format:
{{
    "cleaned_text": "...",
    "soft_labels": {{
        "sentiment": {{"negative": 0.X, "neutral": 0.X, "positive": 0.X}},
        "confidence": 0.X,
        "entropy": 0.X
    }},
    "hard_label": "positive|neutral|negative",
    "reasoning": "..."
}}
"""
    
    response = openai.ChatCompletion.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": "You are a semantic text cleaner and sentiment annotator for e-commerce reviews."},
            {"role": "user", "content": prompt}
        ]
    )
    
    return json.loads(response.choices[0].message.content)
```

### Cost Estimation for LLM Processing

| Batch Size | Estimated Cost (RMB) | Time |
|------------|---------------------|------|
| 100 samples | ¥6-8 | 2-3 minutes |
| 1,000 samples | ¥60-80 | 20-30 minutes |
| 5,000 samples | ¥300-400 | 1.5-2 hours |

*Based on GPT-4 pricing and average 650 tokens per sample*

---

## Integration with Pipeline

After cleaning, verify:

1. **Sentiment Preservation**: Cleaned text should have same sentiment as original
2. **Aspect Preservation**: Product aspects mentioned should remain
3. **Length Reasonable**: Not too short (lost info) or too long (added fluff)
4. **Grammar Correct**: No obvious grammar errors introduced

---

## Output Location

```
$WORKSPACE/cleaned/
├── semantic_cleaned.jsonl           # Main output with full annotations
├── cleaning_report.json             # Statistics and quality metrics
├── failed_cases.jsonl               # Records that couldn't be processed
└── samples/
    ├── positive_samples.jsonl       # Examples of positive annotations
    ├── negative_samples.jsonl       # Examples of negative annotations
    └── neutral_samples.jsonl        # Examples of neutral annotations
```

### Report Structure (cleaning_report.json)

```json
{
  "total_processed": 5000,
  "successful": 4985,
  "failed": 15,
  "sentiment_distribution": {
    "positive": 2850,
    "neutral": 720,
    "negative": 1430
  },
  "average_confidence": 0.82,
  "average_entropy": 0.65,
  "total_cost_yuan": 32.50,
  "processing_time_seconds": 3600
}
```

---

## Integration with Pipeline

This skill produces output for:
- **Layer 2 (ML Cleaning)**: Input for traditional ML models
- **Sentiment Analyzer**: Clean text for sentiment prediction

Next steps after cleaning:
1. Run `/sentiment-analysis` for soft label generation
2. Or use cleaned data for model fine-tuning

---

## References

- `references/cleaning_examples.md` - Detailed before/after examples
- `references/annotation_guidelines.md` - Annotation standards
- `scripts/semantic_cleaner.py` - Implementation script
