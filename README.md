# Meeting Assistant - 实时会议纪要助手

本地实时录音 + Whisper 语音转文字 + 大模型自动总结 → 会议结束直接产出结构化会议纪要。

## 功能特点

- 🎙️ **实时录音识别**：打开软件点击开始录音，实时转写文字
- 🧠 **自动增量总结**：边开会边总结，会议说完总结就出来了
- 📝 **结构化输出**：会议结束自动整理出「议题/结论/待办/待确认」格式的纪要
- 🔒 **隐私安全**：音频全程本地处理，只有文字发给大模型API
- ⚙️ **灵活配置**：支持任意兼容OpenAI/Anthropic格式的API，公司部署的本地模型也能用
- 🖥️ **桌面应用**：PyQt原生界面，可打包成exe双击即用，适合公司内部推广

## 架构

```
┌─────────────┐
│   PyQt UI   │  左侧：实时转录，右侧：实时总结
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ PyAudio录音  │  后台线程采集音频
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ whisper.cpp│  本地流式语音识别（中文）
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ 大模型API   │  增量总结 → 最终结构化纪要
└─────────────┘
```

## 环境准备

### 1. 安装Python依赖

```bash
pip install -r requirements.txt
```

依赖：
- PyQt6 - 图形界面
- PyAudio - 录音
- numpy - 音频处理
- whispercpp - Whisper C++推理绑定
- requests - API调用

### 2. 下载Whisper模型

下载量化后的中文medium模型（推荐，平衡准确率和速度）：

```bash
# 在项目根目录执行
cd models
# 下载 medium-q5_0.bin (约800MB)
# 下载地址: https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-medium-q5_0.bin
# 或使用脚本下载：
bash <(curl -s https://raw.githubusercontent.com/ggerganov/whisper.cpp/master/models/download-ggml-model.sh) medium-q5_0
```

其他模型选择：

| 模型 | 大小 | 推荐场景 |
|------|------|----------|
| `medium-q5_0.bin` | ~800MB | 会议记录首选 |
| `small-q5_1.bin` | ~240MB | 低配机器体验 |
| `large-v3-q5_0.bin` | ~1.5GB | 追求极致准确率 |

### 3. 配置API

打开软件 → 菜单「文件」→「设置」，填入：

- **API 地址**：你的大模型API地址（公司API地址或 `https://api.anthropic.com/v1/messages`）
- **API Key**：你的API密钥
- **模型名称**：使用的模型名称（例如 `claude-sonnet-4-6` 或 `gpt-4o`）
- **Whisper模型路径**：你下载的`models/medium-q5_0.bin`路径

## 使用方法

1. 运行：

```bash
python main.py
```

2. 开会时：点击「开始录音」
3. 开会过程中：左侧实时显示转写文字，右侧自动更新总结
4. 散会时：点击「停止录音」，几秒钟后生成完整结构化纪要
5. 点击「保存文件」：保存完整转录和会议纪要

## 打包成Exe（Windows）

使用 Nuitka 打包：

```bash
pip install nuitka

python -m nuitka --standalone --onefile --windows-disable-console ^
  --include-data-dir=models=models ^
  main.py
```

打包完成得到 `main.exe`，和 `models/` 目录一起分发即可。

## API 兼容性

- ✅ Anthropic Claude API (https://api.anthropic.com/v1/messages)
- ✅ OpenAI API (https://api.openai.com/v1/chat/completions)
- ✅ 公司内部部署兼容OpenAI格式的API
- ✅ 通义千问/文心一言等只要API格式兼容就能用

## 成本估算

| 会议时长 | 文字量 | API调用成本 |
|---------|--------|------------|
| 30分钟 | ~0.5万字 | ~ ¥0.3-0.5 |
| 90分钟 | ~1.5万字 | ~ ¥1-2 |

非常便宜，按token计费，用多少付多少。

## 项目文件

```
meeting-assistant/
├── main.py              # 主程序
├── audio_recorder.py    # 录音线程
├── whisper_stream.py   # Whisper流式识别封装
├── summarizer.py       # 大模型增量总结
├── config_dialog.py    # 设置对话框
├── settings.py         # 配置持久化
├── requirements.txt    # 依赖
├── config.json         # 保存的配置（自动生成）
├── models/             # Whisper模型
└── README.md
```

## 说明

- 音频全程在本地处理，不上传到服务器，只把识别出的文字发给大模型做总结
- 支持任意长度会议，实测1.5小时无压力
- 如果遇到Whisper加载慢，正常现象，第一次加载模型需要读文件到内存
