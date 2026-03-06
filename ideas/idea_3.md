# Idea 3: 方面感知的迭代清洗 (AspectIter)

## 核心思想
针对电商评论的多方面情感特点，设计迭代式清洗-分析流程，逐步聚焦关键方面。

## 技术方案

### 迭代框架
```
迭代 1: 粗粒度清洗 → 方面检测 → 识别关键方面
迭代 2: 方面导向清洗 → 方面级情感分析 → 置信度评估
迭代 3: 低置信度方面 → 精细清洗 → 最终标注
```

### 创新点
1. **方面引导的清洗策略**: 不同产品方面（质量、物流、服务）采用不同清洗规则
2. **迭代式置信度提升**: 多轮迭代逐步提高标注置信度
3. **自适应停止条件**: 根据置信度动态决定迭代次数

### 关键算法

**方面检测模块**
```python
aspects = {
    "quality": ["质量", "材质", "做工", "耐用"],
    "logistics": ["快递", "物流", "配送", "包装"],
    "service": ["客服", "售后", "态度", "服务"],
    "price": ["价格", "性价比", "便宜", "贵"]
}

def detect_aspects(text):
    # 基于GSDMM的短文本方面聚类
    # 参考: Yin & Wang (2014) KDD
    return aspect_distribution
```

**迭代清洗策略**
```
对于每个方面 a:
    提取方面相关子文本: text_a = extract_aspect_text(text, a)
    应用方面特定清洗: clean_a = aspect_specific_clean(text_a, a)
    情感分析: sentiment_a = analyze(clean_a)
    置信度: conf_a = confidence(sentiment_a)
    
    if conf_a < threshold:
        触发精细清洗: clean_a_refined = refined_clean(clean_a)
        sentiment_a = analyze(clean_a_refined)
```

## 文献支撑
- **GSDMM** (Yin & Wang 2014): 短文本聚类识别方面
- **SemEval-2016** (Nakov et al.): 方面级情感分析基准
- **STTM工具包** (1808.02215): 短文本主题建模实现

## 可行性评估
| 维度 | 评分 | 说明 |
|------|------|------|
| 创新性 | 4/5 | 迭代式方面感知清洗较新颖 |
| 可行性 | 4/5 | 依赖GSDMM聚类，技术成熟 |
| 影响力 | 3/5 | 主要针对电商场景 |

## 预期效果
- 方面级F1提升 8-12%
- 清洗更有针对性，减少信息损失
- 软标注包含方面级置信度

## 下一步
- 构建电商方面词典
- 实现GSDMM方面聚类
- 设计迭代停止策略
