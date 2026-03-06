#!/usr/bin/env python3
"""
LLM-based sentiment annotation using DeepSeek V3
OpenAI-compatible API format
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
import time

# DeepSeek API configuration
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEEPSEEK_MODEL = "deepseek-chat"  # DeepSeek V3

SYSTEM_PROMPT = """分析Amazon评论情感，输出JSON格式：
{
  "sentiment": {"positive": 0.X, "neutral": 0.X, "negative": 0.X},
  "confidence": 0.0-1.0,
  "reasoning": "中文分析理由"
}
规则：
1. sentiment三个概率之和=1.0
2. 4-5星通常positive，3星neutral，1-2星negative
3. 以文本实际情感为准，不完全依赖评分
4. reasoning控制在30字以内"""

ANNOTATION_PROMPT = """分析这条Amazon评论的情感倾向：

标题: {title}
评分: {rating}/5星
评论: {review}

输出JSON格式:
{{
  "sentiment": {{"positive": 0.X, "neutral": 0.X, "negative": 0.X}},
  "confidence": 0.X,
  "reasoning": "中文分析理由(30字以内)"
}}"""


class DeepSeekAnnotator:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = None
        self.total_cost = 0.0
        self.success_count = 0
        self.fail_count = 0
        
    def _get_client(self):
        """Lazy init OpenAI client with DeepSeek config"""
        if self.client is None:
            try:
                from openai import OpenAI
            except ImportError:
                print("Error: openai package not installed. Run: pip install openai")
                sys.exit(1)
            
            self.client = OpenAI(
                api_key=self.api_key,
                base_url=DEEPSEEK_BASE_URL
            )
        return self.client
    
    def annotate(self, title: str, review: str, rating: int, max_retries: int = 3) -> Optional[Dict]:
        """Annotate a single review using DeepSeek V3"""
        # 截断过长的评论
        review_truncated = review[:800] if len(review) > 800 else review
        title_truncated = title[:100] if len(title) > 100 else title
        
        prompt = ANNOTATION_PROMPT.format(
            title=title_truncated,
            review=review_truncated,
            rating=rating
        )
        
        for attempt in range(max_retries):
            try:
                client = self._get_client()
                response = client.chat.completions.create(
                    model=DEEPSEEK_MODEL,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=800
                )
                
                # 解析响应
                content = response.choices[0].message.content.strip()
                
                # 尝试提取 JSON（可能被 markdown 代码块包裹）
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                
                result = json.loads(content)
                
                # 验证格式
                if "sentiment" not in result:
                    raise ValueError("Missing sentiment field")
                
                # 计算成本 (DeepSeek V3 pricing: input ¥0.001/1K tokens, output ¥0.002/1K tokens)
                input_tokens = response.usage.prompt_tokens
                output_tokens = response.usage.completion_tokens
                cost_cny = (input_tokens * 0.001 + output_tokens * 0.002) / 1000
                self.total_cost += cost_cny
                
                self.success_count += 1
                return {
                    "result": result,
                    "cost_cny": cost_cny,
                    "tokens": {
                        "input": input_tokens,
                        "output": output_tokens
                    }
                }
                
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)  # 指数退避
                    continue
                print(f"  Error after {max_retries} retries: {e}")
                print(f"  Response content: {repr(content[:200]) if 'content' in locals() else 'N/A'}")
                self.fail_count += 1
                return None
    
    def process_file(self, input_path: str, output_path: str, limit: Optional[int] = None, offset: int = 0):
        """Process input file and write annotated results"""
        
        print(f"Loading input file: {input_path}", flush=True)
        
        # 解析输入文件
        reviews = []
        with open(input_path, 'r', encoding='utf-8') as f:
            for line in f:
                data = json.loads(line.strip())
                
                # 提取评论信息
                title = ""
                review_text = ""
                rating = 3
                
                messages = data.get("messages", [])
                for msg in messages:
                    if msg.get("role") == "user":
                        content = msg.get("content", "")
                        # 支持两种格式: 【Title】/【Review】 或 Title:/Review:
                        if "【Title】" in content and "【Review】" in content:
                            title_match = content.split("【Title】")[1].split("【Review】")[0].strip()
                            review_match = content.split("【Review】")[1].strip()
                            title = title_match
                            review_text = review_match
                        elif "Title:" in content and "Review:" in content:
                            try:
                                title_part = content.split("Title:")[1].split("Review:")[0].strip()
                                review_part = content.split("Review:")[1].strip()
                                title = title_part
                                review_text = review_part
                            except IndexError:
                                pass
                    elif msg.get("role") == "assistant":
                        label_content = msg.get("content", "")
                        if isinstance(label_content, str):
                            try:
                                label = json.loads(label_content)
                                if isinstance(label, dict):
                                    rating = label.get("rating", 3)
                            except json.JSONDecodeError:
                                pass
                        elif isinstance(label_content, dict):
                            rating = label_content.get("rating", 3)
                
                reviews.append({
                    "id": data.get("id", f"review_{len(reviews)}"),
                    "title": title,
                    "review": review_text,
                    "rating": rating,
                    "original": data
                })
        
        # 应用 offset 和 limit
        end_pos = offset + limit if limit else len(reviews)
        reviews = reviews[offset:end_pos]
        
        print(f"Processing {len(reviews)} reviews with DeepSeek V3 (offset: {offset})...", flush=True)
        print(f"Output: {output_path}\n", flush=True)
        
        # 确保输出目录存在
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        # 追加模式写入
        with open(output_path, 'a', encoding='utf-8') as f:
            for i, rev in enumerate(reviews):
                global_idx = offset + i + 1
                print(f"Processing {global_idx}/{offset + len(reviews)}: {rev['id']}", flush=True)
                
                annotation = self.annotate(rev["title"], rev["review"], rev["rating"])
                
                if annotation:
                    print(f"  ✓ Success (cost: ¥{annotation['cost_cny']:.4f})", flush=True)
                    result_record = {
                        "review_id": rev["id"],
                        "title": rev["title"],
                        "review": rev["review"][:500] + "..." if len(rev["review"]) > 500 else rev["review"],
                        "rating": rev["rating"],
                        "annotation": annotation["result"],
                        "cost_cny": annotation["cost_cny"],
                        "tokens": annotation["tokens"],
                        "annotated_at": datetime.now().isoformat()
                    }
                else:
                    result_record = {
                        "review_id": rev["id"],
                        "title": rev["title"],
                        "review": rev["review"][:500] + "..." if len(rev["review"]) > 500 else rev["review"],
                        "rating": rev["rating"],
                        "annotation": None,
                        "error": "Annotation failed",
                        "annotated_at": datetime.now().isoformat()
                    }
                
                f.write(json.dumps(result_record, ensure_ascii=False) + '\n')
                f.flush()
        
        print(f"\n{'='*50}")
        print(f"Completed!")
        print(f"Total: {len(reviews)} reviews")
        print(f"Success: {self.success_count}")
        print(f"Failed: {self.fail_count}")
        print(f"Total Cost: ¥{self.total_cost:.2f}")
        print(f"Output: {output_path}")


def main():
    if len(sys.argv) < 3:
        print("Usage: python batch_annotate_deepseek.py <input.jsonl> <output.jsonl> [limit] [offset]")
        sys.exit(1)
    
    input_path = sys.argv[1]
    output_path = sys.argv[2]
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else None
    offset = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("Error: DEEPSEEK_API_KEY environment variable not set")
        sys.exit(1)
    
    annotator = DeepSeekAnnotator(api_key)
    annotator.process_file(input_path, output_path, limit, offset)


if __name__ == "__main__":
    main()
