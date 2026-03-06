#!/usr/bin/env python3
"""
7B模型提示词效果测试
对比7B模型和DeepSeek标注结果
"""

import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from pathlib import Path

# 加载提示词
PROMPT_DIR = Path(__file__).parent / "prompts"
SYSTEM_PROMPT = (PROMPT_DIR / "system_prompt_v1.txt").read_text(encoding='utf-8')

USER_TEMPLATE = """标题：{title}
评分：{rating}/5
评论：{review}

分析上述评论的情感倾向，输出JSON格式标注。"""


def load_model(model_name="Qwen/Qwen2.5-7B-Instruct"):
    """加载模型"""
    print(f"Loading {model_name}...")
    
    tokenizer = AutoTokenizer.from_pretrained(
        model_name,
        trust_remote_code=True
    )
    
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Device: {device}")
    
    # 根据显存选择加载方式
    if device == "cuda":
        total_mem = torch.cuda.get_device_properties(0).total_memory / 1e9
        print(f"GPU Memory: {total_mem:.1f} GB")
        
        if total_mem < 16:
            print("Using 4-bit quantization")
            from transformers import BitsAndBytesConfig
            model = AutoModelForCausalLM.from_pretrained(
                model_name,
                quantization_config=BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16
                ),
                device_map="auto",
                trust_remote_code=True
            )
        else:
            model = AutoModelForCausalLM.from_pretrained(
                model_name,
                torch_dtype=torch.float16,
                device_map="auto",
                trust_remote_code=True
            )
    else:
        model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float32,
            trust_remote_code=True
        )
    
    model.eval()
    return model, tokenizer, device


def annotate(model, tokenizer, device, title, review, rating):
    """单条标注"""
    user_content = USER_TEMPLATE.format(
        title=title[:200],
        review=review[:800],
        rating=rating
    )
    
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content}
    ]
    
    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )
    
    inputs = tokenizer(prompt, return_tensors="pt").to(device)
    
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=150,
            temperature=0.3,
            top_p=0.9,
            do_sample=True,
            pad_token_id=tokenizer.pad_token_id
        )
    
    generated = tokenizer.decode(
        outputs[0][inputs['input_ids'].shape[1]:],
        skip_special_tokens=True
    )
    
    # 解析JSON
    try:
        start = generated.find("{")
        end = generated.rfind("}")
        if start != -1 and end != -1:
            result = json.loads(generated[start:end+1])
            return result
    except:
        pass
    
    return {"raw_output": generated}


def test_samples():
    """测试样本"""
    # 加载DeepSeek标注作为对比
    deepseek_results = {}
    with open("output/deepseek_annotated_full.jsonl", "r") as f:
        for i, line in enumerate(f):
            if i >= 20:  # 只取前20条
                break
            data = json.loads(line)
            deepseek_results[data["review_id"]] = data
    
    # 准备测试样本
    test_cases = [
        {
            "id": "test_1",
            "title": "Love this!",
            "review": "This product is absolutely amazing! Best purchase I've made this year.",
            "rating": 5,
            "expected": "positive"
        },
        {
            "id": "test_2", 
            "title": "Terrible waste",
            "review": "Broke after one use. Complete waste of money. Do not buy!",
            "rating": 1,
            "expected": "negative"
        },
        {
            "id": "test_3",
            "title": "Okay I guess",
            "review": "Works fine but nothing special. Good enough for the price I paid.",
            "rating": 3,
            "expected": "neutral"
        },
        {
            "id": "test_4",
            "title": "Not bad",
            "review": "Actually decent quality for the price. Better than expected.",
            "rating": 2,
            "expected": "mixed/neutral"
        },
        {
            "id": "test_5",
            "title": "meh",
            "review": "It's... fine I guess. Does what it says but nothing impressive.",
            "rating": 3,
            "expected": "neutral-neg"
        }
    ]
    
    # 加载模型
    model, tokenizer, device = load_model()
    
    print("\n" + "="*80)
    print("7B模型提示词效果测试")
    print("="*80 + "\n")
    
    for test in test_cases:
        print(f"\n--- {test['id']} ({test['expected']}) ---")
        print(f"标题: {test['title']}")
        print(f"评分: {test['rating']}/5")
        print(f"评论: {test['review'][:80]}...")
        
        result = annotate(model, tokenizer, device, 
                         test['title'], test['review'], test['rating'])
        
        print(f"\n7B模型输出:")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        
        # 如果有对应的DeepSeek结果，也显示
        if test['id'] in deepseek_results:
            ds = deepseek_results[test['id']]
            if ds.get('annotation'):
                print(f"\nDeepSeek对比:")
                print(json.dumps(ds['annotation'], ensure_ascii=False, indent=2))
        
        print("-"*80)


def benchmark():
    """批量性能测试"""
    model, tokenizer, device = load_model()
    
    # 加载测试数据
    test_data = []
    with open("output/deepseek_annotated_full.jsonl", "r") as f:
        for i, line in enumerate(f):
            if i >= 50:  # 测试50条
                break
            data = json.loads(line)
            test_data.append(data)
    
    print(f"\n开始批量测试 ({len(test_data)}条)...")
    
    import time
    start = time.time()
    
    correct = 0
    total = 0
    
    for data in test_data:
        # 提取信息
        title = data.get('title', '')
        review = data.get('review', '')
        rating = data.get('rating', 3)
        
        if not review:
            continue
        
        # 7B标注
        result = annotate(model, tokenizer, device, title, review, rating)
        
        # 对比DeepSeek结果
        ds_ann = data.get('annotation', {})
        if ds_ann and 'sentiment' in ds_ann:
            ds_dominant = max(ds_ann['sentiment'], key=ds_ann['sentiment'].get)
            
            if 'sentiment' in result:
                our_dominant = max(result['sentiment'], key=result['sentiment'].get)
                
                if ds_dominant == our_dominant:
                    correct += 1
                total += 1
    
    elapsed = time.time() - start
    
    print(f"\n{'='*60}")
    print(f"测试结果:")
    print(f"  总样本: {total}")
    print(f"  一致数: {correct}")
    print(f"  准确率: {correct/total*100:.1f}%")
    print(f"  总耗时: {elapsed:.1f}s")
    print(f"  平均: {elapsed/total:.2f}s/条")
    print(f"{'='*60}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "benchmark":
        benchmark()
    else:
        test_samples()
