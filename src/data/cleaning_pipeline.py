# 三层数据清洗管道实现

import re
import html
import unicodedata
import string
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import json


@dataclass
class CleaningConfig:
    """清洗配置"""
    base_cleaning: Dict = field(default_factory=lambda: {
        "remove_html": True,
        "fix_encoding": True,
        "remove_control_chars": True,
        "remove_urls": True,
        "remove_emails": True,
        "normalize_whitespace": True,
        "truncate_length": 2000
    })
    
    ml_cleaning: Dict = field(default_factory=lambda: {
        "lowercase": True,
        "remove_punctuation": True,
        "remove_stopwords": True,
        "stemming": False,
        "min_token_length": 2,
        "max_token_length": 20,
        "preserve_negation": True
    })
    
    # 停用词（保留否定词）
    stopwords: List[str] = field(default_factory=lambda: [
        'i', 'me', 'my', 'we', 'you', 'he', 'she', 'it', 'they',
        'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at',
        'is', 'are', 'was', 'were', 'be', 'been', 'have', 'has',
        'this', 'that', 'these', 'those', 'to', 'of', 'for'
    ])
    
    # 否定词（需要保留）
    negation_words: List[str] = field(default_factory=lambda: [
        'not', 'no', 'never', 'neither', 'nobody', 'nothing',
        'hardly', 'barely', "n't"
    ])


class Layer1BaseCleaner:
    """Layer 1: 基础清洗 - 保持语义，去除噪声"""
    
    def __init__(self, config: CleaningConfig):
        self.cfg = config.base_cleaning
        self.url_pattern = re.compile(r'https?://\S+|www\.\S+')
        self.email_pattern = re.compile(r'\S+@\S+\.\S+')
        self.whitespace_pattern = re.compile(r'\s+')
        self.html_pattern = re.compile(r'<[^>]+>')
    
    def clean(self, text: str) -> str:
        # 1. HTML去除
        if self.cfg.get("remove_html", True):
            text = html.unescape(text)
            text = self.html_pattern.sub(' ', text)
        
        # 2. 编码修复
        if self.cfg.get("fix_encoding", True):
            text = unicodedata.normalize('NFC', text)
        
        # 3. 控制字符去除（保留\n\r\t）
        if self.cfg.get("remove_control_chars", True):
            text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\r\t')
        
        # 4. URL去除
        if self.cfg.get("remove_urls", True):
            text = self.url_pattern.sub(' ', text)
        
        # 5. 邮箱去除
        if self.cfg.get("remove_emails", True):
            text = self.email_pattern.sub(' ', text)
        
        # 6. 空白规范化
        if self.cfg.get("normalize_whitespace", True):
            text = self.whitespace_pattern.sub(' ', text).strip()
        
        # 7. 长度截断
        max_len = self.cfg.get("truncate_length", 2000)
        if len(text) > max_len:
            text = text[:max_len].rsplit(' ', 1)[0] + '...'
        
        return text


class Layer2MLCleaner:
    """Layer 2: ML专用清洗 - 激进清洗，适合TF-IDF"""
    
    def __init__(self, config: CleaningConfig):
        self.cfg = config.ml_cleaning
        self.punctuation = string.punctuation.replace("'", "")
    
    def clean(self, text: str) -> str:
        # 1. 小写化
        if self.cfg.get("lowercase", True):
            text = text.lower()
        
        # 2. 标点去除（保留撇号）
        if self.cfg.get("remove_punctuation", True):
            text = text.translate(str.maketrans('', '', self.punctuation))
        
        # 3. 分词处理
        tokens = text.split()
        
        # 4. 停用词去除（保留否定词）
        if self.cfg.get("remove_stopwords", True):
            preserve = set(config.negation_words)
            tokens = [
                t for t in tokens 
                if t not in config.stopwords or t in preserve
            ]
        
        # 5. 长度过滤
        min_len = self.cfg.get("min_token_length", 2)
        max_len = self.cfg.get("max_token_length", 20)
        tokens = [t for t in tokens if min_len <= len(t) <= max_len]
        
        return ' '.join(tokens)


class Layer3InstructionFormatter:
    """Layer 3: LLM指令格式 - 生成微调数据"""
    
    def __init__(self, config: CleaningConfig):
        self.cfg = config.instruction_formatting
    
    @staticmethod
    def rating_to_sentiment(rating: int) -> Dict:
        """评分映射到情感"""
        mapping = {
            1: {"sentiment": "negative", "confidence": 0.95},
            2: {"sentiment": "negative", "confidence": 0.75},
            3: {"sentiment": "neutral", "confidence": 0.60},
            4: {"sentiment": "positive", "confidence": 0.75},
            5: {"sentiment": "positive", "confidence": 0.95},
        }
        return mapping.get(rating, {"sentiment": "neutral", "confidence": 0.60})
    
    def format(self, title: str, review: str, rating: int) -> Dict:
        """生成指令格式数据"""
        sentiment_info = self.rating_to_sentiment(rating)
        
        user_content = f"Title: {title}\n\nReview: {review}"
        assistant_content = json.dumps({
            "sentiment": sentiment_info["sentiment"],
            "confidence": sentiment_info["confidence"],
            "rating": rating
        })
        
        return {
            "messages": [
                {"role": "system", "content": "You are a helpful assistant for sentiment analysis."},
                {"role": "user", "content": user_content},
                {"role": "assistant", "content": assistant_content}
            ]
        }


class CleaningPipeline:
    """三层清洗管道协调器"""
    
    def __init__(self, config: CleaningConfig):
        self.config = config
        self.layer1 = Layer1BaseCleaner(config)
        self.layer2 = Layer2MLCleaner(config)
        self.layer3 = Layer3InstructionFormatter(config)
        self.stats = {"processed": 0, "errors": 0}
    
    def process(self, data: List[Dict]) -> Dict[str, List]:
        """
        处理数据，输出三版本
        Returns:
            {
                "base": [...],      # 基础清洗版
                "ml": [...],        # ML清洗版
                "instruction": [...] # 指令格式
            }
        """
        results = {"base": [], "ml": [], "instruction": []}
        
        for item in data:
            try:
                # 提取原始文本
                title = item.get("title", "")
                review = item.get("review", "")
                rating = item.get("rating", 3)
                
                full_text = f"{title} {review}".strip()
                
                # Layer 1: 基础清洗
                base_text = self.layer1.clean(full_text)
                results["base"].append({
                    "text": base_text,
                    "rating": rating
                })
                
                # Layer 2: ML清洗
                ml_text = self.layer2.clean(base_text)
                results["ml"].append({
                    "text": ml_text,
                    "rating": rating
                })
                
                # Layer 3: 指令格式
                instruction = self.layer3.format(title, review, rating)
                results["instruction"].append(instruction)
                
                self.stats["processed"] += 1
                
            except Exception as e:
                self.stats["errors"] += 1
                print(f"Error processing item: {e}")
                continue
        
        return results
    
    def save(self, results: Dict[str, List], output_dir: str):
        """保存三版本数据"""
        import os
        os.makedirs(output_dir, exist_ok=True)
        
        # 保存基础清洗版
        with open(f"{output_dir}/base_cleaned.jsonl", "w", encoding="utf-8") as f:
            for item in results["base"]:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        
        # 保存ML清洗版
        with open(f"{output_dir}/ml_cleaned.jsonl", "w", encoding="utf-8") as f:
            for item in results["ml"]:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        
        # 保存指令格式
        with open(f"{output_dir}/instruction_sentiment.jsonl", "w", encoding="utf-8") as f:
            for item in results["instruction"]:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        
        print(f"Saved to {output_dir}")
        print(f"Stats: {self.stats}")


# 使用示例
if __name__ == "__main__":
    # 配置
    config = CleaningConfig()
    
    # 创建管道
    pipeline = CleaningPipeline(config)
    
    # 示例数据
    sample_data = [
        {
            "title": "Great product! 👍",
            "review": "I love this!!! Check out https://example.com for more info.",
            "rating": 5
        },
        {
            "title": "Not good...",
            "review": "It doesn't work. Very disappointed!!! 😡",
            "rating": 1
        }
    ]
    
    # 处理
    results = pipeline.process(sample_data)
    
    # 保存
    pipeline.save(results, "./output")
    
    # 打印示例
    print("\n=== Base Cleaned ===")
    print(results["base"][0])
    print("\n=== ML Cleaned ===")
    print(results["ml"][0])
    print("\n=== Instruction Format ===")
    print(json.dumps(results["instruction"][0], indent=2))
