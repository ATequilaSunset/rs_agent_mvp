# 阈值自适应地标子图筛选 v3

小图原v1全图直答，大图采用Exp2-v3独立地标定位及原v1子图回答；阈值15/200不变。

独立的完整推理验证。沿用已完成50/50定位的v3 primary的冻结参照子任务和v1原始最终回答提示，重新执行真实定位，不复用已评分的地标ID，不接触Gold直到生成完成。E、双向关联V、模型、seed、thinking、预算和阈值与v1一致。

历史对照为 [exp3_adaptive_threshold](../exp3_adaptive_threshold/)，全图基线使用v1 Exp1的已有50题结果，未重新生成Exp1。

运行：

    /data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp3_adaptive_threshold_v3/run.py --dry-run
    /data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp3_adaptive_threshold_v3/run.py

输出保存于 wrj_results/exp3_adaptive_threshold_v3/<run_id>/。若大图无法从受支持语法提取参照，明确延期，不猜测或回退。
