# Semantic Cleaning Skill

A complete skill for semantic text cleaning and sentiment annotation of e-commerce reviews.

## Features

- **Semantic Cleaning**: Convert emojis to text, expand contractions, fix grammar
- **Sentiment Annotation**: Generate soft labels with confidence scores
- **Chinese Reasoning**: Detailed explanation of sentiment analysis in Chinese
- **Cost Tracking**: Automatic cost calculation and reporting
- **Batch Processing**: Support for processing thousands of reviews efficiently

## Quick Start

### 1. Rule-based Processing (Fast, Free)

```bash
python scripts/semantic_cleaner_full.py \
    input_reviews.jsonl \
    output_annotated.jsonl \
    en
```

### 2. LLM-based Processing (High Quality)

```bash
export OPENAI_API_KEY="your-api-key"

python scripts/batch_annotate.py \
    input_reviews.jsonl \
    output_annotated.jsonl \
    gpt-4
```

## Output Format

```json
{
  "review_id": "review_6210",
  "original_text": "Original review text...",
  "cleaned_text": "Cleaned review text...",
  "rating": 4,
  "soft_labels": {
    "sentiment": {
      "negative": 0.05,
      "neutral": 0.15,
      "positive": 0.80
    },
    "confidence": 0.85,
    "entropy": 0.88
  },
  "hard_label": "positive",
  "reasoning": "评论整体表达积极情感...",
  "cleaning_log": [...],
  "metadata": {
    "input_tokens": 257,
    "output_tokens": 140,
    "cost_yuan": 0.0036,
    "annotated_at": "2026-03-06T13:43:27Z"
  }
}
```

## File Structure

```
semantic-cleaning/
├── SKILL.md                           # Main skill documentation
├── README.md                          # This file
├── scripts/
│   ├── semantic_cleaner.py            # Basic cleaning only
│   ├── semantic_cleaner_full.py       # Cleaning + annotation
│   └── batch_annotate.py              # LLM-based batch processing
└── references/
    ├── cleaning_examples.md           # Annotated examples
    └── annotation_guidelines.md       # Detailed guidelines
```

## Cost Estimation

| Method | Speed | Cost per 1K samples | Quality |
|--------|-------|---------------------|---------|
| Rule-based | Fast | Free | Good |
| GPT-4 | Medium | ¥6-8 | Excellent |
| Claude 3 | Medium | ¥6-10 | Excellent |

## Input Format

```json
{
  "review_id": "unique_id",
  "text": "Review content...",
  "title": "Review title...",
  "rating": 5,
  "verified_purchase": true
}
```

## Requirements

```bash
pip install openai
```

For rule-based processing only:
```bash
# No external dependencies needed
```

## License

MIT
