#!/usr/bin/env python3
"""
Batch annotation script with LLM API integration
Supports GPT-4, Claude, or other OpenAI-compatible APIs
"""

import json
import time
from datetime import datetime
from typing import Dict, List
import os


class LLMAnnotator:
    """LLM-based semantic cleaner and annotator"""
    
    def __init__(self, api_key: str = None, model: str = "gpt-4"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        
        # Lazy import to avoid dependency if not used
        try:
            import openai
            self.client = openai.OpenAI(api_key=self.api_key)
        except ImportError:
            self.client = None
            print("Warning: openai package not installed. Install with: pip install openai")
    
    def create_prompt(self, review: Dict) -> str:
        """创建标注提示词"""
        return f"""请清洗并标注以下电商评论的情感。

评论ID: {review.get('review_id', '')}
标题: {review.get('title', '')}
内容: {review.get('text', '') or review.get('review', '')}
评分: {review.get('rating', 3)} 星

任务：
1. 清洗文本：修正语法错误、展开缩写、规范标点
2. 生成soft_labels：给出negative/neutral/positive的概率分布（三者之和为1）
3. 确定hard_label：主导情感类别
4. 撰写reasoning：用中文解释情感判断依据（50-150字）

输出JSON格式：
{{
    "cleaned_text": "清洗后的评论文本",
    "soft_labels": {{
        "sentiment": {{
            "negative": 0.0-1.0,
            "neutral": 0.0-1.0,
            "positive": 0.0-1.0
        }},
        "confidence": 0.0-1.0,
        "entropy": 0.0-1.6
    }},
    "hard_label": "positive/neutral/negative",
    "reasoning": "中文推理说明"
}}

注意：
- 评分1-2星通常是negative，3星是mixed/neutral，4-5星是positive
- reasoning要用中文，解释为什么给出这个标签
- 保持原意，不要改变评论的情感倾向
"""
    
    def annotate(self, review: Dict) -> Dict:
        """使用LLM进行标注"""
        if not self.client:
            raise RuntimeError("OpenAI client not initialized")
        
        prompt = self.create_prompt(review)
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": "你是一个专业的电商评论清洗和情感标注助手。你的任务是清洗文本并给出准确的情感标注。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,  # Lower temperature for consistency
            max_tokens=800
        )
        
        # Parse response
        content = response.choices[0].message.content
        
        # Extract JSON from response
        try:
            # Try to find JSON block
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                json_str = content.split("```")[1].split("```")[0].strip()
            else:
                json_str = content.strip()
            
            annotation = json.loads(json_str)
            
            # Add metadata
            annotation["metadata"] = {
                "input_tokens": response.usage.prompt_tokens,
                "output_tokens": response.usage.completion_tokens,
                "cost_yuan": self._calculate_cost(
                    response.usage.prompt_tokens,
                    response.usage.completion_tokens
                ),
                "annotated_at": datetime.utcnow().isoformat() + "Z",
                "model": self.model
            }
            
            return annotation
            
        except json.JSONDecodeError as e:
            print(f"Failed to parse JSON: {e}")
            print(f"Content: {content}")
            raise
    
    def _calculate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """计算成本（人民币）"""
        # GPT-4 pricing (as of 2024): $0.03/1K input, $0.06/1K output
        # Claude 3 Opus: similar pricing
        # Exchange rate: 1 USD ≈ 7.2 CNY
        
        input_cost = (input_tokens / 1000) * 0.03 * 7.2
        output_cost = (output_tokens / 1000) * 0.06 * 7.2
        return round(input_cost + output_cost, 4)


def batch_annotate(input_file: str, output_file: str, model: str = "gpt-4", 
                   batch_size: int = 10, delay: float = 0.5):
    """
    批量标注
    
    Args:
        input_file: 输入JSONL文件路径
        output_file: 输出JSONL文件路径
        model: 使用的模型 (gpt-4, gpt-3.5-turbo, claude-3-opus, etc.)
        batch_size: 每批处理数量（用于进度显示）
        delay: 请求间隔（秒），避免 rate limit
    """
    annotator = LLMAnnotator(model=model)
    
    # 读取输入
    reviews = []
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                reviews.append(json.loads(line.strip()))
            except:
                continue
    
    total = len(reviews)
    print(f"Loaded {total} reviews from {input_file}")
    print(f"Using model: {model}")
    print(f"Estimated cost: ¥{total * 0.0065:.2f} (approx ¥0.0065 per sample)")
    print("-" * 60)
    
    # 处理
    results = []
    failed = []
    total_cost = 0
    start_time = time.time()
    
    for i, review in enumerate(reviews):
        try:
            print(f"[{i+1}/{total}] Processing {review.get('review_id', i)}...", end=" ")
            
            annotation = annotator.annotate(review)
            
            # 合并原始数据和标注
            result = {
                "review_id": review.get("review_id", ""),
                "original_text": review.get("text", "") or review.get("review", ""),
                "title": review.get("title", ""),
                "rating": review.get("rating", 3),
                **annotation
            }
            
            results.append(result)
            total_cost += annotation["metadata"]["cost_yuan"]
            
            print(f"✓ Cost: ¥{annotation['metadata']['cost_yuan']:.4f}")
            
            # 保存进度
            if (i + 1) % batch_size == 0:
                _save_progress(results, output_file)
                print(f"  Saved progress: {i+1} samples")
            
            # Rate limiting
            if delay > 0:
                time.sleep(delay)
                
        except Exception as e:
            print(f"✗ Error: {e}")
            failed.append({
                "review_id": review.get("review_id", ""),
                "error": str(e)
            })
            continue
    
    # 最终保存
    _save_progress(results, output_file)
    
    # 生成报告
    elapsed = time.time() - start_time
    report = {
        "total": total,
        "successful": len(results),
        "failed": len(failed),
        "total_cost_yuan": round(total_cost, 2),
        "elapsed_time_seconds": round(elapsed, 2),
        "average_cost_per_sample": round(total_cost / len(results), 4) if results else 0,
        "output_file": output_file
    }
    
    report_file = output_file.replace(".jsonl", "_report.json")
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print("-" * 60)
    print(f"Completed!")
    print(f"Successful: {len(results)}/{total}")
    print(f"Failed: {len(failed)}")
    print(f"Total cost: ¥{total_cost:.2f}")
    print(f"Time: {elapsed:.1f}s")
    print(f"Output: {output_file}")
    print(f"Report: {report_file}")
    
    if failed:
        failed_file = output_file.replace(".jsonl", "_failed.jsonl")
        with open(failed_file, 'w', encoding='utf-8') as f:
            for item in failed:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')
        print(f"Failed cases: {failed_file}")


def _save_progress(results: List[Dict], output_file: str):
    """保存进度"""
    with open(output_file, 'w', encoding='utf-8') as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python batch_annotate.py <input_file> <output_file> [model]")
        print("Example: python batch_annotate.py reviews.jsonl annotated.jsonl gpt-4")
        print("\nEnvironment variable:")
        print("  export OPENAI_API_KEY='your-api-key'")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2]
    model = sys.argv[3] if len(sys.argv) > 3 else "gpt-4"
    
    batch_annotate(input_file, output_file, model)
