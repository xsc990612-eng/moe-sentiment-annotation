#!/usr/bin/env python3
"""
Parse and re-annotate Amazon review data from OpenAI chat format
Input: amazon_5k_instruction_sentiment.jsonl
Output: annotated with full format
"""

import json
import re
import math
import sys
from datetime import datetime


class ReviewParser:
    """Parse OpenAI chat format to structured data"""
    
    @staticmethod
    def parse_chat_format(line: str) -> dict:
        """解析 chat format 数据"""
        try:
            data = json.loads(line)
            messages = data.get("messages", [])
            label = data.get("label", {})
            
            # 提取 user message
            user_msg = None
            for msg in messages:
                if msg.get("role") == "user":
                    user_msg = msg.get("content", "")
                    break
            
            if not user_msg:
                return None
            
            # 解析 title 和 review
            title = ""
            review = ""
            
            # 尝试从 user content 中提取
            if "Title:" in user_msg and "Review:" in user_msg:
                # 格式: Title: ... Review: ...
                parts = user_msg.split("Review:")
                if len(parts) >= 2:
                    title_part = parts[0].split("Title:")
                    if len(title_part) > 1:
                        title = title_part[1].strip()
                    review = parts[1].strip()
            else:
                review = user_msg.strip()
            
            # 从 label 或 assistant message 获取 rating
            rating = 3
            existing_sentiment = None
            existing_confidence = None
            
            if isinstance(label, dict):
                rating = label.get("rating", 3)
                existing_sentiment = label.get("sentiment", "neutral")
                existing_confidence = label.get("confidence", 0.6)
            
            return {
                "title": title,
                "review": review,
                "rating": rating,
                "existing_sentiment": existing_sentiment,
                "existing_confidence": existing_confidence
            }
            
        except Exception as e:
            print(f"Parse error: {e}")
            return None


class SemanticCleanerEN:
    """英文语义清洗器"""
    
    def __init__(self):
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
            "its": "it's",  # 注意：可能误改 possessive，但多数情况是 it is
        }
    
    def clean(self, text: str) -> tuple:
        """返回 (cleaned_text, cleaning_log)"""
        changes = []
        cleaned = text
        
        # 1. 去除 HTML entities
        import html
        cleaned = html.unescape(cleaned)
        
        # 2. 去除 ASIN 标记
        asin_pattern = r'\[\[ASIN:[^\]]+\]\]'
        if re.search(asin_pattern, cleaned):
            cleaned = re.sub(asin_pattern, '', cleaned)
            changes.append({"type": "remove_asin", "from": "[[ASIN:...]]", "to": ""})
        
        # 3. 展开缩写
        words = cleaned.split()
        new_words = []
        for word in words:
            clean_word = word.lower().strip(".,!?;:'\"-")
            if clean_word in self.contractions and "'" not in word:
                expanded = self.contractions[clean_word]
                new_words.append(expanded)
                changes.append({"type": "contraction", "from": word, "to": expanded})
            else:
                new_words.append(word)
        cleaned = " ".join(new_words)
        
        # 4. 标点规范化
        original = cleaned
        cleaned = re.sub(r'!{2,}', '!', cleaned)
        cleaned = re.sub(r'\?{2,}', '?', cleaned)
        cleaned = re.sub(r'\.{4,}', '...', cleaned)
        cleaned = re.sub(r',{2,}', ',', cleaned)
        if cleaned != original:
            changes.append({"type": "punctuation", "from": "repeated", "to": "normalized"})
        
        # 5. 多余空格
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        
        return cleaned, changes


class SentimentAnnotator:
    """情感标注器"""
    
    def annotate(self, text: str, title: str, rating: int) -> dict:
        """生成完整标注"""
        
        # 基础分布
        base_dist = self._get_base_distribution(rating)
        
        # 关键词分析
        full_text = (title + " " + text).lower()
        
        negative_words = [
            'not', 'never', 'worst', 'useless', 'disappointed', 'awkward',
            'doesnt work', 'broke', 'terrible', 'bad', 'difficult', 'only',
            'clogs', 'unnatural', 'waste', 'return', 'refund', 'cheap',
            'flimsy', 'garbage', 'junk', 'hate', 'dislike', 'problem',
            'issue', 'defect', 'damage', 'broken', 'not worth'
        ]
        
        positive_words = [
            'love', 'best', 'great', 'excellent', 'amazing', 'perfect',
            'good', 'nice', 'like', 'recommend', 'fast', 'stellar',
            'superb', 'appreciated', 'awesome', 'wonderful', 'fantastic',
            'happy', 'satisfied', 'quality', 'worth', 'easy'
        ]
        
        neg_count = sum(1 for w in negative_words if w in full_text)
        pos_count = sum(1 for w in positive_words if w in full_text)
        
        # 调整分布
        sentiment = base_dist.copy()
        
        if neg_count > pos_count + 1:
            sentiment["negative"] += 0.15
            sentiment["positive"] -= 0.15
        elif pos_count > neg_count + 1:
            sentiment["positive"] += 0.15
            sentiment["negative"] -= 0.15
        
        # 归一化
        total = sum(sentiment.values())
        sentiment = {k: round(v/total, 2) for k, v in sentiment.items()}
        
        # 硬标签
        hard_label = max(sentiment, key=sentiment.get)
        confidence = sentiment[hard_label]
        
        # 熵
        entropy = self._calc_entropy(sentiment)
        
        # 推理
        reasoning = self._generate_reasoning(full_text, sentiment, rating, 
                                              pos_count, neg_count)
        
        return {
            "sentiment": sentiment,
            "confidence": round(confidence, 2),
            "entropy": round(entropy, 2),
            "hard_label": hard_label,
            "reasoning": reasoning
        }
    
    def _get_base_distribution(self, rating: int) -> dict:
        """基于rating的基础分布"""
        dist_map = {
            5: {"negative": 0.05, "neutral": 0.10, "positive": 0.85},
            4: {"negative": 0.10, "neutral": 0.20, "positive": 0.70},
            3: {"negative": 0.25, "neutral": 0.50, "positive": 0.25},
            2: {"negative": 0.65, "neutral": 0.25, "positive": 0.10},
            1: {"negative": 0.85, "neutral": 0.10, "positive": 0.05},
        }
        return dist_map.get(rating, {"negative": 0.33, "neutral": 0.34, "positive": 0.33})
    
    def _calc_entropy(self, dist: dict) -> float:
        """计算熵"""
        entropy = 0
        for p in dist.values():
            if p > 0:
                entropy -= p * math.log2(p)
        return entropy
    
    def _generate_reasoning(self, text: str, sentiment: dict, rating: int,
                           pos_count: int, neg_count: int) -> str:
        """生成中文推理"""
        hard_label = max(sentiment, key=sentiment.get)
        
        # 提取关键方面
        aspects = []
        if any(w in text for w in ['delivery', 'shipping', 'arrived', 'package']):
            aspects.append("物流")
        if any(w in text for w in ['quality', 'product', 'item', 'works']):
            aspects.append("产品质量")
        if any(w in text for w in ['service', 'support', 'customer']):
            aspects.append("客服")
        
        aspect_str = "、".join(aspects) if aspects else "整体"
        
        if hard_label == "positive":
            if pos_count > 2:
                return f"评论整体表达积极情感。{aspect_str}评价正面，出现{pos_count}个积极词汇，用户满意度高。"
            else:
                return f"评论整体表达积极情感。{aspect_str}评价较好，无明显负面反馈。"
        elif hard_label == "negative":
            if neg_count > 2:
                return f"评论整体表达消极情感。{aspect_str}评价负面，出现{neg_count}个消极词汇，用户明确表达不满。"
            else:
                return f"评论整体表达消极情感。{aspect_str}评价不佳，存在负面反馈。"
        else:
            return f"评论情感中性或混合。{aspect_str}评价存在正负两面，积极词汇{pos_count}个，消极词汇{neg_count}个。"


def process_file(input_file: str, output_file: str):
    """处理整个文件"""
    parser = ReviewParser()
    cleaner = SemanticCleanerEN()
    annotator = SentimentAnnotator()
    
    results = []
    total_cost = 0
    
    with open(input_file, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            
            # 解析
            parsed = parser.parse_chat_format(line)
            if not parsed:
                continue
            
            # 清洗
            full_text = f"{parsed['title']} {parsed['review']}".strip()
            cleaned, cleaning_log = cleaner.clean(full_text)
            
            # 标注
            annotation = annotator.annotate(
                parsed['review'], 
                parsed['title'], 
                parsed['rating']
            )
            
            # 估算成本
            input_tokens = len(full_text.split()) + 50  # 粗略估算
            output_tokens = 150
            cost = (input_tokens / 1000) * 0.03 * 7.2 + (output_tokens / 1000) * 0.06 * 7.2
            total_cost += cost
            
            # 构建结果
            result = {
                "review_id": f"review_{i}",
                "original_text": full_text,
                "title": parsed['title'],
                "rating": parsed['rating'],
                "cleaned_text": cleaned,
                "soft_labels": {
                    "sentiment": annotation['sentiment'],
                    "confidence": annotation['confidence'],
                    "entropy": annotation['entropy']
                },
                "hard_label": annotation['hard_label'],
                "reasoning": annotation['reasoning'],
                "cleaning_log": cleaning_log,
                "metadata": {
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost_yuan": round(cost, 4),
                    "annotated_at": datetime.utcnow().isoformat() + "Z"
                }
            }
            
            results.append(result)
            
            if (i + 1) % 1000 == 0:
                print(f"Processed {i + 1} reviews...")
    
    # 保存
    with open(output_file, 'w', encoding='utf-8') as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    
    print(f"\nCompleted!")
    print(f"Total: {len(results)} reviews")
    print(f"Output: {output_file}")
    print(f"Estimated cost: ¥{total_cost:.2f}")
    
    # 生成统计
    sentiment_dist = {"positive": 0, "neutral": 0, "negative": 0}
    for r in results:
        sentiment_dist[r['hard_label']] += 1
    
    print(f"\nSentiment Distribution:")
    for label, count in sentiment_dist.items():
        print(f"  {label}: {count} ({count/len(results)*100:.1f}%)")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python parse_and_annotate.py <input_file> <output_file>")
        sys.exit(1)
    
    process_file(sys.argv[1], sys.argv[2])
