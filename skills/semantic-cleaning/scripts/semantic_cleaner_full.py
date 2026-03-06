#!/usr/bin/env python3
"""
Semantic Text Cleaner with Full Annotation
Layer 1: Semantic Cleaning + Sentiment Annotation for e-commerce reviews
Output format includes: cleaned_text, soft_labels, hard_label, reasoning, metadata
"""

import re
import json
import math
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
from datetime import datetime
import string


@dataclass
class SentimentAnnotation:
    """情感标注结果"""
    sentiment: Dict[str, float]  # {negative, neutral, positive}
    confidence: float
    entropy: float
    hard_label: str
    reasoning: str


@dataclass
class CleaningResult:
    """完整清洗和标注结果"""
    review_id: str
    original_text: str
    title: str
    rating: int
    cleaned_text: str
    soft_labels: Dict
    hard_label: str
    reasoning: str
    cleaning_log: List[Dict]
    metadata: Dict


class SemanticCleanerWithAnnotation:
    """带完整标注的语义清洗器"""
    
    def __init__(self, language: str = "zh"):
        self.language = language
        
        # 英文缩写映射
        self.contractions = {
            "doesnt": "doesn't",
            "dont": "don't",
            "wont": "won't",
            "cant": "can't",
            "isnt": "isn't",
            "wasnt": "wasn't",
            "werent": "weren't",
            "havent": "haven't",
            "hasnt": "hasn't",
            "hadnt": "hadn't",
            "wouldnt": "wouldn't",
            "couldnt": "couldn't",
            "shouldnt": "shouldn't",
            "im": "I'm",
            "youre": "you're",
            "theyre": "they're",
            "thats": "that's",
            "theres": "there's",
            "whats": "what's",
        }
    
    def process(self, review_id: str, text: str, title: str, rating: int, 
                input_tokens: int = 0, output_tokens: int = 0) -> CleaningResult:
        """
        处理单条评论：清洗 + 标注
        
        Args:
            review_id: 评论ID
            text: 评论正文
            title: 评论标题
            rating: 评分(1-5)
            input_tokens: 输入token数（用于成本计算）
            output_tokens: 输出token数（用于成本计算）
        
        Returns:
            CleaningResult: 完整结果
        """
        original = f"{title} {text}".strip() if title else text
        
        # Step 1: 语义清洗
        cleaned, cleaning_log = self._clean(original, rating)
        
        # Step 2: 情感标注（基于rating和文本内容）
        annotation = self._annotate_sentiment(cleaned, rating)
        
        # Step 3: 元数据
        cost_yuan = self._estimate_cost(input_tokens, output_tokens)
        metadata = {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_yuan": round(cost_yuan, 4),
            "annotated_at": datetime.utcnow().isoformat() + "Z"
        }
        
        return CleaningResult(
            review_id=review_id,
            original_text=original,
            title=title,
            rating=rating,
            cleaned_text=cleaned,
            soft_labels={
                "sentiment": annotation.sentiment,
                "confidence": annotation.confidence,
                "entropy": annotation.entropy
            },
            hard_label=annotation.hard_label,
            reasoning=annotation.reasoning,
            cleaning_log=cleaning_log,
            metadata=metadata
        )
    
    def _clean(self, text: str, rating: int) -> Tuple[str, List[Dict]]:
        """执行语义清洗"""
        changes = []
        cleaned = text
        
        if self.language == "zh":
            cleaned, chg = self._clean_chinese(cleaned)
            changes.extend(chg)
        else:
            cleaned, chg = self._clean_english(cleaned)
            changes.extend(chg)
        
        # 通用清洗
        cleaned, chg = self._clean_common(cleaned)
        changes.extend(chg)
        
        return cleaned, changes
    
    def _clean_chinese(self, text: str) -> Tuple[str, List[Dict]]:
        """中文特有清洗"""
        changes = []
        
        # 表情符号 → 文字
        emoji_map = {
            "👍": "，推荐",
            "👎": "，不推荐",
            "😊": "，满意",
            "😡": "，非常生气",
            "😠": "，生气",
            "❤️": "，喜欢",
            "💔": "，失望",
        }
        
        for emoji, replacement in emoji_map.items():
            if emoji in text:
                text = text.replace(emoji, replacement)
                changes.append({
                    "type": "emoji_to_text",
                    "from": emoji,
                    "to": replacement
                })
        
        # 口语化 → 书面语
        colloquial_map = {
            "这玩意儿": "这个产品",
            "这东西": "这个商品",
            "真不赖": "很好",
            "杠杠的": "很好",
            "贼好": "很好",
            "贼差": "很差",
            "贼慢": "很慢",
            "贼快": "很快",
            "踩雷": "购买体验不好",
            "种草": "推荐",
            "拔草": "不再推荐",
        }
        
        for colloquial, formal in colloquial_map.items():
            if colloquial in text:
                text = text.replace(colloquial, formal)
                changes.append({
                    "type": "colloquial_to_formal",
                    "from": colloquial,
                    "to": formal
                })
        
        # 常见错别字
        typo_map = {
            "质亮": "质量",
            "物留": "物流",
            "客肤": "客服",
            "快悌": "快递",
        }
        
        for typo, correct in typo_map.items():
            if typo in text:
                text = text.replace(typo, correct)
                changes.append({
                    "type": "typo_correction",
                    "from": typo,
                    "to": correct
                })
        
        return text, changes
    
    def _clean_english(self, text: str) -> Tuple[str, List[Dict]]:
        """英文特有清洗"""
        changes = []
        
        # 缩写展开
        words = text.split()
        new_words = []
        for word in words:
            clean_word = word.lower().strip(string.punctuation)
            if clean_word in self.contractions:
                prefix_punct = ""
                suffix_punct = ""
                for char in word:
                    if char in string.punctuation:
                        prefix_punct += char
                    else:
                        break
                for char in reversed(word):
                    if char in string.punctuation:
                        suffix_punct = char + suffix_punct
                    else:
                        break
                
                expanded = self.contractions[clean_word]
                new_word = prefix_punct + expanded + suffix_punct
                new_words.append(new_word)
                changes.append({
                    "type": "contraction_expansion",
                    "from": word,
                    "to": new_word
                })
            else:
                new_words.append(word)
        
        text = " ".join(new_words)
        
        # 常见语法修正
        grammar_fixes = [
            (r"\bEither is\b", "Either they're", "grammar_fix"),
            (r"\bNeither is\b", "Neither they're", "grammar_fix"),
            (r"\bits doesnt\b", "it doesn't", "grammar_fix"),
            (r"\b5 year old\b", "5-year-old", "grammar_fix"),
        ]
        
        for pattern, replacement, fix_type in grammar_fixes:
            if re.search(pattern, text, re.IGNORECASE):
                text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
                changes.append({
                    "type": fix_type,
                    "from": pattern,
                    "to": replacement
                })
        
        return text, changes
    
    def _clean_common(self, text: str) -> Tuple[str, List[Dict]]:
        """通用清洗"""
        changes = []
        original = text
        
        # 重复标点规范化
        text = re.sub(r'!{2,}', '!', text)
        text = re.sub(r'\?{2,}', '?', text)
        text = re.sub(r'\.{3,}', '...', text)
        text = re.sub(r',{2,}', ',', text)
        
        if text != original:
            changes.append({
                "type": "punctuation_normalization",
                "from": "multiple punctuation",
                "to": "normalized"
            })
        
        # 多余空格
        text = re.sub(r'\s+', ' ', text).strip()
        
        # 重复字符（中文）
        if self.language == "zh":
            text = re.sub(r'(.)\1{3,}', r'\1', text)
        
        return text, changes
    
    def _annotate_sentiment(self, text: str, rating: int) -> SentimentAnnotation:
        """
        基于rating和文本内容生成情感标注
        
        规则-based标注（实际应用中可替换为LLM调用）
        """
        # 基础分布
        base_distribution = self._get_base_distribution(rating)
        
        # 关键词调整
        negative_words = ['not', 'never', 'worst', 'useless', 'disappointed', 
                         'awkward', 'doesnt work', 'broke', 'terrible', 'bad',
                         'difficult', 'only', 'clogs', 'unnatural']
        positive_words = ['love', 'best', 'great', 'excellent', 'amazing', 
                         'perfect', 'good', 'nice', 'like', 'recommend',
                         'fast', 'stellar', 'superb', 'appreciated']
        
        text_lower = text.lower()
        
        neg_count = sum(1 for w in negative_words if w in text_lower)
        pos_count = sum(1 for w in positive_words if w in text_lower)
        
        sentiment = base_distribution.copy()
        
        # 根据关键词调整
        if neg_count > pos_count + 1:
            sentiment["negative"] += 0.15
            sentiment["positive"] -= 0.10
            sentiment["neutral"] -= 0.05
        elif pos_count > neg_count + 1:
            sentiment["positive"] += 0.15
            sentiment["negative"] -= 0.10
            sentiment["neutral"] -= 0.05
        
        # 归一化
        total = sum(sentiment.values())
        sentiment = {k: round(v/total, 2) for k, v in sentiment.items()}
        
        # 硬标签
        hard_label = max(sentiment, key=sentiment.get)
        
        # 置信度
        confidence = sentiment[hard_label]
        
        # 熵
        entropy = self._calculate_entropy(sentiment)
        
        # 推理说明（中文）
        reasoning = self._generate_reasoning(text, sentiment, rating, 
                                            pos_count, neg_count)
        
        return SentimentAnnotation(
            sentiment=sentiment,
            confidence=round(confidence, 2),
            entropy=round(entropy, 2),
            hard_label=hard_label,
            reasoning=reasoning
        )
    
    def _get_base_distribution(self, rating: int) -> Dict[str, float]:
        """基于rating获取基础情感分布"""
        distributions = {
            5: {"negative": 0.05, "neutral": 0.10, "positive": 0.85},
            4: {"negative": 0.10, "neutral": 0.20, "positive": 0.70},
            3: {"negative": 0.25, "neutral": 0.50, "positive": 0.25},
            2: {"negative": 0.65, "neutral": 0.25, "positive": 0.10},
            1: {"negative": 0.85, "neutral": 0.10, "positive": 0.05},
        }
        return distributions.get(rating, {"negative": 0.33, "neutral": 0.34, "positive": 0.33})
    
    def _calculate_entropy(self, distribution: Dict[str, float]) -> float:
        """计算熵"""
        entropy = 0
        for p in distribution.values():
            if p > 0:
                entropy -= p * math.log2(p)
        return entropy
    
    def _generate_reasoning(self, text: str, sentiment: Dict, rating: int,
                           pos_count: int, neg_count: int) -> str:
        """生成中文推理说明（简化版）"""
        hard_label = max(sentiment, key=sentiment.get)
        
        if self.language == "zh":
            if hard_label == "positive":
                return f"评论整体表达积极情感。评分{rating}星，文本中出现{pos_count}个积极词汇，情感倾向明确为正面。"
            elif hard_label == "negative":
                return f"评论整体表达消极情感。评分{rating}星，文本中出现{neg_count}个消极词汇，情感倾向明确为负面。"
            else:
                return f"评论情感中性或混合。评分{rating}星，积极词汇{pos_count}个，消极词汇{neg_count}个，情感倾向不明显。"
        else:
            # 英文评论，中文推理
            aspects = []
            if "delivery" in text.lower() or "shipping" in text.lower():
                aspects.append("物流")
            if "quality" in text.lower() or "product" in text.lower():
                aspects.append("产品质量")
            if "service" in text.lower():
                aspects.append("客服")
            
            aspect_str = "、".join(aspects) if aspects else "整体"
            
            if hard_label == "positive":
                return f"评论整体表达积极情感。{aspect_str}评价正面，用户满意度高，无负面反馈。"
            elif hard_label == "negative":
                return f"评论整体表达消极情感。{aspect_str}评价负面，用户明确表达不满。"
            else:
                return f"评论情感中性或混合。{aspect_str}评价存在正负两面，用户态度摇摆。"
    
    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """估算成本（人民币）"""
        # GPT-4 近似价格: $0.03/1K input, $0.06/1K output
        # 汇率: 1 USD ≈ 7.2 CNY
        input_cost = (input_tokens / 1000) * 0.03 * 7.2
        output_cost = (output_tokens / 1000) * 0.06 * 7.2
        return input_cost + output_cost


def process_file(input_file: str, output_file: str, language: str = "en"):
    """处理整个文件"""
    cleaner = SemanticCleanerWithAnnotation(language=language)
    
    results = []
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data = json.loads(line.strip())
                
                result = cleaner.process(
                    review_id=data.get("review_id", ""),
                    text=data.get("text", "") or data.get("review", ""),
                    title=data.get("title", ""),
                    rating=data.get("rating", 3),
                    input_tokens=data.get("metadata", {}).get("input_tokens", 250),
                    output_tokens=data.get("metadata", {}).get("output_tokens", 400)
                )
                
                results.append(asdict(result))
                
            except Exception as e:
                print(f"Error processing line: {e}")
                continue
    
    # 保存结果
    with open(output_file, 'w', encoding='utf-8') as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    
    print(f"Processed {len(results)} reviews")
    print(f"Output saved to: {output_file}")
    
    # 统计
    total_cost = sum(r["metadata"]["cost_yuan"] for r in results)
    print(f"Total estimated cost: ¥{total_cost:.2f}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python semantic_cleaner_full.py <input_file> <output_file> [language]")
        print("Example: python semantic_cleaner_full.py reviews.jsonl annotated.jsonl en")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2]
    language = sys.argv[3] if len(sys.argv) > 3 else "en"
    
    process_file(input_file, output_file, language)
