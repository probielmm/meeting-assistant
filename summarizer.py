"""
大模型增量总结
支持兼容OpenAI API格式的服务（Anthropic Claude、OpenAI、公司内部部署模型都可用）
"""
import json
import requests
from typing import Optional


class IncrementalSummarizer:
    """
    增量会议总结器
    每新增一段文字，更新总结
    """

    def __init__(self, api_url: str, api_key: str, model_name: str):
        self.api_url = api_url
        self.api_key = api_key
        self.model_name = model_name
        self.current_summary = ""
        self.full_text = ""

    def reset(self):
        """重置，准备新会议"""
        self.current_summary = ""
        self.full_text = ""

    def add_segment(self, new_text: str) -> str:
        """
        新增文字段，更新总结
        """
        self.full_text += new_text + "\n"

        if not self.current_summary:
            # 第一次总结
            prompt = self._get_initial_prompt(new_text)
        else:
            # 增量更新总结
            prompt = self._get_incremental_prompt(new_text)

        self.current_summary = self._call_llm(prompt)
        return self.current_summary

    def finalize(self) -> str:
        """
        会议结束，生成最终结构化会议纪要
        """
        prompt = f"""会议已经结束，请基于以下会议讨论内容，整理出一份完整、结构化的会议纪要。

请按照以下格式输出：

# 会议纪要

## 会议主题
...（概括会议讨论的主题）

## 讨论议题
列出本次会议讨论的主要议题

## 达成共识的结论
已确定的决策、接口设计、规范等

## 待确认问题
列出需要后续确认的问题

## 下一步行动
需要谁做什么，截止时间

---

## 完整会议内容：
{self.full_text}

请输出整理好的会议纪要（Markdown格式）：
"""
        return self._call_llm(prompt)

    def _get_initial_prompt(self, first_text: str) -> str:
        return f"""这是会议刚开始，请对以下会议内容做一个简短总结。

内容：
{first_text}

请输出总结：
"""

    def _get_incremental_prompt(self, new_text: str) -> str:
        return f"""请基于我之前的会议总结，结合新增的会议内容，输出更新后的完整会议总结。

## 当前总结：
{self.current_summary}

## 新增内容：
{new_text}

请更新总结：
- 保留已讨论确定的要点
- 将新内容整合到合适位置
- 保持简洁清晰
- 控制在1000字以内
"""

    def _call_llm(self, prompt: str) -> str:
        """
        调用大模型API
        支持兼容OpenAI API格式的服务
        """
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        data = {
            "model": self.model_name,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 2000,
            "temperature": 0.3
        }

        try:
            response = requests.post(
                self.api_url,
                headers=headers,
                json=data,
                timeout=120
            )
            response.raise_for_status()
            result = response.json()

            # 兼容OpenAI格式和Anthropic格式
            if "choices" in result:
                # OpenAI格式
                return result["choices"][0]["message"]["content"].strip()
            elif "content" in result:
                # Anthropic格式
                return result["content"][0]["text"].strip()
            else:
                # 尝试通用提取
                if isinstance(result, dict):
                    first_key = next(iter(result.keys()))
                    if isinstance(result[first_key], str):
                        return result[first_key]
                return str(result)

        except Exception as e:
            return f"调用API失败: {str(e)}\n\n请检查API配置。"

    def get_current_summary(self) -> str:
        """获取当前总结"""
        return self.current_summary
