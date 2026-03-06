#!/usr/bin/env python3
"""
处理 Amazon 评论数据
输入: amazon_5k_instruction_sentiment.jsonl
输出: 三版本清洗数据
"""

import json
import sys
from pathlib import Path

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data.cleaning_pipeline import CleaningPipeline, CleaningConfig


def parse_amazon_data(file_path: str) -> list:
    """解析 Amazon 数据文件"""
    data = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                item = json.loads(line.strip())
                messages = item.get("messages", [])
                
                # 提取 user content
                user_msg = next((m for m in messages if m["role"] == "user"), None)
                assistant_msg = next((m for m in messages if m["role"] == "assistant"), None)
                
                if user_msg and assistant_msg:
                    # 解析 user content
                    content = user_msg["content"]
                    title = ""
                    review = ""
                    
                    # 提取 Title 和 Review
                    if "Title:" in content:
                        parts = content.split("Review:")
                        if len(parts) >= 2:
                            title_part = parts[0].split("Title:")
                            if len(title_part) > 1:
                                title = title_part[1].strip()
                            review = parts[1].strip()
                    
                    # 解析 assistant content 获取 rating
                    try:
                        label = json.loads(assistant_msg["content"])
                        rating = label.get("rating", 3)
                    except:
                        rating = 3
                    
                    data.append({
                        "title": title,
                        "review": review,
                        "rating": rating
                    })
            except Exception as e:
                print(f"Error parsing line: {e}")
                continue
    
    return data


def main():
    input_file = "amazon_5k_instruction_sentiment.jsonl"
    output_dir = "./processed_data"
    
    print(f"Loading data from {input_file}...")
    data = parse_amazon_data(input_file)
    print(f"Loaded {len(data)} samples")
    
    # 创建配置和管道
    config = CleaningConfig()
    pipeline = CleaningPipeline(config)
    
    # 处理数据
    print("Processing data through 3-layer pipeline...")
    results = pipeline.process(data)
    
    # 保存结果
    pipeline.save(results, output_dir)
    
    # 打印样本对比
    print("\n" + "="*60)
    print("Sample Comparison (First Item):")
    print("="*60)
    
    print("\n[Original]")
    print(f"Title: {data[0]['title'][:100]}...")
    print(f"Review: {data[0]['review'][:200]}...")
    
    print("\n[Layer 1 - Base Cleaned]")
    print(results["base"][0]["text"][:300] + "...")
    
    print("\n[Layer 2 - ML Cleaned]")
    print(results["ml"][0]["text"][:300] + "...")
    
    print("\n[Layer 3 - Instruction Format]")
    print(json.dumps(results["instruction"][0], indent=2))
    
    print("\n" + "="*60)
    print("Processing complete!")
    print(f"Output files in: {output_dir}")


if __name__ == "__main__":
    main()
