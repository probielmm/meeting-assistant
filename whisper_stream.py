"""
Whisper 流式语音识别封装
使用 openai-whisper，自动复用已下载的模型
滑动窗口增量识别，每次只识别最新一段，永远不会变慢
"""
import numpy as np
import whisper
import time


class WhisperStreamRecognizer:
    """流式语音识别器，滑动窗口增量识别"""

    def __init__(self, model_path: str = None, language: str = "zh"):
        """
        model_path 可以留空，openai-whisper会自动使用缓存中的medium模型
        如果model_path指定了，会尝试加载指定路径的模型
        """
        self.language = language

        # 加载模型，如果已经下载过会自动从缓存加载
        print(f"Loading Whisper model...")
        try:
            if model_path and model_path.strip():
                # 尝试加载指定路径的模型
                import os
                if os.path.exists(model_path):
                    self.whisper = whisper.load_model(model_path)
                else:
                    # 文件不存在，尝试当作模型名加载，最后 fallback 到 medium
                    try:
                        self.whisper = whisper.load_model(model_path)
                    except:
                        print(f"Model {model_path} not found, falling back to 'medium'")
                        self.whisper = whisper.load_model("medium")
            else:
                self.whisper = whisper.load_model("medium")
        except Exception as e:
            print(f"Failed to load specified model, falling back to 'medium': {e}")
            self.whisper = whisper.load_model("medium")
        print("Whisper model loaded.")

        # 音频缓冲区 - 只保留最近 30 秒，避免识别越来越慢
        self.max_window_seconds = 30
        self.sample_rate = 16000  # Whisper 固定采样率
        self.buffer = np.array([], dtype=np.float32)

        # 完整文本累积
        self.full_text = ""
        # 上一次识别时间，控制识别频率避免卡住
        self.last_transcribe_time = time.time()
        # 最小识别间隔（秒），太短会卡住
        self.min_interval = 3.0

    def add_audio_chunk(self, audio_chunk: np.ndarray) -> str:
        """
        添加音频块，返回最新识别出的文字增量
        - 滑动窗口：只保留最近 30 秒音频，每次识别时间固定
        - 控制频率：至少间隔 3 秒才识别，避免频繁占用CPU
        """
        # 累积到缓冲区
        self.buffer = np.concatenate([self.buffer, audio_chunk])

        # 滑动窗口：只保留最近 N 秒，保证每次识别时间不会越来越长
        max_samples = self.max_window_seconds * self.sample_rate
        if len(self.buffer) > max_samples:
            self.buffer = self.buffer[-max_samples:]

        # 控制识别频率：至少间隔 min_interval 秒才重新识别
        now = time.time()
        if now - self.last_transcribe_time < self.min_interval:
            return ""  # 间隔太短，这次不识别，等下一块

        self.last_transcribe_time = now

        # 识别当前窗口（只需要识别30秒，永远很快）
        result = self.whisper.transcribe(
            self.buffer,
            language=self.language,
            verbose=False
        )

        # 获取本次窗口完整文本
        window_text = "".join([segment["text"].strip() for segment in result["segments"]])
        window_text = window_text.strip()

        # 简单增量匹配：找出新增的部分
        # 因为是滑动窗口，只需要和已有文本比较后缀
        if not self.full_text:
            # 第一段直接全部添加
            self.full_text = window_text
            return window_text
        elif len(window_text) > 0:
            # 找最长公共前缀，新增部分就是后缀
            common_len = 0
            max_common = min(len(self.full_text), len(window_text))
            while common_len < max_common and self.full_text.endswith(window_text[:common_len+1]):
                common_len += 1
            if common_len < len(window_text):
                new_part = window_text[common_len:]
                self.full_text += new_part
                return new_part.strip()

        return ""

    def get_full_transcript(self) -> str:
        """获取完整转录文本
        录音停止后做一次最终识别，保证最后一段完整输出
        """
        if len(self.buffer) > 0:
            result = self.whisper.transcribe(
                self.buffer,
                language=self.language,
                verbose=False
            )
            window_text = "".join([segment["text"].strip() for segment in result["segments"]])
            window_text = window_text.strip()
            if window_text:
                common_len = 0
                max_common = min(len(self.full_text), len(window_text))
                while common_len < max_common and self.full_text.endswith(window_text[:common_len+1]):
                    common_len += 1
                if common_len < len(window_text):
                    new_part = window_text[common_len:]
                    self.full_text += new_part

        return self.full_text.strip()

    def reset(self):
        """重置识别器，准备新会议"""
        self.buffer = np.array([], dtype=np.float32)
        self.full_text = ""
        self.last_transcribe_time = time.time()
