#!/usr/bin/env python3
"""
Semantic Text Cleaner
Layer 1: Semantic Cleaning for e-commerce reviews
"""

import re
import json
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class CleaningResult:
    original: str
    cleaned: str
    changes: List[Dict]


class SemanticCleaner:
    """语义清洗器"""
    
    def __init__(self, language: str = "zh"):
        self.language = language
        self.emoji_pattern = re.compile(
            "["
            "\U0001F600-\U0001F64F"  # emoticons
            "\U0001F300-\U0001F5FF"  # symbols & pictographs
            "\U0001F680-\U0001F6FF"  # transport & map symbols
            "\U0001F1E0-\U0001F1FF"  # flags
            "\U00002702-\U000027B0"
            "\U000024C2-\U0001F251"
            "]+", 
            flags=re.UNICODE
        )
        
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
            "its": "it's",  # 注意：需要上下文判断是 "it's" 还是 "its"
            "youre": "you're",
            "theyre": "they're",
            "were": "we're",  # 注意歧义
            "thats": "that's",
            "theres": "there's",
            "whats": "what's",
        }
    
    def clean(self, text: str, title: str = "") -> CleaningResult:
        """
        执行语义清洗
        
        Args:
            text: 评论正文
            title: 评论标题（可选）
        
        Returns:
            CleaningResult: 清洗结果
        """
        original = f"{title} {text}".strip() if title else text
        cleaned = original
        changes = []
        
        if self.language == "zh":
            cleaned, chg = self._clean_chinese(cleaned)
            changes.extend(chg)
        else:
            cleaned, chg = self._clean_english(cleaned)
            changes.extend(chg)
        
        # 通用清洗（两种语言都适用）
        cleaned, chg = self._clean_common(cleaned)
        changes.extend(chg)
        
        return CleaningResult(
            original=original,
            cleaned=cleaned,
            changes=changes
        )
    
    def _clean_chinese(self, text: str) -> Tuple[str, List[Dict]]:
        """中文特有清洗"""
        changes = []
        
        # 1. 表情符号 → 文字
        emoji_map = {
            "👍": "，推荐",
            "👎": "，不推荐",
            "😊": "，满意",
            "😡": "，非常生气",
            "😠": "，生气",
            "❤️": "，喜欢",
            "💔": "，失望",
            "⭐": "",
            "🌟": "",
        }
        
        for emoji, replacement in emoji_map.items():
            if emoji in text:
                text = text.replace(emoji, replacement)
                changes.append({
                    "type": "emoji_to_text",
                    "from": emoji,
                    "to": replacement
                })
        
        # 2. 口语化 → 书面语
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
        
        # 3. 常见错别字
        typo_map = {
            "质亮": "质量",
            "物留": "物流",
            "客肤": "客服",
            "快悌": "快递",
            "宝貝": "宝贝",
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
        
        # 1. 缩写展开
        words = text.split()
        new_words = []
        for word in words:
            clean_word = word.lower().strip(string.punctuation)
            if clean_word in self.contractions:
                # 保留原词的标点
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
        
        # 2. 常见语法修正
        grammar_fixes = [
            (r"\bEither is\b", "Either they're"),
            (r"\bNeither is\b", "Neither they're"),
            (r"\bits doesnt\b", "it doesn't"),
            (r"\bits dont\b", "it doesn't"),
        ]
        
        for pattern, replacement in grammar_fixes:
            if re.search(pattern, text, re.IGNORECASE):
                text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
                changes.append({
                    "type": "grammar_fix",
                    "from": pattern,
                    "to": replacement
                })
        
        return text, changes
    
    def _clean_common(self, text: str) -> Tuple[str, List[Dict]]:
        """通用清洗（中英文都适用）"""
        changes = []
        
        # 1. 重复标点规范化
        import re
        original = text
        text = re.sub(r'!{2,}', '!', text)
        text = re.sub(r'\?{2,}', '?', text)
        text = re.sub(r'\.{3,}', '...', text)
        text = re.sub(r',{2,}', ',', text)
        
        if text != original:
            changes.append({
                "type": "punctuation_normalization",
                "from": "multiple punctuation",
                "to": "single punctuation"
            })
        
        # 2. 多余空格
        text = re.sub(r'\s+', ' ', text).strip()
        
        # 3. 重复字符（如好好好好好 → 很好）
        # 只对中文字符有效
        if self.language == "zh":
            text = re.sub(r'(.)\1{3,}', r'\1', text)
        
        return text, changes


import string


def process_file(input_file: str, output_file: str, language: str = "zh"):
    """处理整个文件"""
    cleaner = SemanticCleaner(language=language)
    
    results = []
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data = json.loads(line.strip())
                text = data.get("text", "") or data.get("review", "")
                title = data.get("title", "")
                
                result = cleaner.clean(text, title)
                
                results.append({
                    "review_id": data.get("review_id", ""),
                    "original": result.original,
                    "cleaned": result.cleaned,
                    "changes": result.changes,
                    "rating": data.get("rating", 0)
                })
            except Exception as e:
                print(f"Error processing line: {e}")
                continue
    
    # 保存结果
    with open(output_file, 'w', encoding='utf-8') as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    
    print(f"Processed {len(results)} reviews")
    print(f"Output saved to: {output_file}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python semantic_cleaner.py <input_file> <output_file> [language]")
        print("Example: python semantic_cleaner.py reviews.jsonl cleaned.jsonl zh")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2]
    language = sys.argv[3] if len(sys.argv) > 3 else "zh"
    
    process_file(input_file, output_file, language)
