"""CSV高效处理应用 - 入口文件"""
import sys
import os

# 确保能找到包内模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 检查关键依赖
def check_dependencies():
    missing = []
    try:
        import polars
    except ImportError:
        missing.append("polars")
    except Exception as e:
        print(f"警告: polars加载异常 - {e}")
        print("请确保安装了与当前CPU架构匹配的polars版本")
        missing.append(f"polars (加载异常: {e})")

    try:
        from PyQt5.QtWidgets import QApplication
    except ImportError:
        missing.append("PyQt5")

    try:
        import chardet
    except ImportError:
        missing.append("chardet")

    if missing:
        print("=" * 50)
        print("缺少以下依赖，请先安装:")
        for m in missing:
            print(f"  - {m}")
        print("\n安装命令: pip3 install polars PyQt5 chardet openpyxl")
        print("=" * 50)
        sys.exit(1)


def main():
    check_dependencies()

    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import Qt, QCoreApplication
    from PyQt5.QtGui import QIcon

    from csv_processor.main_window import MainWindow
    from csv_processor.theme import ThemeManager

    # 高DPI支持
    QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName("CSV高效处理应用")
    app.setOrganizationName("KylinARM64")

    # 设置应用图标
    icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "csv-processor.svg")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    # 设置默认字体
    font = app.font()
    font.setFamily("Noto Sans CJK SC, PingFang SC, Microsoft YaHei, WenQuanYi Micro Hei, sans-serif")
    font.setPointSize(10)
    app.setFont(font)

    # 初始化主题
    theme_manager = ThemeManager()
    theme_manager.follow_system(app)

    # 创建主窗口
    window = MainWindow(theme_manager)
    window.show()

    # 如果有命令行参数，尝试打开文件
    if len(sys.argv) > 1:
        for path in sys.argv[1:]:
            if os.path.isfile(path):
                window._load_file(path)

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
