# 实验9 三个版本的 Prompt 与配置快照

- prompt-v2.txt：实验8集成版本的 Prompt（基线），每个知识点最多 2 个任务、不要求每日缓冲。
- prompt-v3.txt：第一轮，增加推荐任务数与每日负荷目标（80%），修正示例密度，强化标题规则。
- prompt-v4.txt：第二轮，先每点一个任务、再补最薄弱点，增加输出前自检清单。

运行参数（三个版本相同）：模型 deepseek-chat（接口返回 deepseek-flash），temperature 0.3，
max_tokens 2000，单次超时 45 秒，最多修复 1 次，价格按输入 2 元/百万 Token、输出 8 元/百万 Token 估算。

版本切换：
    python3 -m app.tools.exp9_eval --tag baseline --versions v2
    python3 -m app.tools.exp9_eval --tag iter1 --versions v3
    python3 -m app.tools.exp9_eval --tag iter2 --versions v4

三个版本共用同一测试集 backend/eval/exp9_cases.jsonl 与同一检查器 app/tools/exp9_checks.py；
v4 的额外程序校验见 app/planning/validator.py 的 strict 模式，降级路径见 app/planning/generator.py。
