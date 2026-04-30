# 部署说明

## 打包方法

### 1. 添加图标（可选）
把你的图标文件放到项目根目录，命名为 `icon.ico`，会自动打包进 exe。如果没有 `icon.ico`，使用 Windows 默认图标。

推荐找"会议"、"笔记"、"麦克风"、"录音"相关的图标。可以用在线工具把 PNG/JPG 转成 ICO：
- https://convertico.com/

### 2. 在你的开发环境安装 PyInstaller
```bash
pip install pyinstaller
```

### 3. 执行打包
```bash
python build.py
# 或者
build.bat
```

### 4. 获取输出
打包完成后，可执行文件在 `dist/MeetingAssistant.exe`

## 部署到其他电脑

### 方法一：模型单独存放（推荐）

当前项目已经准备好了 `models/medium.pt`，不需要额外下载。

**推荐把所有额外依赖都放到 `models/` 目录，结构更整洁**：

打包部署步骤：
1. 在目标电脑上创建一个文件夹，比如 `C:\MeetingAssistant\`
2. 把 `MeetingAssistant.exe` 放进去
3. 把所有依赖都放到 `models/` 文件夹里：
   ```
   C:\MeetingAssistant\
   ├─ MeetingAssistant.exe
   └─ models\
      ├─ medium.pt           ← Whisper 模型
      ├─ ffmpeg.exe          ← 用于导入音频文件（只需要这一个）
      └─ libportaudio64bit.dll  ← (可选，如果sounddevice报错才需要)
   ```
4. 运行 `MeetingAssistant.exe`
5. 第一次打开会提示配置，在设置中填写：
   - Whisper 模型路径：`models/medium.pt`
   - API URL：你的大模型 API 地址
   - API Key：你的 API Key
   - 模型名称：你的大模型名称

### 方法二：让程序自动下载模型

如果不指定模型路径，程序首次运行会自动下载 `medium` 模型到缓存目录，不需要手动放。**缺点**是首次启动需要等待下载完成（看网速）。

## 需要注意

- Whisper 在 CPU 上运行，不需要 GPU
- 程序所有处理都在本地，不会上传音频到外网
- 只有总结会议纪要的时候会调用你配置的大模型 API
- **导入音频文件（mp3/m4a 等）需要 ffmpeg**，部署时需要一起复制

## 依赖清单

打包后 exe 不包含以下内容，需要单独准备：
1. Whisper 模型文件（medium.pt 约 1.5GB） → `models/` 目录
2. ffmpeg → 只需要复制 `ffmpeg.exe` 放到 exe 同目录
3. 如果 sounddevice 提示找不到 DLL，需要复制 `libportaudio64bit.dll` → 放到 exe 同目录

你的本地 ffmpeg 在：`D:\Soft\壹印\yiyin\resources\app\node_modules\@ffmpeg-installer\win32-x64`
直接复制里面的 `ffmpeg.exe` 出来就行，其他文件都不需要。

## 模型下载

如果你需要手动下载模型：

| 模型  | 大小  | 链接 |
|-------|-------|------|
| base  | 141MB | https://openaipublic.azureedge.net/main/base.pt |
| small | 466MB | https://openaipublic.azureedge.net/main/small.pt |
| medium| 1.5GB | https://openaipublic.azureedge.net/main/medium.pt |
| large | 2.9GB | https://openaipublic.azureedge.net/main/large-v2.pt |

识别准确率：`large > medium > small > base`，速度相反。日常会议用 `medium` 效果不错。
