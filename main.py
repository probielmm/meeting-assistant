#!/usr/bin/env python3
"""
Meeting Assistant - 实时会议纪要助手
实时录音 → 本地Whisper识别 → API大模型总结 → 自动产出会议纪要
支持导入已有的音频文件直接处理
支持导入文本文件直接整理纪要
自动将繁体转换为简体中文
"""
import sys
import os
# Add ffmpeg to PATH
# Search order:
# 1. models/ directory (where all extra binaries are stored)
# 2. Current directory (where .exe is located)
# 3. Fallback to local installation path
if getattr(sys, 'frozen', False):
    # Running as PyInstaller bundle
    exe_dir = os.path.dirname(sys.executable)
    models_dir = os.path.join(exe_dir, "models")
    os.environ["PATH"] += os.pathsep + models_dir
    os.environ["PATH"] += os.pathsep + exe_dir
# Add local ffmpeg path as fallback
os.environ["PATH"] += os.pathsep + r"D:\Soft\壹印\yiyin\resources\app\node_modules\@ffmpeg-installer\win32-x64"

from datetime import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QSplitter, QTextEdit,
    QPushButton, QVBoxLayout, QHBoxLayout, QWidget,
    QStatusBar, QMenuBar, QMenu, QMessageBox, QFileDialog,
    QProgressBar
)
# 繁体转简体
try:
    from opencc import OpenCC
    cc = OpenCC('tw2sp')  # 繁体转简体
    def to_simplified(text):
        return cc.convert(text)
except ImportError:
    # 如果没装opencc，直接返回原文本
    def to_simplified(text):
        return text
from PyQt6.QtCore import Qt, pyqtSignal, QThread
from PyQt6.QtGui import QAction
import numpy as np
import whisper

from audio_recorder import AudioRecorderThread
from whisper_stream import WhisperStreamRecognizer
from summarizer import IncrementalSummarizer
from settings import Settings
from config_dialog import ConfigDialog


class MainWindow(QMainWindow):
    # 信号
    new_transcript_signal = pyqtSignal(str)
    new_summary_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int, str)  # 进度百分比，状态文字
    init_done = pyqtSignal(bool, str)  # 初始化完成：成功?, 错误信息

    def __init__(self):
        super().__init__()
        self.settings = Settings()

        # 组件
        self.whisper = None
        self.summarizer = None
        self.recorder_thread = None
        self.process_thread = None
        self.recognize_thread = None  # 后台识别线程
        self.init_thread = None  # 后台初始化线程
        self.text_processor = None  # 文本导入线程 - 保持引用避免GC回收
        self.final_processor = None  # 最终补全+纪要线程 - 保持引用避免GC回收
        self.final_summary_thread = None  # 最终总结线程 - 保持引用避免GC回收

        # 状态
        self.is_recording = False
        self.is_processing = False
        self.full_transcript = ""
        self.current_summary = ""

        self.setup_ui()
        self.setup_menu()
        self.start_initialize()

    def setup_ui(self):
        """搭建界面"""
        self.setWindowTitle("会议纪要助手 - Meeting Assistant")
        self.resize(1280, 800)

        # 左右分割
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # 左侧：实时转录
        self.transcript_edit = QTextEdit()
        self.transcript_edit.setReadOnly(True)
        self.transcript_edit.setPlaceholderText("左侧：语音识别文字实时显示...\n\n点击下方「开始录音」开始会议记录，或菜单 → 文件 → 导入音频/文本")
        splitter.addWidget(self.transcript_edit)
        splitter.setStretchFactor(0, 1)

        # 右侧：实时总结
        self.summary_edit = QTextEdit()
        self.summary_edit.setReadOnly(True)
        self.summary_edit.setPlaceholderText("右侧：会议总结实时更新...\n\n语音识别积累一定内容后自动更新总结")
        splitter.addWidget(self.summary_edit)
        splitter.setStretchFactor(1, 1)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(True)

        # 底部按钮
        self.start_btn = QPushButton("开始录音")
        self.stop_btn = QPushButton("停止录音")
        self.save_btn = QPushButton("保存纪要")

        self.stop_btn.setEnabled(False)
        self.save_btn.setEnabled(False)

        # 连接按钮事件
        self.start_btn.clicked.connect(self.start_recording)
        self.stop_btn.clicked.connect(self.stop_recording)
        self.save_btn.clicked.connect(self.save_files)

        # 按钮布局
        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.start_btn)
        btn_layout.addWidget(self.stop_btn)
        btn_layout.addWidget(self.save_btn)

        # 主布局
        main_layout = QVBoxLayout()
        main_layout.addWidget(splitter)
        main_layout.addWidget(self.progress_bar)
        main_layout.addLayout(btn_layout)

        container = QWidget()
        container.setLayout(main_layout)
        self.setCentralWidget(container)

        # 状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # 连接信号
        self.new_transcript_signal.connect(self.on_new_transcript)
        self.new_summary_signal.connect(self.on_new_summary)
        self.error_signal.connect(self.on_error)
        self.progress_signal.connect(self.on_progress)

    def setup_menu(self):
        """搭建菜单栏"""
        menubar = self.menuBar()

        # 文件菜单
        file_menu = menubar.addMenu("文件")

        open_audio_action = QAction("导入音频文件", self)
        open_audio_action.triggered.connect(self.open_audio_file)
        file_menu.addAction(open_audio_action)

        open_text_action = QAction("导入文本文件", self)
        open_text_action.triggered.connect(self.open_text_file)
        file_menu.addAction(open_text_action)

        file_menu.addSeparator()

        settings_action = QAction("设置", self)
        settings_action.triggered.connect(self.open_settings)
        file_menu.addAction(settings_action)

        file_menu.addSeparator()

        exit_action = QAction("退出", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # 帮助菜单
        help_menu = menubar.addMenu("帮助")
        about_action = QAction("关于", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def start_initialize(self):
        """后台线程初始化组件，不卡住启动界面"""
        if not self.settings.is_config_valid():
            self.status_bar.showMessage("请先在 设置 中配置API和Whisper模型路径")
            return

        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_bar.showMessage("正在加载模型...")

        class InitThread(QThread):
            done = pyqtSignal(bool, str, object, object)  # 成功?, 错误信息, whisper, summarizer
            def __init__(self, settings):
                super().__init__()
                self.settings = settings

            def run(self):
                try:
                    whisper = WhisperStreamRecognizer(
                        self.settings.whisper_model_path,
                        language="zh"
                    )
                    summarizer = IncrementalSummarizer(
                        self.settings.api_url,
                        self.settings.api_key,
                        self.settings.model_name
                    )
                    self.done.emit(True, "", whisper, summarizer)
                except Exception as e:
                    self.done.emit(False, str(e), None, None)

        self.init_thread = InitThread(self.settings)
        self.init_thread.done.connect(self.on_init_done)
        self.init_thread.start()

    def on_init_done(self, success: bool, error_msg: str, whisper, summarizer):
        """初始化完成回调"""
        self.progress_bar.setVisible(False)

        if success:
            # 直接用后台创建好的实例，不需要重复加载
            self.whisper = whisper
            self.summarizer = summarizer
            self.status_bar.showMessage("就绪，点击开始录音开始记录，或导入音频/文本")
        else:
            self.status_bar.showMessage(f"初始化失败: {error_msg}")
            QMessageBox.warning(self, "初始化失败",
                              f"无法初始化组件:\n{error_msg}\n\n请检查配置文件路径是否正确。")

        self.init_thread = None

    def open_settings(self):
        """打开设置对话框"""
        dialog = ConfigDialog(self.settings, self)
        if dialog.exec():
            # 配置改变后重新异步初始化
            self.start_initialize()

    def open_audio_file(self):
        """打开并导入音频文件"""
        if self.is_recording or self.is_processing:
            QMessageBox.warning(self, "忙", "当前正在处理，请等待完成")
            return

        if not self.whisper or not self.summarizer:
            QMessageBox.warning(self, "未就绪", "请先完成配置并确认初始化成功")
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "打开音频文件",
            "",
            "音频文件 (*.m4a *.mp3 *.wav *.flac *.ogg *.aac);;所有文件 (*)"
        )

        if not file_path:
            return

        # 清空内容
        self.full_transcript = ""
        self.current_summary = ""
        self.transcript_edit.clear()
        self.summary_edit.clear()
        self.whisper.reset()
        self.summarizer.reset()

        # 启动后台处理线程
        self.is_processing = True
        self.start_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_bar.showMessage(f"正在加载音频: {os.path.basename(file_path)}...")

        # 复用主界面已加载的 Whisper 模型，避免重复加载浪费时间
        self.process_thread = AudioFileProcessor(file_path, self.whisper.whisper)
        self.process_thread.progress_update.connect(self.on_audio_progress)
        self.process_thread.transcript_ready.connect(self.on_audio_complete)
        self.process_thread.finished.connect(self.on_process_finished)
        self.process_thread.start()

    def on_audio_progress(self, data):
        """音频处理进度更新"""
        progress = data["progress"]
        current_text = to_simplified(data["current_text"])
        # 直接更新进度条，不需要再中转一层信号
        self.progress_bar.setValue(progress)
        self.progress_bar.setFormat(f"识别中: {progress}%")

        if current_text:
            self.full_transcript += current_text + "\n"
            self.new_transcript_signal.emit(current_text)

            # 积累足够文字再总结
            if len(self.full_transcript) > 200 and len(current_text) > 20:
                summary = to_simplified(self.summarizer.add_segment(current_text))
                self.current_summary = summary
                self.new_summary_signal.emit(summary)

    def on_audio_complete(self, result):
        """音频全部识别完成"""
        full_text = result["full_text"]
        self.full_transcript = full_text

        # 自动保存转录到本地（按日期分类）
        if len(full_text.strip()) > 0:
            today = datetime.now().strftime("%Y%m%d")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_dir = os.path.join("output", today)
            records_dir = os.path.join(base_dir, "records")
            os.makedirs(records_dir, exist_ok=True)
            auto_save_file = os.path.join(records_dir, f"transcript_{timestamp}.txt")
            try:
                with open(auto_save_file, 'w', encoding='utf-8') as f:
                    f.write(full_text)
                self.status_bar.showMessage(f"转录已自动保存到: {auto_save_file}")
            except Exception:
                pass  # 自动保存失败不影响流程

        # 生成最终结构化纪要 - 在后台线程做API调用
        if self.summarizer and len(self.full_transcript) > 0:
            self.progress_signal.emit(100, "正在生成会议纪要...")
            self.final_summary_thread = FinalSummaryProcessor(self.summarizer, self.full_transcript)
            self.final_summary_thread.summary_done.connect(self.on_final_summary_done)
            self.final_summary_thread.finished.connect(self.on_final_summary_finished)
            self.final_summary_thread.start()

    def on_final_summary_done(self, final_minutes):
        """最终纪要生成完成"""
        final_minutes = to_simplified(final_minutes)
        self.current_summary = final_minutes
        self.new_summary_signal.emit(final_minutes)

    def on_final_summary_finished(self):
        """最终总结线程完成，释放引用"""
        self.progress_bar.setVisible(False)
        self.final_summary_thread = None
        self.is_processing = False
        self.start_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self.status_bar.showMessage("完成！会议纪要已生成，点击保存")

    def on_process_finished(self):
        """处理完成"""
        self.process_thread = None
        # 不在这里结束，因为还有最终总结在后台生成，由 on_final_summary_finished 更新状态

    def open_text_file(self):
        """打开并导入文本文件（已经转录好的文字，直接整理纪要）"""
        if self.is_recording or self.is_processing:
            QMessageBox.warning(self, "忙", "当前正在处理，请等待完成")
            return

        if not self.summarizer:
            QMessageBox.warning(self, "未就绪", "请先完成配置并确认初始化成功")
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "打开文本文件",
            "",
            "文本文件 (*.txt *.md);;所有文件 (*)"
        )

        if not file_path:
            return

        # 清空内容
        self.full_transcript = ""
        self.current_summary = ""
        self.transcript_edit.clear()
        self.summary_edit.clear()
        self.summarizer.reset()

        # 启动后台处理 - 保存引用避免GC回收
        self.is_processing = True
        self.start_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_bar.showMessage(f"正在读取: {os.path.basename(file_path)}...")

        self.text_processor = TextFileProcessor(file_path, self.summarizer)
        self.text_processor.progress_update.connect(self.on_text_progress)
        self.text_processor.process_done.connect(self.on_text_done)
        self.text_processor.error_occurred.connect(self.on_process_error)
        self.text_processor.finished.connect(self.on_text_processor_finished)
        self.text_processor.start()

    def on_text_progress(self, progress: int, text: str, content: str):
        """文本处理进度更新"""
        self.progress_bar.setValue(progress)
        self.progress_bar.setFormat(f"{text} {progress}%")
        if content:
            content = to_simplified(content)
            self.full_transcript = content
            self.new_transcript_signal.emit(content)

    def on_progress(self, value: int, text: str):
        """更新进度条"""
        self.progress_bar.setValue(value)
        if text:
            # 手动设置完整格式，避免Qt自动重复百分比
            self.progress_bar.setFormat(f"{text} {value}%")

    def start_recording(self):
        """开始录音"""
        if not self.whisper or not self.summarizer:
            QMessageBox.warning(self, "未就绪", "请先完成配置并确认初始化成功")
            return

        # 如果有之前的线程还在，先停止
        if self.recognize_thread:
            self.recognize_thread.stop()
            self.recognize_thread.wait()
        if self.recorder_thread:
            self.recorder_thread.stop()
            self.recorder_thread.wait()

        # 清空内容
        self.full_transcript = ""
        self.current_summary = ""
        self.transcript_edit.clear()
        self.summary_edit.clear()

        # 重置组件
        self.whisper.reset()
        self.summarizer.reset()

        # 重置识别线程
        self.recognize_thread = RealtimeRecognizeThread(self.whisper)
        self.recognize_thread.new_text_ready.connect(self.on_realtime_text)
        self.recognize_thread.start()

        # 启动录音线程
        self.recorder_thread = AudioRecorderThread()
        self.recorder_thread.new_audio_chunk.connect(self.recognize_thread.add_chunk)
        self.recorder_thread.start()

        self.is_recording = True
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.save_btn.setEnabled(False)
        self.status_bar.showMessage("录音中... 左侧实时显示语音识别结果")

    def process_audio(self, audio_chunk):
        """处理音频块 - 已移到后台识别线程，这里不再使用"""
        pass

    def on_realtime_text(self, new_text):
        """后台识别完成，收到新文字"""
        if not new_text:
            return

        new_text = to_simplified(new_text)
        self.full_transcript += new_text + "\n"
        self.new_transcript_signal.emit(new_text)

        # 积累足够文字再总结（避免频繁调用API）
        if len(self.full_transcript) > 200 and len(new_text) > 20:
            summary = to_simplified(self.summarizer.add_segment(new_text))
            self.current_summary = summary
            self.new_summary_signal.emit(summary)

    def on_new_transcript(self, new_text):
        """更新转录显示"""
        cursor = self.transcript_edit.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(new_text + "\n")
        self.transcript_edit.setTextCursor(cursor)

    def on_new_summary(self, summary):
        """更新总结显示"""
        self.summary_edit.setMarkdown(summary)

    def stop_recording(self):
        """停止录音"""
        # 先停止录音线程（很快退出）
        if self.recorder_thread:
            self.recorder_thread.stop()
            self.recorder_thread.wait()
            self.recorder_thread = None

        self.is_recording = False
        self.stop_btn.setEnabled(False)
        self.status_bar.showMessage("正在完成最后的识别...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(100)

        # 停止识别线程，异步等待退出，不卡住主线程
        if self.recognize_thread:
            self.recognize_thread.stop()
            # 连接 finished 信号，等线程自己退出后再继续处理
            self.recognize_thread.finished.connect(self._on_recognize_stopped)
            # 不用在这里 wait，让主线程继续响应界面


    def on_text_done(self, full_text: str, final_summary: str):
        """文本处理完成"""
        full_text = to_simplified(full_text)
        final_summary = to_simplified(final_summary)
        self.full_transcript = full_text
        self.current_summary = final_summary
        self.new_transcript_signal.emit(full_text)
        self.new_summary_signal.emit(final_summary)

        # 更新界面状态
        self.is_processing = False
        self.progress_bar.setVisible(False)
        self.start_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self.status_bar.showMessage("完成！会议纪要已生成，点击保存")

    def on_process_error(self, error_msg: str):
        """处理错误"""
        QMessageBox.critical(self, "处理失败", f"无法处理文件:\n{error_msg}")
        self.progress_bar.setValue(0)
        self.is_processing = False
        self.start_btn.setEnabled(True)
        self.save_btn.setEnabled(False)
        self.progress_bar.setVisible(False)

    def on_text_processor_finished(self):
        """文本处理完成，释放引用"""
        self.text_processor = None

    def on_final_completion_done(self, full_text: str, final_minutes: str):
        """补全识别完成 + 纪要生成完成"""
        # 更新完整文本
        current_len = len(self.full_transcript.strip())
        new_len = len(full_text.strip())
        if new_len > current_len:
            new_text = full_text[current_len:].strip()
            if new_text:
                new_text = to_simplified(new_text)
                self.full_transcript += new_text + "\n"
                self.new_transcript_signal.emit(new_text)

        final_minutes = to_simplified(final_minutes)
        self.current_summary = final_minutes
        self.new_summary_signal.emit(final_minutes)

        # 自动保存转录（按日期分类）
        if len(self.full_transcript.strip()) > 0:
            today = datetime.now().strftime("%Y%m%d")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_dir = os.path.join("output", today)
            records_dir = os.path.join(base_dir, "records")
            os.makedirs(records_dir, exist_ok=True)
            auto_save_file = os.path.join(records_dir, f"transcript_{timestamp}.txt")
            try:
                with open(auto_save_file, 'w', encoding='utf-8') as f:
                    f.write(self.full_transcript)
            except Exception:
                pass

        self.progress_bar.setVisible(False)
        self.status_bar.showMessage("完成！会议纪要已生成，点击保存")

    def on_final_processor_finished(self):
        """最终处理完成，释放引用"""
        self.final_processor = None

        # 生成最终结构化纪要 - 在后台线程做API调用
        if self.summarizer and len(self.full_transcript) > 0:
            self.status_bar.showMessage("正在生成最终会议纪要...")
            self.progress_bar.setVisible(True)
            self.progress_bar.setValue(100)
            self.progress_signal.emit(100, "正在生成会议纪要...")
            self.final_summary_thread = FinalSummaryProcessor(self.summarizer, self.full_transcript)
            self.final_summary_thread.summary_done.connect(self.on_final_summary_done)
            self.final_summary_thread.finished.connect(self.on_final_summary_finished)
            self.final_summary_thread.start()

    def save_files(self):
        """保存转录和纪要文件
        按日期分类保存: output/日期/records/  和  output/日期/minutes/
        """
        if not self.full_transcript:
            QMessageBox.information(self, "提示", "没有内容可保存")
            return

        today = datetime.now().strftime("%Y%m%d")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 创建目录结构
        base_dir = os.path.join("output", today)
        records_dir = os.path.join(base_dir, "records")
        minutes_dir = os.path.join(base_dir, "minutes")

        try:
            os.makedirs(records_dir, exist_ok=True)
            os.makedirs(minutes_dir, exist_ok=True)

            transcript_file = os.path.join(records_dir, f"transcript_{timestamp}.md")
            minutes_file = os.path.join(minutes_dir, f"meeting_{timestamp}_minutes.md")

            # 保存完整转录
            with open(transcript_file, 'w', encoding='utf-8') as f:
                f.write(self.full_transcript)

            # 保存会议纪要
            with open(minutes_file, 'w', encoding='utf-8') as f:
                f.write(self.current_summary)

            QMessageBox.information(
                self,
                "保存成功",
                f"文件已保存:\n• {transcript_file}\n• {minutes_file}"
            )
            self.status_bar.showMessage(f"已保存到 {transcript_file} 和 {minutes_file}")
        except Exception as e:
            QMessageBox.critical(self, "保存失败", f"保存文件失败:\n{str(e)}")

    def on_error(self, error_msg):
        """错误处理"""
        QMessageBox.critical(self, "错误", error_msg)

    def show_about(self):
        """关于对话框"""
        QMessageBox.about(self, "关于 Meeting Assistant", """
<b>Meeting Assistant</b> - 实时会议纪要助手

功能：
• 本地实时录音语音转文字（Whisper）
• 导入已有音频文件直接处理
• 导入文本文件直接整理纪要
• 大模型自动增量总结
• 会议结束直接产出结构化会议纪要
• 自动保存转录文件，方便下次再整理

特点：
• 音频本地处理，隐私安全
• 支持公司内部API部署
• 单exe可执行文件，双击即用
        """)

    def closeEvent(self, event):
        """窗口关闭事件 - 确保所有线程都正确退出，避免 QThread 销毁警告"""
        # 停止录音线程
        if self.recorder_thread:
            self.recorder_thread.stop()
            self.recorder_thread.wait()
            self.recorder_thread = None

        # 停止识别线程
        if self.recognize_thread:
            self.recognize_thread.stop()
            self.recognize_thread.wait()
            self.recognize_thread = None

        # 停止文件处理线程
        if self.process_thread:
            self.process_thread.quit()
            self.process_thread.wait()
            self.process_thread = None

        # 停止文本处理线程
        if self.text_processor:
            self.text_processor.quit()
            self.text_processor.wait()
            self.text_processor = None

        # 停止最终处理线程
        if self.final_processor:
            self.final_processor.quit()
            self.final_processor.wait()
            self.final_processor = None

        # 停止最终总结线程
        if self.final_summary_thread:
            self.final_summary_thread.quit()
            self.final_summary_thread.wait()
            self.final_summary_thread = None

        # 停止初始化线程
        if self.init_thread:
            self.init_thread.quit()
            self.init_thread.wait()
            self.init_thread = None

        # 现在可以安全关闭了
        event.accept()

    def _on_recognize_stopped(self):
        """识别线程已停止，继续完成最终处理"""
        # 清理识别线程引用
        if self.recognize_thread:
            self.recognize_thread.deleteLater()
            self.recognize_thread = None

        self.start_btn.setEnabled(True)
        self.save_btn.setEnabled(True)

        # 自动保存转录已经在最终补全后做了
        # 后台线程补全识别最后一段 + 生成最终纪要 - 保存引用避免GC回收
        self.status_bar.showMessage("正在生成最终会议纪要...")
        self.final_processor = FinalCompletionAndSummaryProcessor(self.whisper, self.summarizer, self.full_transcript)
        self.final_processor.completion_done.connect(self.on_final_completion_done)
        self.final_processor.finished.connect(self.on_final_processor_finished)
        self.final_processor.start()


class AudioFileProcessor(QThread):
    """后台线程处理音频文件，一次性识别，分段更新进度
    所有计算都在子线程，不卡住UI
    捕获Whisper输出到终端的进度，同步到GUI进度条
    """
    progress_update = pyqtSignal(dict)  # progress, current_text
    transcript_ready = pyqtSignal(dict)  # full_text
    finished = pyqtSignal()

    def __init__(self, file_path: str, whisper_model):
        super().__init__()
        self.file_path = file_path
        self.model = whisper_model  # 复用已加载的模型

    def run(self):
        import sys
        from io import StringIO

        # 保存原始stdout
        original_stdout = sys.stdout
        # 捕获输出
        captured_output = StringIO()
        sys.stdout = captured_output

        # 加载音频 - 只更新进度条状态，不输出文本到内容区
        self.progress_update.emit({
            "progress": 0,
            "current_text": ""
        })
        self.msleep(10)
        audio = whisper.load_audio(self.file_path)

        # 使用已加载的模型，不需要重新加载
        self.progress_update.emit({
            "progress": 5,
            "current_text": ""
        })
        self.msleep(10)

        # 开始识别前更新进度
        self.progress_update.emit({
            "progress": 10,
            "current_text": ""
        })
        self.msleep(10)

        # 需要定期检查捕获的输出提取进度
        import threading
        stop_flag = threading.Event()

        def monitor_progress():
            """监控输出，提取进度并发送到GUI，同时回显到终端"""
            last_pos = 0
            while not stop_flag.is_set():
                current_pos = captured_output.tell()
                if current_pos > last_pos:
                    captured_output.seek(last_pos)
                    new_output = captured_output.read()
                    last_pos = current_pos
                    # 将新输出原样打印到终端
                    original_stdout.write(new_output)
                    original_stdout.flush()
                    # 尝试提取进度百分比 (格式: "  5%|  ...")
                    import re
                    matches = re.findall(r'(\d+)%\|', new_output)
                    if matches:
                        percentage = int(matches[-1])
                        # 10% 留给准备阶段，实际解析占 10%-100%
                        gui_progress = 10 + int(percentage * 0.85)
                        self.progress_update.emit({
                            "progress": gui_progress,
                            "current_text": ""
                        })
                    else:
                        # 没找到百分比，尝试从segment时间估算进度
                        # verbose模式输出格式: [xx:xx.xxx --> xx:xx.xxx] 文字
                        # 找所有结束时间戳，最大的就是当前处理到的位置
                        timestamps = re.findall(r'-->\s+(\d+)\.(\d+)\]', new_output)
                        if timestamps:
                            try:
                                last_end = int(timestamps[-1][0]) + int(timestamps[-1][1]) / 1000
                                total_duration = len(audio) / whisper.audio.SAMPLE_RATE
                                if total_duration > 0:
                                    percentage = min(85, int(85 * last_end / total_duration))
                                    gui_progress = 10 + percentage
                                    self.progress_update.emit({
                                        "progress": gui_progress,
                                        "current_text": ""
                                    })
                            except:
                                pass
                self.msleep(100)  # 每100ms检查一次

        # 启动监控线程
        monitor_thread = threading.Thread(target=monitor_progress, daemon=True)
        monitor_thread.start()

        # 开始识别，verbose=True会输出进度/片段信息
        result = self.model.transcribe(audio, language="zh", verbose=True)

        # 停止监控
        stop_flag.set()
        monitor_thread.join()

        # 恢复stdout
        sys.stdout = original_stdout

        # 现在逐段输出识别文本到GUI界面，就像原来那样
        segments = result["segments"]
        total_segments = len(segments)
        full_text = ""

        # 从 95% 开始，最后 5% 输出文本
        for i, seg in enumerate(segments):
            text = to_simplified(seg["text"].strip())
            if text:
                full_text += text + "\n"
                # 输出文本到界面
                self.progress_update.emit({
                    "progress": 95 + int(5 * (i + 1) / total_segments),
                    "current_text": text
                })
                self.msleep(1)

        # 确保进度到100%
        self.progress_update.emit({
            "progress": 100,
            "current_text": ""
        })
        self.msleep(10)

        self.transcript_ready.emit({
            "full_text": full_text
        })
        self.finished.emit()


class RealtimeRecognizeThread(QThread):
    """实时录音后台识别线程 - Whisper识别不卡GUI主线程"""
    new_text_ready = pyqtSignal(str)

    def __init__(self, recognizer: WhisperStreamRecognizer):
        super().__init__()
        self.recognizer = recognizer
        self.running = True
        self.audio_queue = []

    def add_chunk(self, audio_chunk: np.ndarray):
        """添加新音频块到队列"""
        self.audio_queue.append(audio_chunk)

    def run(self):
        """后台循环处理"""
        while self.running:
            if len(self.audio_queue) > 0:
                # 合并所有队列中的音频
                if len(self.audio_queue) == 1:
                    audio_chunk = self.audio_queue[0]
                else:
                    audio_chunk = np.concatenate(self.audio_queue)
                self.audio_queue = []

                # 识别
                new_text = self.recognizer.add_audio_chunk(audio_chunk)
                if new_text:
                    self.new_text_ready.emit(new_text)

            # 休眠一下，降低CPU占用
            self.msleep(100)

    def stop(self):
        """停止识别"""
        self.running = False


class FinalCompletionAndSummaryProcessor(QThread):
    """后台线程：补全识别最后一段 + 生成最终会议纪要，全程不卡UI"""
    completion_done = pyqtSignal(str, str)  # full_text, final_minutes
    finished = pyqtSignal()

    def __init__(self, recognizer: WhisperStreamRecognizer, summarizer: IncrementalSummarizer, current_text: str):
        super().__init__()
        self.recognizer = recognizer
        self.summarizer = summarizer
        self.current_text = current_text

    def run(self):
        # 第一步：补全识别最后一段，得到完整文本
        full_text = self.recognizer.get_full_transcript()

        # 如果有新增内容，合并到最终文本
        if len(full_text.strip()) <= len(self.current_text.strip()):
            # 没新增，保持原文本
            full_text = self.current_text

        # 第二步：生成最终会议纪要
        final_minutes = self.summarizer.finalize()

        # 发射信号
        self.completion_done.emit(full_text, final_minutes)
        self.finished.emit()


class TextFileProcessor(QThread):
    """后台线程处理导入文本文件，不卡UI"""
    progress_update = pyqtSignal(int, str, str)  # progress, text, new_content
    process_done = pyqtSignal(str, str)  # full_text, final_summary
    error_occurred = pyqtSignal(str)  # error message
    finished = pyqtSignal()

    def __init__(self, file_path: str, summarizer: IncrementalSummarizer):
        super().__init__()
        self.file_path = file_path
        self.summarizer = summarizer

    def run(self):
        try:
            # 读取文件
            self.progress_update.emit(30, "正在读取文件", "")
            self.msleep(10)

            with open(self.file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            content = to_simplified(content)
            self.progress_update.emit(60, "正在整理总结", content)

            # 增量处理总结 - 按行分段
            lines = content.split('\n')
            buffer = ""
            total_lines = len(lines)
            current_summary = ""

            for i, line in enumerate(lines):
                buffer += line + "\n"
                if len(buffer) > 200 or i == total_lines - 1:
                    if len(buffer.strip()) > 20:
                        current_summary = self.summarizer.add_segment(buffer.strip())
                        progress = int(60 + 40 * (i+1) / total_lines)
                        self.progress_update.emit(progress, f"整理中 {progress}%", "")
                    buffer = ""
                    self.msleep(1)

            # 最终生成纪要
            final_minutes = self.summarizer.finalize()

            self.process_done.emit(content, final_minutes)
            self.progress_update.emit(100, "完成", "")

        except Exception as e:
            self.error_occurred.emit(str(e))

        self.finished.emit()


class FinalSummaryProcessor(QThread):
    """后台线程生成最终会议纪要，API调用不卡UI"""
    summary_done = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(self, summarizer: IncrementalSummarizer, full_text: str):
        super().__init__()
        self.summarizer = summarizer
        self.full_text = full_text

    def run(self):
        final_minutes = self.summarizer.finalize()
        self.summary_done.emit(final_minutes)
        self.finished.emit()


def main():
    import logging
    import traceback
    try:
        app = QApplication(sys.argv)
        window = MainWindow()
        window.show()
        sys.exit(app.exec())
    except Exception as e:
        # Write error to crash log file for debugging
        with open("crash.log", "w", encoding="utf-8") as f:
            f.write(f"Crash error: {str(e)}\n\n")
            f.write("Traceback:\n")
            f.write(traceback.format_exc())
        # Re-raise to let Windows also show error dialog
        raise


if __name__ == "__main__":
    main()
