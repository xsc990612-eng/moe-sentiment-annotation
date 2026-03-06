# Annotation Guidelines for Semantic Cleaning

## Purpose

This document defines the annotation standards for semantic text cleaning of e-commerce reviews.

## Principles

1. **Preserve Meaning**: Never change the semantic meaning of the review
2. **Preserve Sentiment**: Positive reviews stay positive, negative stay negative
3. **Preserve Aspects**: Product features mentioned (quality, logistics, service) must remain
4. **Normalize Form**: Convert informal expressions to standard written form

## Annotation Categories

### 1. emoji_to_text

**When to use**: Review contains emoji characters

**Rules**:
- Convert emoji to equivalent text description
- Match emoji sentiment to text sentiment
- Multiple same emojis can be consolidated

**Examples**:
| Emoji | Context | Conversion |
|-------|---------|------------|
| 👍 | 不错👍 | 不错，推荐 |
| 👍👍👍 | 很好👍👍👍 | 很好，强烈推荐 |
| 😡 | 太差了😡 | 太差了，非常生气 |
| ❤️ | 喜欢❤️ | 很喜欢 |
| ⭐ | 五星⭐ | （删除或保留，视情况而定）|

**Not to convert**:
- Stars used as actual ratings (e.g., "5⭐")

---

### 2. contraction_expansion

**When to use**: English contractions in informal writing

**Rules**:
- Expand contractions for clarity
- Be careful with ambiguous cases (its vs it's)
- Keep possessive "its" unchanged

**Examples**:
| Original | Expanded | Notes |
|----------|----------|-------|
| doesnt | doesn't | Always expand |
| dont | don't | Always expand |
| its nice | it's nice | Contraction |
| its color | its color | Possessive, keep |
| youre | you're | Always expand |
| theyre | they're | Always expand |

**Ambiguous cases**:
- "were" → could be "we're" or past tense "were"
- Check context: "we were happy" vs "were going"

---

### 3. colloquial_to_formal

**When to use**: Slang or informal expressions

**Rules**:
- Convert to standard written Chinese/English
- Preserve emotional intensity
- Keep regional dialects if they don't affect understanding

**Chinese Examples**:
| Colloquial | Formal | Intensity |
|------------|--------|-----------|
| 这玩意儿 | 这个产品 | Neutral |
| 真不赖 | 很好 | Positive |
| 杠杠的 | 很好/非常高 | Strong positive |
| 贼好 | 很好 | Strong positive |
| 贼差 | 很差 | Strong negative |
| 踩雷 | 购买体验不好 | Negative |
| 种草 | 推荐 | Positive |
| 拔草 | 不再购买/不推荐 | Negative |

**English Examples**:
| Colloquial | Formal |
|------------|--------|
| kinda good | somewhat good |
| pretty bad | quite bad |
| super nice | very nice |
| total crap | completely bad |

---

### 4. typo_correction

**When to use**: Clear spelling errors

**Rules**:
- Only fix obvious typos
- Don't "correct" brand names or proper nouns
- Don't change intentional stylization

**Chinese Examples**:
| Typo | Correct |
|------|---------|
| 质亮 | 质量 |
| 物留 | 物流 |
| 客肤 | 客服 |
| 快悌 | 快递 |

**English Examples**:
| Typo | Correct |
|------|---------|
| recieve | receive |
| seperate | separate |
| teh | the |

**Don't correct**:
- Brand names: "iPhone", "TikTok"
- Internet slang that's commonly accepted: "LOL", "OMG"
- Intentional misspellings for emphasis: "sooooo good"

---

### 5. grammar_fix

**When to use**: Grammatical errors that impede understanding

**Rules**:
- Fix obvious grammatical errors
- Don't over-correct dialect variations
- Preserve author's voice when possible

**Examples**:
| Original | Fixed | Issue |
|----------|-------|-------|
| Either is too loose | Either they're too loose | Subject-verb agreement |
| Its a nice product | It's a nice product | Contraction vs possessive |
| The hair was nice quality | The hair was of nice quality | Missing preposition |
| 5 year old | 5-year-old | Compound modifier |

---

### 6. punctuation_normalization

**When to use**: Excessive or irregular punctuation

**Rules**:
- Normalize repeated punctuation
- Keep ellipsis (...) if it indicates trailing thought
- Standardize spacing around punctuation

**Examples**:
| Original | Normalized |
|----------|------------|
| !!! | ! |
| ..... | ... |
| ?? | ? |
| ,,, | , |
| word . | word. |

---

### 7. repeat_normalization

**When to use**: Excessive character repetition

**Rules**:
- Reduce repeated characters to normal level
- Keep emphasis but normalize extreme cases

**Chinese Examples**:
| Original | Normalized |
|----------|------------|
| 好好好好好 | 很好 |
| 太太太太差 | 太差了 |

**English Examples**:
| Original | Normalized |
|----------|------------|
| sooooo good | so good |
| very very very nice | very nice |

---

### 8. mixed_language

**When to use**: Code-switching between languages

**Rules**:
- Convert foreign words to target language when appropriate
- Keep proper nouns and brand names
- Don't translate technical terms unnecessarily

**Chinese Examples**:
| Original | Cleaned | Notes |
|----------|---------|-------|
| 这个phone不错 | 这个手机不错 | Common term |
| 质量very good | 质量很好 | Simple term |
| 用iPhone拍的 | 用iPhone拍的 | Brand name, keep |

**English Examples**:
| Original | Cleaned |
|----------|---------|
| The wulong tea is good | The oolong tea is good | Standard transliteration |
| It's very 好吃 | It's very delicious | Translate if clear |

---

## Quality Checklist

Before submitting cleaned text, verify:

- [ ] Sentiment unchanged (positive stays positive, etc.)
- [ ] Product aspects preserved
- [ ] Negation words preserved (not, no, never)
- [ ] No new errors introduced
- [ ] Length reasonable (not too short or too long)
- [ ] Original meaning fully preserved

## Common Mistakes to Avoid

1. **Over-cleaning**: Don't remove all personality from text
2. **Sentiment flip**: Be careful not to change "not bad" to "bad"
3. **Aspect loss**: Don't remove specific product mentions
4. **Over-formalizing**: "Great product" doesn't need to become "This product is of high quality"
5. **Context blindness**: Some "errors" are intentional for emphasis
