"""主窗口模块 - 多标签页、工具栏、状态栏"""
import os
import subprocess
import sys

import polars as pl
from PyQt5.QtCore import Qt, pyqtSignal, QSize, QThread
from PyQt5.QtGui import QIcon, QKeySequence, QFont
from PyQt5.QtWidgets import (
    QMainWindow, QTabWidget, QTableView, QToolBar, QAction,
    QStatusBar, QFileDialog, QMessageBox, QProgressBar, QLabel,
    QProgressDialog, QSplitter, QWidget, QVBoxLayout, QHBoxLayout,
    QMenu, QMenuBar, QShortcut, QApplication, QStyle, QStackedWidget
)

from .data_model import VirtualDataFrameModel
from .csv_loader import CSVLoaderWorker
from .filter_panel import FilterPanel
from .stats_dialog import StatsDialog
from .export_worker import ExportWorker, generate_export_filename
from .theme import ThemeManager
from .utils import format_number, format_size
from .welcome_widget import WelcomeWidget


class CSVTabWidget(QWidget):
    """单个CSV文件的标签页"""

    def __init__(self, file_path: str, encoding: str, df: pl.DataFrame, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.encoding = encoding
        self.original_encoding = encoding

        self._setup_ui()
        self._load_data(df)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # 主分割器：左侧表格 + 右侧筛选面板
        self.splitter = QSplitter(Qt.Horizontal)

        # 表格视图
        self.table_view = QTableView()
        self.table_view.setAlternatingRowColors(True)
        self.table_view.setSortingEnabled(True)
        self.table_view.verticalHeader().setDefaultSectionSize(28)
        self.table_view.horizontalHeader().setStretchLastSection(False)
        self.table_view.setHorizontalScrollMode(QTableView.ScrollPerPixel)
        self.table_view.setVerticalScrollMode(QTableView.ScrollPerPixel)
        self.table_view.setSelectionBehavior(QTableView.SelectRows)
        self.table_view.setContextMenuPolicy(Qt.CustomContextMenu)

        # 数据模型
        self.model = VirtualDataFrameModel()
        self.table_view.setModel(self.model)

        self.splitter.addWidget(self.table_view)

        # 筛选面板
        self.filter_panel = FilterPanel(self.model)
        self.filter_panel.setMaximumWidth(400)
        self.filter_panel.setMinimumWidth(280)
        self.filter_panel.filter_applied.connect(self._on_filter_applied)
        self.filter_panel.filter_cleared.connect(self._on_filter_cleared)
        self.splitter.addWidget(self.filter_panel)

        # 设置分割比例
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 1)

        layout.addWidget(self.splitter)

    def _load_data(self, df: pl.DataFrame):
        self.model.set_data(df)
        self.filter_panel.set_model(self.model)
        self.filter_panel.refresh_columns()
        self._auto_resize_columns()

    def _auto_resize_columns(self):
        """自适应列宽"""
        header = self.table_view.horizontalHeader()
        for col in range(self.model.columnCount()):
            width = self.table_view.sizeHintForColumn(col)
            header.resizeSection(col, min(max(width + 10, 60), 300))

    def _on_filter_applied(self, filtered_df: pl.DataFrame):
        """筛选结果应用"""
        self.model.set_filtered_data(filtered_df)
        self._auto_resize_columns()
        # 通知主窗口更新状态栏统计
        parent = self.parent()
        while parent:
            if hasattr(parent, '_update_status'):
                parent._update_status()
                break
            parent = parent.parent()

    def _on_filter_cleared(self):
        """清除筛选"""
        full_df = self.model.get_full_data()
        self.model.set_filtered_data(full_df)
        self._auto_resize_columns()
        # 通知主窗口更新状态栏统计
        parent = self.parent()
        while parent:
            if hasattr(parent, '_update_status'):
                parent._update_status()
                break
            parent = parent.parent()

    def get_display_data(self) -> pl.DataFrame:
        """获取当前显示数据"""
        return self.model.get_display_data()

    def get_full_data(self) -> pl.DataFrame:
        """获取完整数据"""
        return self.model.get_full_data()

    def is_filtered(self) -> bool:
        """是否处于筛选状态"""
        return len(self.model.get_display_data()) != len(self.model.get_full_data())


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self, theme_manager: ThemeManager):
        super().__init__()
        self.theme_manager = theme_manager
        self._loader = None
        self._exporter = None
        self._recent_files = []
        self._setup_ui()
        self._setup_menu()
        self._setup_toolbar()
        self._setup_statusbar()
        self._setup_shortcuts()

    def _setup_ui(self):
        self.setWindowTitle("CSV高效处理应用")
        self.setMinimumSize(1024, 700)
        self.resize(1280, 800)

        # 使用QStackedWidget切换欢迎页和标签页
        self.stacked_widget = QStackedWidget()
        self.setCentralWidget(self.stacked_widget)

        # 欢迎页
        self.welcome_widget = WelcomeWidget()
        self.stacked_widget.addWidget(self.welcome_widget)

        # 中央多标签页
        self.tab_widget = QTabWidget()
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.setMovable(True)
        self.tab_widget.setDocumentMode(True)
        self.tab_widget.tabCloseRequested.connect(self._close_tab)
        self.tab_widget.currentChanged.connect(self._on_tab_changed)
        self.stacked_widget.addWidget(self.tab_widget)

        # 初始显示欢迎页
        self.stacked_widget.setCurrentWidget(self.welcome_widget)

    def _setup_menu(self):
        menubar = self.menuBar()

        # 文件菜单
        file_menu = menubar.addMenu("文件(&F)")

        open_action = QAction("打开文件(&O)...", self)
        open_action.setShortcut(QKeySequence.Open)
        open_action.triggered.connect(self._open_file)
        file_menu.addAction(open_action)

        self.recent_menu = file_menu.addMenu("最近打开")
        file_menu.addSeparator()

        self.close_tab_action = QAction("关闭当前标签(&W)", self)
        self.close_tab_action.setShortcut(QKeySequence.Close)
        self.close_tab_action.triggered.connect(self._close_current_tab)
        self.close_tab_action.setEnabled(False)
        file_menu.addAction(self.close_tab_action)

        file_menu.addSeparator()

        exit_action = QAction("退出(&Q)", self)
        exit_action.setShortcut(QKeySequence.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # 导出菜单
        export_menu = menubar.addMenu("导出(&E)")

        self.export_csv_action = QAction("导出为CSV(&C)...", self)
        self.export_csv_action.triggered.connect(lambda: self._export_data("csv"))
        self.export_csv_action.setEnabled(False)
        export_menu.addAction(self.export_csv_action)

        self.export_excel_action = QAction("导出为Excel(&X)...", self)
        self.export_excel_action.triggered.connect(lambda: self._export_data("excel"))
        self.export_excel_action.setEnabled(False)
        export_menu.addAction(self.export_excel_action)

        # 数据菜单
        data_menu = menubar.addMenu("数据(&D)")

        self.filter_action = QAction("筛选面板(&F)", self)
        self.filter_action.setCheckable(True)
        self.filter_action.setChecked(True)
        self.filter_action.toggled.connect(self._toggle_filter_panel)
        self.filter_action.setEnabled(False)
        data_menu.addAction(self.filter_action)

        self.stats_action = QAction("数据统计(&S)...", self)
        self.stats_action.triggered.connect(self._show_stats)
        self.stats_action.setEnabled(False)
        data_menu.addAction(self.stats_action)

        data_menu.addSeparator()

        self.freeze_header_action = QAction("冻结首行(&H)", self)
        self.freeze_header_action.setCheckable(True)
        self.freeze_header_action.setChecked(True)
        self.freeze_header_action.toggled.connect(self._toggle_freeze_header)
        self.freeze_header_action.setEnabled(False)
        data_menu.addAction(self.freeze_header_action)

        self.auto_resize_action = QAction("自适应列宽(&A)", self)
        self.auto_resize_action.triggered.connect(self._auto_resize_columns)
        self.auto_resize_action.setEnabled(False)
        data_menu.addAction(self.auto_resize_action)

        # 视图菜单
        view_menu = menubar.addMenu("视图(&V)")

        self.theme_action = QAction("深色模式(&D)", self)
        self.theme_action.setCheckable(True)
        self.theme_action.setChecked(self.theme_manager.is_dark)
        self.theme_action.toggled.connect(self._toggle_theme)
        view_menu.addAction(self.theme_action)

        # 帮助菜单
        help_menu = menubar.addMenu("帮助(&H)")

        about_action = QAction("关于(&A)", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _setup_toolbar(self):
        toolbar = QToolBar("主工具栏")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(20, 20))
        self.addToolBar(toolbar)

        # 使用标准图标
        style = QApplication.style()

        open_btn = QAction("打开", self)
        open_btn.setToolTip("打开CSV文件")
        open_btn.triggered.connect(self._open_file)
        toolbar.addAction(open_btn)

        toolbar.addSeparator()

        export_csv_btn = QAction("导出CSV", self)
        export_csv_btn.setToolTip("导出为CSV文件")
        export_csv_btn.triggered.connect(lambda: self._export_data("csv"))
        toolbar.addAction(export_csv_btn)

        export_excel_btn = QAction("导出Excel", self)
        export_excel_btn.setToolTip("导出为Excel文件")
        export_excel_btn.triggered.connect(lambda: self._export_data("excel"))
        toolbar.addAction(export_excel_btn)

        toolbar.addSeparator()

        stats_btn = QAction("统计", self)
        stats_btn.setToolTip("数据统计")
        stats_btn.triggered.connect(self._show_stats)
        toolbar.addAction(stats_btn)

        toolbar.addSeparator()

        self.theme_btn = QAction("深色" if self.theme_manager.is_dark else "浅色", self)
        self.theme_btn.setToolTip("切换深色/浅色主题")
        self.theme_btn.triggered.connect(self._toggle_theme_btn)
        toolbar.addAction(self.theme_btn)

    def _setup_statusbar(self):
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)

        self.status_label = QLabel("就绪")
        self.statusbar.addWidget(self.status_label, 1)

        # 筛选统计信息标签
        self.filter_stats_label = QLabel("")
        self.filter_stats_label.setStyleSheet("padding: 0 8px;")
        self.statusbar.addPermanentWidget(self.filter_stats_label)

        self.data_info_label = QLabel("")
        self.statusbar.addPermanentWidget(self.data_info_label)

    def _setup_shortcuts(self):
        # Ctrl+F 聚焦筛选
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self._focus_filter)

    # ===== 文件操作 =====

    def _open_file(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "打开CSV文件", "",
            "CSV文件 (*.csv *.tsv *.txt);;Excel文件 (*.xlsx *.xls);;所有文件 (*)",
            options=QFileDialog.DontUseNativeDialog
        )
        for path in file_paths:
            self._load_file(path)

    def _load_file(self, file_path: str):
        if not os.path.exists(file_path):
            QMessageBox.warning(self, "错误", f"文件不存在: {file_path}")
            return

        # 检查是否已打开
        for i in range(self.tab_widget.count()):
            tab = self.tab_widget.widget(i)
            if isinstance(tab, CSVTabWidget) and tab.file_path == file_path:
                self.tab_widget.setCurrentIndex(i)
                return

        # 显示加载进度
        self.progress = QProgressDialog("正在加载文件...", "取消", 0, 100, self)
        self.progress.setWindowTitle("加载文件")
        self.progress.setWindowModality(Qt.WindowModal)
        self.progress.setMinimumDuration(0)
        self.progress.setAutoClose(False)
        self.progress.setAutoReset(False)
        self.progress.canceled.connect(self._cancel_loading)
        self.progress.setValue(0)

        self._current_load_path = file_path
        self._loader = CSVLoaderWorker(file_path)
        self._loader.progress.connect(self._on_load_progress)
        self._loader.finished.connect(self._on_load_finished)
        self._loader.error.connect(self._on_load_error)
        self._loader.start()

    def _on_load_progress(self, value: int, msg: str):
        if self.progress is None:
            return
        try:
            self.progress.setValue(value)
            self.progress.setLabelText(msg)
        except (RuntimeError, AttributeError):
            self.progress = None

    def _on_load_finished(self, df: pl.DataFrame, encoding: str, file_path: str):
        # 先断开信号，防止后续progress信号触发已关闭的对话框
        if self._loader:
            try:
                self._loader.progress.disconnect(self._on_load_progress)
            except (TypeError, RuntimeError):
                pass
        if self.progress is not None:
            try:
                self.progress.close()
            except (RuntimeError, AttributeError):
                pass
            self.progress = None

        # 创建标签页
        tab = CSVTabWidget(file_path, encoding, df)
        tab_name = os.path.basename(file_path)
        if len(tab_name) > 25:
            tab_name = tab_name[:22] + "..."
        idx = self.tab_widget.addTab(tab, tab_name)
        self.tab_widget.setCurrentIndex(idx)

        # 切换到标签页视图，停止欢迎页动画
        self.stacked_widget.setCurrentWidget(self.tab_widget)
        self.welcome_widget.stop_animation()

        # 更新状态
        self._update_status()
        self._add_recent_file(file_path)

        # 更新UI状态
        self._update_actions_enabled()

        self.status_label.setText(f"已加载: {os.path.basename(file_path)}")
        self.status_label.setStyleSheet("color: green;")

    def _on_load_error(self, msg: str):
        if self._loader:
            try:
                self._loader.progress.disconnect(self._on_load_progress)
            except (TypeError, RuntimeError):
                pass
        if self.progress is not None:
            try:
                self.progress.close()
            except (RuntimeError, AttributeError):
                pass
            self.progress = None
        QMessageBox.critical(self, "加载失败", msg)
        self.status_label.setText("加载失败")
        self.status_label.setStyleSheet("color: red;")

    def _cancel_loading(self):
        if self._loader:
            self._loader.cancel()
            self._loader = None

    # ===== 标签页操作 =====

    def _close_tab(self, index: int):
        tab = self.tab_widget.widget(index)
        if tab:
            tab.deleteLater()
        self.tab_widget.removeTab(index)
        self._update_actions_enabled()
        self._update_status()

        # 所有标签页关闭后切换回欢迎页，恢复动画
        if self.tab_widget.count() == 0:
            self.stacked_widget.setCurrentWidget(self.welcome_widget)
            self.welcome_widget.start_animation()

    def _close_current_tab(self):
        idx = self.tab_widget.currentIndex()
        if idx >= 0:
            self._close_tab(idx)

    def _on_tab_changed(self, index: int):
        self._update_status()
        self._update_actions_enabled()

    def _current_tab(self) -> CSVTabWidget:
        idx = self.tab_widget.currentIndex()
        if idx >= 0:
            return self.tab_widget.widget(idx)
        return None

    # ===== 导出操作 =====

    def _export_data(self, export_format: str):
        tab = self._current_tab()
        if not tab:
            return

        try:
            df = tab.get_display_data()
            if df.is_empty():
                QMessageBox.warning(self, "提示", "没有可导出的数据")
                return

            # 大数据量Excel导出警告
            if export_format == "excel" and len(df) > 500000:
                reply = QMessageBox.question(
                    self, "数据量较大",
                    f"当前数据共 {len(df):,} 行，Excel导出可能需要较长时间。\n"
                    f"建议使用CSV格式导出（速度更快、文件更小）。\n\n"
                    f"是否继续导出为Excel？",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                if reply == QMessageBox.No:
                    return

            suffix = "_筛选结果" if tab.is_filtered() else ""
            default_path = generate_export_filename(tab.file_path, export_format, suffix)

            if export_format == "csv":
                file_path, _ = QFileDialog.getSaveFileName(
                    self, "导出CSV文件", default_path, "CSV文件 (*.csv)",
                    options=QFileDialog.DontUseNativeDialog
                )
            else:
                file_path, _ = QFileDialog.getSaveFileName(
                    self, "导出Excel文件", default_path, "Excel文件 (*.xlsx)",
                    options=QFileDialog.DontUseNativeDialog
                )

            if not file_path:
                return

            # 显示导出进度
            self.progress = QProgressDialog("正在导出...", "取消", 0, 100, self)
            self.progress.setWindowTitle("导出文件")
            self.progress.setWindowModality(Qt.WindowModal)
            self.progress.setMinimumDuration(0)
            self.progress.setAutoClose(False)
            self.progress.setAutoReset(False)
            self.progress.canceled.connect(self._cancel_export)
            self.progress.setValue(0)

            self._exporter = ExportWorker(df, file_path, export_format, tab.encoding, tab.file_path)
            self._exporter.progress.connect(self._on_export_progress)
            self._exporter.finished.connect(self._on_export_finished)
            self._exporter.error.connect(self._on_export_error)
            self._exporter.start(QThread.LowPriority)
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "导出错误", f"导出失败: {str(e)}")

    def _on_export_progress(self, value: int, msg: str):
        if self.progress is None:
            return
        try:
            self.progress.setValue(value)
            self.progress.setLabelText(msg)
        except (RuntimeError, AttributeError):
            self.progress = None

    def _on_export_finished(self, file_path: str):
        if self._exporter:
            try:
                self._exporter.progress.disconnect(self._on_export_progress)
            except (TypeError, RuntimeError):
                pass
        if self.progress is not None:
            try:
                self.progress.close()
            except (RuntimeError, AttributeError):
                pass
            self.progress = None

        self.status_label.setText(f"导出完成: {os.path.basename(file_path)}")
        self.status_label.setStyleSheet("color: green;")

        # 询问是否打开所在文件夹
        reply = QMessageBox.question(
            self, "导出完成",
            f"文件已导出至:\n{file_path}\n\n是否打开所在文件夹？",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self._open_file_location(file_path)

    def _on_export_error(self, msg: str):
        if self._exporter:
            try:
                self._exporter.progress.disconnect(self._on_export_progress)
            except (TypeError, RuntimeError):
                pass
        if self.progress is not None:
            try:
                self.progress.close()
            except (RuntimeError, AttributeError):
                pass
            self.progress = None
        QMessageBox.critical(self, "导出失败", msg)

    def _cancel_export(self):
        if self._exporter:
            self._exporter.cancel()
            self._exporter = None

    def _open_file_location(self, file_path: str):
        """打开文件所在目录"""
        folder = os.path.dirname(file_path)
        if not folder or not os.path.isdir(folder):
            return
        try:
            if sys.platform == 'linux':
                subprocess.Popen(['xdg-open', folder])
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', folder])
            else:
                os.startfile(folder)
        except Exception:
            pass

    # ===== 筛选操作 =====

    def _toggle_filter_panel(self, checked: bool):
        tab = self._current_tab()
        if tab:
            tab.filter_panel.setVisible(checked)

    def _focus_filter(self):
        tab = self._current_tab()
        if tab and tab.filter_panel.isVisible():
            tab.filter_panel.setFocus()

    # ===== 统计操作 =====

    def _show_stats(self):
        tab = self._current_tab()
        if not tab:
            return

        dialog = StatsDialog(tab.model, self)
        dialog.exec_()

    # ===== 视图操作 =====

    def _toggle_theme(self, checked: bool):
        app = QApplication.instance()
        self.theme_manager._is_dark = checked
        self.theme_manager._settings.setValue("dark_mode", checked)
        self.theme_manager.apply_theme(app)
        self.theme_btn.setText("深色" if checked else "浅色")
        # 刷新表格
        for i in range(self.tab_widget.count()):
            tab = self.tab_widget.widget(i)
            if isinstance(tab, CSVTabWidget):
                tab.model.layoutChanged.emit()

    def _toggle_theme_btn(self):
        self.theme_action.toggle()

    def _toggle_freeze_header(self, checked: bool):
        tab = self._current_tab()
        if tab:
            if checked:
                tab.table_view.verticalHeader().setVisible(False)
                # 视觉冻结通过表头样式实现
            else:
                tab.table_view.verticalHeader().setVisible(True)

    def _auto_resize_columns(self):
        tab = self._current_tab()
        if tab:
            tab._auto_resize_columns()

    # ===== 辅助方法 =====

    def _update_status(self):
        tab = self._current_tab()
        if tab:
            full_df = tab.get_full_data()
            display_df = tab.get_display_data()
            total = len(full_df)
            shown = len(display_df)
            cols = len(display_df.columns)

            info_parts = [
                f"总行数: {format_number(total)}",
                f"列数: {cols}",
                f"编码: {tab.encoding}",
            ]
            if shown != total:
                info_parts.insert(1, f"显示: {format_number(shown)}")

            # 文件大小
            if tab.file_path and os.path.exists(tab.file_path):
                size = os.path.getsize(tab.file_path)
                info_parts.append(f"文件: {format_size(size)}")

            self.data_info_label.setText("  |  ".join(info_parts))

            # 更新筛选统计信息
            self._update_filter_stats(display_df, total)
        else:
            self.data_info_label.setText("")
            self.filter_stats_label.setText("")

    def _update_filter_stats(self, display_df: pl.DataFrame, total: int):
        """更新状态栏的筛选统计信息"""
        shown = len(display_df)
        if shown == 0 or shown == total:
            self.filter_stats_label.setText("")
            return

        # 构建统计文本
        parts = [f"筛选: {format_number(shown)}/{format_number(total)} 条"]

        # 计算数值列的和值与均值
        stat_parts = []
        for col_name in display_df.columns:
            dtype = display_df[col_name].dtype
            if dtype in (pl.Int8, pl.Int16, pl.Int32, pl.Int64,
                         pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
                         pl.Float32, pl.Float64):
                try:
                    col_sum = display_df[col_name].sum()
                    col_mean = display_df[col_name].mean()
                    if col_sum is not None and col_mean is not None:
                        # 整数列不显示小数位
                        if dtype in (pl.Int8, pl.Int16, pl.Int32, pl.Int64,
                                     pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64):
                            stat_parts.append(f"{col_name}: 和={col_sum:,} 均值={col_mean:.1f}")
                        else:
                            stat_parts.append(f"{col_name}: 和={col_sum:,.2f} 均值={col_mean:.2f}")
                except Exception:
                    pass

        if stat_parts:
            parts.append("  ".join(stat_parts[:5]))  # 最多显示5列统计
            if len(stat_parts) > 5:
                parts.append(f"...等{len(stat_parts)}列")

        self.filter_stats_label.setText("  |  ".join(parts))

    def _update_actions_enabled(self):
        has_tab = self._current_tab() is not None
        self.close_tab_action.setEnabled(has_tab)
        self.export_csv_action.setEnabled(has_tab)
        self.export_excel_action.setEnabled(has_tab)
        self.filter_action.setEnabled(has_tab)
        self.stats_action.setEnabled(has_tab)
        self.freeze_header_action.setEnabled(has_tab)
        self.auto_resize_action.setEnabled(has_tab)

    def _add_recent_file(self, path: str):
        if path in self._recent_files:
            self._recent_files.remove(path)
        self._recent_files.insert(0, path)
        self._recent_files = self._recent_files[:10]
        self._update_recent_menu()

    def _update_recent_menu(self):
        self.recent_menu.clear()
        for path in self._recent_files:
            action = self.recent_menu.addAction(os.path.basename(path))
            action.setToolTip(path)
            action.triggered.connect(lambda checked, p=path: self._load_file(p))

    def _show_about(self):
        QMessageBox.about(
            self,
            "关于",
            "<h3>CSV高效处理应用</h3>"
            "<p>专为华为麒麟ARM64平台设计的离线CSV数据处理应用</p>"
            "<p>核心特性:</p>"
            "<ul>"
            "<li>基于Polars引擎，快速加载大文件</li>"
            "<li>虚拟滚动渲染，百万行流畅浏览</li>"
            "<li>多列组合筛选，实时预览结果</li>"
            "<li>基础统计与分组统计</li>"
            "<li>导出为CSV/Excel格式</li>"
            "<li>支持深色/浅色主题</li>"
            "</ul>"
            "<p>适配银河麒麟桌面操作系统 V10/V11 ARM64</p>"
        )

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path and (path.endswith('.csv') or path.endswith('.tsv') or
                         path.endswith('.txt') or path.endswith('.xlsx')):
                self._load_file(path)
