# Idea 2: 资源感知的动态模型切换 (ResSwitch)

## 核心思想
根据输入复杂度、当前系统负载和成本约束，动态决策使用本地7B模型还是API服务。

## 技术方案

### 决策框架
```python
def routing_decision(text, system_load, budget_remaining):
    # 1. 复杂度评估
    complexity = assess_complexity(text)  # 长度、噪声度、方面数
    
    # 2. 本地模型置信度预估
    local_conf = predict_local_confidence(text)
    
    # 3. 成本-效益决策
    if complexity > threshold_high and budget_remaining > cost_api:
        return "API"  # 复杂样本用API
    elif local_conf > threshold_conf:
        return "LOCAL"  # 简单且本地有信心
    elif system_load < threshold_load:
        return "LOCAL_ENSEMBLE"  # 本地多次采样
    else:
        return "API"  # 默认回退
```

### 创新点
1. **轻量级复杂度评估器**: 基于规则+小模型的混合评估
2. **置信度预估网络**: 预测本地模型对当前输入的置信度
3. **在线学习路由策略**: 根据实际反馈优化路由决策

### 关键组件

**复杂度评估器 (TinyBERT规模)**
```
输入: 原始评论
特征: 长度、特殊符号比例、语言混合度、方面词数量
输出: 复杂度分数 (0-1)
```

**置信度预估器**
- 利用本地模型的隐藏层状态
- 训练一个小型MLP预测置信度
- 在线更新以适应数据分布变化

## 文献支撑
- **vLLM** (2309.06180): 高效推理调度启发
- **TinyBERT** (Jiao et al. 2020): 轻量级模型设计
- **Multi-LLM Agent** (ACL 2024): 多模型协同

## 可行性评估
| 维度 | 评分 | 说明 |
|------|------|------|
| 创新性 | 3/5 | 模型路由已有研究，但结合资源感知较新 |
| 可行性 | 5/5 | 各组件技术成熟，易于实现 |
| 影响力 | 4/5 | 实际部署价值高，成本优化显著 |

## 预期收益
- 成本降低 30-50%（相比全API方案）
- 延迟降低 40%（简单样本走本地）
- 准确率保持 95%+（复杂样本用API）

## 下一步
- 收集路由决策训练数据
- 实现复杂度评估器
- 设计在线学习机制
