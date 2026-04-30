#!/usr/bin/env python3
"""
打包脚本 - 使用 PyInstaller 打包为独立 exe
"""
import os
import sys
import subprocess

def main():
    print("========================================")
    print("打包 Meeting Assistant 为独立可执行文件")
    print("========================================")

    # 检查 PyInstaller 是否已安装
    try:
        import PyInstaller
        print("✓ PyInstaller 已找到")
    except ImportError:
        print("× PyInstaller 未安装，请先运行: pip install pyinstaller")
        sys.exit(1)

    # 检查是否有图标文件
    if os.path.exists("icon.ico"):
        icon_arg = "icon.ico"
        print("✓ 找到 icon.ico，将打包进 exe")
    else:
        icon_arg = "NONE"
        print("- 未找到 icon.ico，使用默认图标")

    # Collect all data files from whisper package
    # This automatically includes mel_filters.npz, *.tiktoken, etc.
    cmd = [
        "pyinstaller",
        "--onefile",          # 单文件输出
        "--name", "MeetingAssistant",  # exe 名称
        "--icon", icon_arg,
        "--hidden-import", "sounddevice",
        "--hidden-import", "opencc",
        "--hidden-import", "numpy",
        "--hidden-import", "whisper",
        "--collect-data", "whisper",  # Collect all data files from whisper
        "main.py"
    ]

    print("✓ Adding --collect-data whisper to collect all whisper assets")


    print(f"\n执行命令: {' '.join(cmd)}")
    print("\n打包开始...\n")

    # 执行打包
    result = subprocess.run(cmd)

    if result.returncode == 0:
        print("\n========================================")
        print("✓ 打包成功！")
        print("========================================")
        print("输出位置: dist/MeetingAssistant.exe")
        print("")
        print("部署步骤:")
        print("1. 将 dist/MeetingAssistant.exe 复制到目标文件夹")
        print("2. 在同一文件夹创建 models/ 目录")
        print("3. 将 Whisper 模型文件放到 models/ 目录")
        print("4. 运行程序，在设置中配置模型路径为 models/xxx.pt")
        print("5. 配置 API URL 和 API Key")
        print("========================================")
    else:
        print("\n========================================")
        print("× 打包失败，请检查上面的错误信息")
        print("========================================")
        sys.exit(1)

if __name__ == "__main__":
    main()
