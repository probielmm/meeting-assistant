"""
音频录音线程 - 使用sounddevice后台采集音频
对新版本Python支持更好，更容易安装
"""
import numpy as np
import sounddevice as sd
from PyQt6.QtCore import QThread, pyqtSignal


class AudioRecorderThread(QThread):
    """后台录音线程，持续输出音频块"""
    new_audio_chunk = pyqtSignal(np.ndarray)  # 信号：输出新的音频块

    def __init__(self, sample_rate: int = 16000, chunk_size: int = 16000 * 2):
        super().__init__()
        self.running = True
        self.sample_rate = sample_rate    # Whisper要求16kHz
        self.chunk_size = chunk_size      # 每个chunk大小，默认2秒

    def callback(self, indata, frames, time, status):
        """sounddevice回调，收到新音频块"""
        if status:
            print(f"Audio status: {status}")
        # indata shape: (chunk_size, 1 channels)
        audio_array = indata[:, 0].astype(np.float32)
        self.new_audio_chunk.emit(audio_array)

    def run(self):
        """线程主函数"""
        # 打开输入流
        with sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            blocksize=self.chunk_size,
            callback=self.callback
        ):
            while self.running:
                sd.sleep(10)  # 休眠10ms，让出CPU

    def stop(self):
        """停止录音"""
        self.running = False
