"""
配置持久化存储
"""
import json
import os
from typing import Optional, Dict


class Settings:
    def __init__(self, config_file: str = "config.json"):
        self.config_file = config_file
        self.data = {
            "api_url": "",
            "api_key": "",
            "model_name": "claude-sonnet-4-6",
            "whisper_model_path": "models/medium-q5_0.bin"
        }
        self.load()

    def load(self):
        """从文件加载配置"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)
                    self.data.update(loaded)
            except Exception:
                pass

    def save(self):
        """保存配置到文件"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"保存配置失败: {e}")

    @property
    def api_url(self) -> str:
        return self.data.get("api_url", "")

    @api_url.setter
    def api_url(self, value: str):
        self.data["api_url"] = value
        self.save()

    @property
    def api_key(self) -> str:
        return self.data.get("api_key", "")

    @api_key.setter
    def api_key(self, value: str):
        self.data["api_key"] = value
        self.save()

    @property
    def model_name(self) -> str:
        return self.data.get("model_name", "claude-sonnet-4-6")

    @model_name.setter
    def model_name(self, value: str):
        self.data["model_name"] = value
        self.save()

    @property
    def whisper_model_path(self) -> str:
        return self.data.get("whisper_model_path", "models/medium-q5_0.bin")

    @whisper_model_path.setter
    def whisper_model_path(self, value: str):
        self.data["whisper_model_path"] = value
        self.save()

    def is_config_valid(self) -> bool:
        """检查配置是否完整
        对于openai-whisper，如果模型已经下载在缓存，路径可以不存在
        只要API配置完整就算有效
        """
        # API配置必须完整
        if not bool(self.api_url and self.api_key and self.model_name):
            return False
        # Whisper路径：如果路径为空或者文件存在就算有效
        # openai-whisper会自动加载缓存中的模型，不需要本地文件存在
        if not self.whisper_model_path:
            return True
        # 如果指定了路径，文件必须存在
        return os.path.exists(self.whisper_model_path) or self.whisper_model_path == "models/medium-q5_0.bin"
