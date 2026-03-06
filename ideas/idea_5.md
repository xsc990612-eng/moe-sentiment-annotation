# Idea 5: 不确定性量化的软标注系统 (UncertainSoft)

## 核心思想
在双层Agent中引入不确定性量化，生成带有统计置信区间的软标注，支持更可靠的决策。

## 技术方案

### 架构设计
```
输入评论
    ↓
[清洗Agent] → 多个清洗变体 (MC Dropout采样)
    ↓
[情感Agent] → 对每个变体进行多次推理 (Ensemble)
    ↓
聚合: 情感分布 + 不确定性估计
    ↓
输出: 软标注 (均值 ± 置信区间)
```

### 创新点
1. **多层不确定性传播**: 清洗层不确定性传递到情感分析层
2. **贝叶斯软标注**: 基于MC Dropout的不确定性量化
3. **自适应标注策略**: 根据不确定性决定是否调用API

### 关键方法

**MC Dropout清洗采样**
```python
def mc_dropout_clean(model, text, n_samples=10):
    model.train()  # 保持dropout开启
    cleaned_samples = []
    for _ in range(n_samples):
        cleaned_samples.append(model(text))
    return cleaned_samples  # 10个不同清洗结果
```

**不确定性聚合**
```
对于每个清洗变体 c_i:
    情感分布: p_i = sentiment_agent(c_i)
    
总情感分布: P = mean(p_i)
认知不确定性: U_epistemic = var(p_i)
偶然不确定性: U_aleatoric = mean(var(p_i))
总不确定性: U_total = U_epistemic + U_aleatoric
```

**自适应API调用**
```python
def adaptive_annotation(text, uncertainty_threshold):
    local_result, uncertainty = local_ensemble(text)
    
    if uncertainty > uncertainty_threshold:
        # 不确定性高，调用API
        api_result = api_sentiment(text)
        # 融合本地和API结果
        return weighted_fusion(local_result, api_result, uncertainty)
    else:
        return local_result
```

## 文献支撑
- **DistillLens** (2602.13567): 中间层不确定性分析
- **QServe** (2405.04532): 量化不确定性考虑
- **vAttention** (2405.04437): 动态资源管理启发

## 可行性评估
| 维度 | 评分 | 说明 |
|------|------|------|
| 创新性 | 5/5 | 多层不确定性量化在Agent中较新 |
| 可行性 | 4/5 | MC Dropout成熟，但多层传播需验证 |
| 影响力 | 4/5 | 可提升系统可靠性和可解释性 |

## 预期效果
- 软标注包含置信区间，更可靠
- 高不确定性样本自动转API，准确率提升
- 提供可解释的不确定性分析

## 下一步
- 实现MC Dropout采样
- 设计不确定性聚合策略
- 验证不确定性校准效果
