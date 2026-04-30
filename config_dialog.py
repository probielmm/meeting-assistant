"""
设置对话框 - API配置
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit,
    QLabel, QPushButton, QFileDialog, QGroupBox
)
from PyQt6.QtCore import Qt
from settings import Settings


class ConfigDialog(QDialog):
    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("设置")
        self.setMinimumWidth(500)
        self.setup_ui()
        self.load_current_settings()

    def setup_ui(self):
        layout = QVBoxLayout()

        # API 配置组
        api_group = QGroupBox("大模型 API 配置")
        api_layout = QVBoxLayout()

        # API URL
        api_layout.addWidget(QLabel("API 地址:"))
        self.api_url_input = QLineEdit()
        self.api_url_input.setPlaceholderText("例如: https://api.anthropic.com/v1/messages 或公司内部API地址")
        api_layout.addWidget(self.api_url_input)

        # API Key
        api_layout.addWidget(QLabel("API Key / Token:"))
        self.api_key_input = QLineEdit()
        self.api_key_input.setPlaceholderText("请输入你的API密钥")
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        api_layout.addWidget(self.api_key_input)

        # 模型名称
        api_layout.addWidget(QLabel("模型名称:"))
        self.model_name_input = QLineEdit()
        self.model_name_input.setPlaceholderText("例如: claude-sonnet-4-6 或 gpt-4o")
        api_layout.addWidget(self.model_name_input)

        api_group.setLayout(api_layout)
        layout.addWidget(api_group)

        # Whisper 配置组
        whisper_group = QGroupBox("Whisper 语音识别模型")
        whisper_layout = QVBoxLayout()

        # 模型路径
        whisper_layout.addWidget(QLabel("模型文件路径:"))
        path_layout = QHBoxLayout()
        self.model_path_input = QLineEdit()
        self.model_path_input.setPlaceholderText("例如: models/medium-q5_0.bin")
        path_layout.addWidget(self.model_path_input)

        browse_btn = QPushButton("浏览...")
        browse_btn.clicked.connect(self.browse_model)
        path_layout.addWidget(browse_btn)

        whisper_layout.addLayout(path_layout)
        whisper_group.setLayout(whisper_layout)
        layout.addWidget(whisper_group)

        # 按钮
        btn_layout = QHBoxLayout()
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self.save_settings)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

        self.setLayout(layout)

    def load_current_settings(self):
        """加载当前配置"""
        self.api_url_input.setText(self.settings.api_url)
        self.api_key_input.setText(self.settings.api_key)
        self.model_name_input.setText(self.settings.model_name)
        self.model_path_input.setText(self.settings.whisper_model_path)

    def browse_model(self):
        """浏览选择模型文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择Whisper模型文件",
            "",
            "Binary Files (*.bin);;All Files (*)"
        )
        if file_path:
            self.model_path_input.setText(file_path)

    def save_settings(self):
        """保存设置"""
        self.settings.api_url = self.api_url_input.text().strip()
        self.settings.api_key = self.api_key_input.text().strip()
        self.settings.model_name = self.model_name_input.text().strip()
        self.settings.whisper_model_path = self.model_path_input.text().strip()
        self.settings.save()
        self.accept()
