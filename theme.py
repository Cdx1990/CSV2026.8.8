"""主题管理模块 - 支持浅色/深色主题切换"""
from PyQt5.QtCore import QSettings
from PyQt5.QtGui import QPalette, QColor
from PyQt5.QtWidgets import QApplication


LIGHT_STYLE = """
/* ===== 浅色主题 - 水墨山水风格 ===== */
QMainWindow, QDialog {
    background-color: #f0f4f8;
    color: #1a2332;
}
QTabWidget::pane {
    border: 1px solid #c8d0dc;
    background-color: #ffffff;
    border-radius: 4px;
}
QTabBar::tab {
    background-color: #e8ecf2;
    color: #1a2332;
    border: 1px solid #c8d0dc;
    border-bottom: none;
    padding: 7px 18px;
    margin-right: 2px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}
QTabBar::tab:selected {
    background-color: #ffffff;
    border-bottom: 2px solid #2d8f6f;
}
QTabBar::tab:hover:!selected {
    background-color: #f5f7fb;
}
QHeaderView::section {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #f5f7fb, stop:1 #e8ecf2);
    color: #1a2332;
    border: none;
    border-bottom: 1px solid #c8d0dc;
    padding: 6px 10px;
    font-weight: bold;
}
QTableView {
    gridline-color: #e0e4ec;
    background-color: #ffffff;
    alternate-background-color: #f5f7fb;
    color: #1a2332;
    selection-background-color: #2d8f6f;
    selection-color: #ffffff;
}
QToolBar {
    background-color: rgba(232, 236, 242, 220);
    border: none;
    border-bottom: 1px solid rgba(74, 127, 181, 80);
    spacing: 4px;
    padding: 3px 6px;
}
QStatusBar {
    background-color: #e8ecf2;
    color: #1a2332;
    border-top: 1px solid rgba(45, 143, 111, 100);
}
QPushButton {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #2d8f6f, stop:1 #267a5e);
    color: #ffffff;
    border: none;
    padding: 6px 18px;
    border-radius: 4px;
}
QPushButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #35a07f, stop:1 #2d8f6f);
}
QPushButton:pressed {
    background-color: #267a5e;
}
QPushButton#secondaryBtn {
    background-color: #e0e4ec;
    color: #1a2332;
    border: 1px solid #c8d0dc;
}
QPushButton#secondaryBtn:hover {
    background-color: #d4d9e4;
    border: 1px solid #4a7fb5;
}
QLineEdit, QComboBox, QSpinBox {
    border: 1px solid #c8d0dc;
    border-radius: 4px;
    padding: 5px 10px;
    background-color: #ffffff;
    color: #1a2332;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #4a7fb5;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QProgressBar {
    border: 1px solid #c8d0dc;
    border-radius: 4px;
    text-align: center;
    background-color: #e0e4ec;
    color: #1a2332;
}
QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #4a7fb5, stop:1 #2d8f6f);
    border-radius: 3px;
}
QGroupBox {
    font-weight: bold;
    color: #1a2332;
    border: 1px solid #c8d0dc;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 18px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #2d8f6f;
}
QScrollArea {
    border: none;
    background-color: #f0f4f8;
}
QScrollBar:vertical {
    background-color: transparent;
    width: 8px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background-color: #b8c2d0;
    min-height: 30px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background-color: #4a7fb5;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
QScrollBar:horizontal {
    background-color: transparent;
    height: 8px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background-color: #b8c2d0;
    min-width: 30px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover {
    background-color: #4a7fb5;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
}
QCheckBox {
    color: #1a2332;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #c8d0dc;
    border-radius: 3px;
    background-color: #ffffff;
}
QCheckBox::indicator:checked {
    background-color: #2d8f6f;
    border-color: #2d8f6f;
}
QLabel {
    color: #1a2332;
}
QSplitter::handle {
    background-color: #c8d0dc;
}
QSplitter::handle:hover {
    background-color: #4a7fb5;
}
QMenu {
    background-color: #ffffff;
    border: 1px solid #c8d0dc;
    padding: 4px 0px;
}
QMenu::item {
    padding: 5px 28px 5px 20px;
    color: #1a2332;
}
QMenu::item:selected {
    background-color: rgba(45, 143, 111, 30);
    color: #2d8f6f;
}
QMenu::separator {
    height: 1px;
    background-color: #c8d0dc;
    margin: 4px 8px;
}
"""

DARK_STYLE = """
/* ===== 深色主题 - 科技山水风格 ===== */
QMainWindow, QDialog {
    background-color: #0a0e1a;
    color: #e8e8f0;
}
QWidget {
    color: #e8e8f0;
}
QTabWidget::pane {
    border: 1px solid #1e2a45;
    background-color: #0f1629;
    border-radius: 4px;
}
QTabBar::tab {
    background-color: #111827;
    color: #8899bb;
    border: 1px solid #1e2a45;
    border-bottom: none;
    padding: 7px 18px;
    margin-right: 2px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}
QTabBar::tab:selected {
    background-color: #0f1629;
    color: #e8e8f0;
    border-bottom: 2px solid #00d4aa;
}
QTabBar::tab:hover:!selected {
    background-color: #141e33;
    color: #c0c8e0;
}
QHeaderView::section {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #141e33, stop:1 #111827);
    color: #e8e8f0;
    border: none;
    border-bottom: 1px solid #1e2a45;
    padding: 6px 10px;
    font-weight: bold;
}
QTableView {
    gridline-color: #1a2540;
    background-color: #0f1629;
    alternate-background-color: #141e33;
    color: #e8e8f0;
    selection-background-color: rgba(0, 212, 170, 40);
    selection-color: #e8e8f0;
}
QToolBar {
    background-color: rgba(17, 24, 39, 220);
    border: none;
    border-bottom: 1px solid rgba(74, 158, 255, 80);
    spacing: 4px;
    padding: 3px 6px;
}
QStatusBar {
    background-color: #111827;
    color: #8899bb;
    border-top: 1px solid rgba(0, 212, 170, 80);
}
QPushButton {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #00d4aa, stop:1 #00b894);
    color: #0a0e1a;
    border: none;
    padding: 6px 18px;
    border-radius: 4px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #14e8be, stop:1 #00d4aa);
}
QPushButton:pressed {
    background-color: #00b894;
}
QPushButton#secondaryBtn {
    background-color: #1e2a45;
    color: #8899bb;
    border: 1px solid #2a3a5c;
}
QPushButton#secondaryBtn:hover {
    background-color: #2a3a5c;
    color: #e8e8f0;
    border: 1px solid #4a9eff;
}
QLineEdit, QComboBox, QSpinBox {
    border: 1px solid #1e2a45;
    border-radius: 4px;
    padding: 5px 10px;
    background-color: #111827;
    color: #e8e8f0;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #4a9eff;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background-color: #111827;
    color: #e8e8f0;
    border: 1px solid #1e2a45;
    selection-background-color: rgba(0, 212, 170, 40);
}
QProgressBar {
    border: 1px solid #1e2a45;
    border-radius: 4px;
    text-align: center;
    background-color: #111827;
    color: #e8e8f0;
}
QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #4a9eff, stop:1 #00d4aa);
    border-radius: 3px;
}
QGroupBox {
    font-weight: bold;
    color: #e8e8f0;
    border: 1px solid #1e2a45;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 18px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #00d4aa;
}
QScrollArea {
    border: none;
    background-color: #0a0e1a;
}
QScrollBar:vertical {
    background-color: transparent;
    width: 8px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background-color: #2a3a5c;
    min-height: 30px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background-color: #4a9eff;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
QScrollBar:horizontal {
    background-color: transparent;
    height: 8px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background-color: #2a3a5c;
    min-width: 30px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover {
    background-color: #4a9eff;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
}
QCheckBox {
    color: #e8e8f0;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #1e2a45;
    border-radius: 3px;
    background-color: #111827;
}
QCheckBox::indicator:checked {
    background-color: #00d4aa;
    border-color: #00d4aa;
}
QLabel {
    color: #e8e8f0;
}
QSplitter::handle {
    background-color: #1e2a45;
}
QSplitter::handle:hover {
    background-color: #4a9eff;
}
QMenu {
    background-color: #111827;
    border: 1px solid #1e2a45;
    padding: 4px 0px;
}
QMenu::item {
    padding: 5px 28px 5px 20px;
    color: #e8e8f0;
}
QMenu::item:selected {
    background-color: rgba(0, 212, 170, 30);
    color: #00d4aa;
}
QMenu::separator {
    height: 1px;
    background-color: #1e2a45;
    margin: 4px 8px;
}
"""


class ThemeManager:
    """主题管理器"""

    def __init__(self):
        self._settings = QSettings("CDXCSVProcessor", "Theme")
        self._is_dark = self._settings.value("dark_mode", False, type=bool)

    @property
    def is_dark(self) -> bool:
        return self._is_dark

    def apply_theme(self, app: QApplication):
        """应用当前主题"""
        if self._is_dark:
            app.setStyleSheet(DARK_STYLE)
            # 同步QPalette，确保palette检测深色模式正确
            palette = app.palette()
            palette.setColor(QPalette.Window, QColor("#0a0e1a"))
            palette.setColor(QPalette.WindowText, QColor("#e8e8f0"))
            palette.setColor(QPalette.Base, QColor("#0f1629"))
            palette.setColor(QPalette.AlternateBase, QColor("#141e33"))
            palette.setColor(QPalette.Text, QColor("#e8e8f0"))
            palette.setColor(QPalette.Button, QColor("#1e2a45"))
            palette.setColor(QPalette.ButtonText, QColor("#e8e8f0"))
            palette.setColor(QPalette.Highlight, QColor("#00d4aa"))
            palette.setColor(QPalette.HighlightedText, QColor("#0a0e1a"))
            app.setPalette(palette)
        else:
            app.setStyleSheet(LIGHT_STYLE)
            palette = app.palette()
            palette.setColor(QPalette.Window, QColor("#f0f4f8"))
            palette.setColor(QPalette.WindowText, QColor("#1a2332"))
            palette.setColor(QPalette.Base, QColor("#ffffff"))
            palette.setColor(QPalette.AlternateBase, QColor("#f5f7fb"))
            palette.setColor(QPalette.Text, QColor("#1a2332"))
            palette.setColor(QPalette.Button, QColor("#e0e4ec"))
            palette.setColor(QPalette.ButtonText, QColor("#1a2332"))
            palette.setColor(QPalette.Highlight, QColor("#2d8f6f"))
            palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
            app.setPalette(palette)

    def toggle_theme(self, app: QApplication) -> bool:
        """切换主题，返回是否为深色"""
        self._is_dark = not self._is_dark
        self._settings.setValue("dark_mode", self._is_dark)
        self.apply_theme(app)
        return self._is_dark

    def follow_system(self, app: QApplication):
        """跟随系统主题"""
        palette = app.palette()
        bg = palette.color(QPalette.Window)
        self._is_dark = bg.lightness() < 128
        self._settings.setValue("dark_mode", self._is_dark)
        self.apply_theme(app)
