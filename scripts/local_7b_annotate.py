#!/usr/bin/env python3
"""
7B模型情感标注脚本
使用Prompt Engineering实现低成本高质量标注

支持模型：
- Qwen2.5-7B-Instruct
- Llama-3.1-8B-Instruct
- Mistral-7B-Instruct-v0.3
- etc.
"""

import json
import os
import sys
import torch
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
from transformers import AutoModelForCausalLM, AutoTokenizer

# 加载系统提示词
SYSTEM_PROMPT_PATH = Path(__file__).parent / "prompts" / "system_prompt_v1.txt"
SYSTEM_PROMPT = SYSTEM_PROMPT_PATH.read_text(encoding='utf-8')

USER_PROMPT_TEMPLATE = """标题：{title}
评分：{rating}/5
评论：{review}

分析上述评论的情感倾向，输出JSON格式标注。"""


class LocalLLMAnnotator:
    """本地7B模型标注器"""
    
    def __init__(self, model_name: str = "Qwen/Qwen2.5-7B-Instruct", device: str = "auto"):
        """
        初始化标注器
        
        Args:
            model_name: HuggingFace模型名称或本地路径
            device: 运行设备 ('auto', 'cuda', 'cpu')
        """
        print(f"Loading model: {model_name}")
        self.model_name = model_name
        
        # 加载tokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_name,
            trust_remote_code=True,
            padding_side='left'
        )
        
        # 加载模型
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        
        self.device = device
        print(f"Using device: {device}")
        
        # 量化加载节省显存（可选）
        load_kwargs = {
            "torch_dtype": torch.float16 if device == "cuda" else torch.float32,
            "device_map": "auto" if device == "cuda" else None,
            "trust_remote_code": True,
        }
        
        # 如果显存不足，使用4-bit量化
        if device == "cuda" and torch.cuda.get_device_properties(0).total_memory < 16e9:
            print("Using 4-bit quantization for limited VRAM")
            from transformers import BitsAndBytesConfig
            load_kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_compute_dtype=torch.float16
            )
            load_kwargs["torch_dtype"] = torch.float32
        
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name,
            **load_kwargs
        )
        
        self.model.eval()
        print("Model loaded successfully!")
    
    def _build_messages(self, title: str, review: str, rating: int) -> List[Dict]:
        """构建对话消息"""
        user_content = USER_PROMPT_TEMPLATE.format(
            title=title[:200],  # 限制长度
            review=review[:800],
            rating=rating
        )
        
        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content}
        ]
    
    def _parse_output(self, text: str) -> Optional[Dict]:
        """解析模型输出"""
        try:
            # 尝试直接解析JSON
            # 先找JSON代码块
            if "```json" in text:
                json_str = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                json_str = text.split("```")[1].split("```")[0].strip()
            else:
                # 找花括号包围的内容
                start = text.find("{")
                end = text.rfind("}")
                if start != -1 and end != -1:
                    json_str = text[start:end+1]
                else:
                    return None
            
            result = json.loads(json_str)
            
            # 验证格式
            if "sentiment" not in result:
                return None
            
            s = result["sentiment"]
            # 归一化确保和为1.0
            total = s.get("positive", 0) + s.get("neutral", 0) + s.get("negative", 0)
            if total > 0:
                s["positive"] = round(s["positive"] / total, 2)
                s["neutral"] = round(s["neutral"] / total, 2)
                s["negative"] = round(1.0 - s["positive"] - s["neutral"], 2)
            
            return {
                "sentiment": s,
                "confidence": result.get("confidence", 0.7),
                "reasoning": result.get("reasoning", "分析完成")
            }
            
        except Exception as e:
            print(f"Parse error: {e}")
            return None
    
    def annotate(self, title: str, review: str, rating: int, 
                 max_retries: int = 3) -> Optional[Dict]:
        """
        标注单条评论
        
        Returns:
            Dict with sentiment, confidence, reasoning or None if failed
        """
        messages = self._build_messages(title, review, rating)
        
        # 应用chat模板
        prompt = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        
        for attempt in range(max_retries):
            try:
                # Tokenize
                inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
                
                # 生成
                with torch.no_grad():
                    outputs = self.model.generate(
                        **inputs,
                        max_new_tokens=200,
                        temperature=0.3,  # 低温度确保稳定输出
                        top_p=0.9,
                        do_sample=True,
                        pad_token_id=self.tokenizer.pad_token_id,
                        eos_token_id=self.tokenizer.eos_token_id,
                    )
                
                # 解码
                generated_text = self.tokenizer.decode(
                    outputs[0][inputs['input_ids'].shape[1]:],
                    skip_special_tokens=True
                )
                
                # 解析
                result = self._parse_output(generated_text)
                if result:
                    return result
                
            except Exception as e:
                print(f"Attempt {attempt+1} failed: {e}")
                if attempt == max_retries - 1:
                    return None
        
        return None
    
    def process_file(self, input_path: str, output_path: str, 
                     limit: Optional[int] = None):
        """处理文件批量标注"""
        
        # 解析输入
        reviews = []
        with open(input_path, 'r', encoding='utf-8') as f:
            for line in f:
                data = json.loads(line.strip())
                
                # 提取信息
                title = ""
                review_text = ""
                rating = 3
                
                messages = data.get("messages", [])
                for msg in messages:
                    if msg.get("role") == "user":
                        content = msg.get("content", "")
                        if "Title:" in content and "Review:" in content:
                            try:
                                title = content.split("Title:")[1].split("Review:")[0].strip()
                                review_text = content.split("Review:")[1].strip()
                            except:
                                pass
                    elif msg.get("role") == "assistant":
                        label = msg.get("content", {})
                        if isinstance(label, dict):
                            rating = label.get("rating", 3)
                        elif isinstance(label, str):
                            try:
                                label_dict = json.loads(label)
                                rating = label_dict.get("rating", 3)
                            except:
                                pass
                
                reviews.append({
                    "id": data.get("id", f"review_{len(reviews)}"),
                    "title": title,
                    "review": review_text,
                    "rating": rating
                })
        
        if limit:
            reviews = reviews[:limit]
        
        print(f"Processing {len(reviews)} reviews...")
        
        # 处理并保存
        results = []
        for i, rev in enumerate(reviews):
            if i % 100 == 0:
                print(f"Progress: {i}/{len(reviews)}")
            
            annotation = self.annotate(rev["title"], rev["review"], rev["rating"])
            
            result = {
                "review_id": rev["id"],
                "title": rev["title"],
                "review": rev["review"][:300] + "..." if len(rev["review"]) > 300 else rev["review"],
                "rating": rev["rating"],
                "annotation": annotation,
                "annotated_at": datetime.now().isoformat(),
                "model": self.model_name
            }
            
            results.append(result)
            
            # 定期保存
            if (i + 1) % 50 == 0:
                with open(output_path, 'w', encoding='utf-8') as f:
                    for r in results:
                        f.write(json.dumps(r, ensure_ascii=False) + '\n')
        
        # 最终保存
        with open(output_path, 'w', encoding='utf-8') as f:
            for r in results:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        
        print(f"Completed! Output saved to {output_path}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Local 7B LLM Sentiment Annotator')
    parser.add_argument('input', help='Input JSONL file')
    parser.add_argument('output', help='Output JSONL file')
    parser.add_argument('--model', default='Qwen/Qwen2.5-7B-Instruct', 
                        help='Model name or path')
    parser.add_argument('--limit', type=int, help='Limit number of reviews')
    parser.add_argument('--device', default='auto', help='Device (auto/cuda/cpu)')
    
    args = parser.parse_args()
    
    annotator = LocalLLMAnnotator(args.model, args.device)
    annotator.process_file(args.input, args.output, args.limit)


if __name__ == "__main__":
    main()
