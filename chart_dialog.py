"""图表对话框模块 - 基于matplotlib的图表可视化"""
import io
import tempfile
from pathlib import Path

import polars as pl
import matplotlib
matplotlib.use('Qt5Agg')
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QListWidget, QListWidgetItem, QAbstractItemView,
    QLineEdit, QGroupBox, QSplitter, QFileDialog, QMessageBox, QWidget
)

# 中文字体配置
_FONT_CANDIDATES = [
    'WenQuanYi Micro Hei', 'WenQuanYi Zen Hei',
    'Noto Sans CJK SC', 'Noto Sans SC',
    'Source Han Sans SC', 'Source Han Sans CN',
    'SimHei', 'Microsoft YaHei', 'PingFang SC',
    'AR PL UMing CN', 'Droid Sans Fallback',
]


def _configure_chinese_font():
    """检测并设置matplotlib中文字体"""
    from matplotlib.font_manager import fontManager
    available = {f.name for f in fontManager.ttflist}
    for candidate in _FONT_CANDIDATES:
        if candidate in available:
            plt.rcParams['font.sans-serif'] = [candidate, 'DejaVu Sans']
            break
    else:
        plt.rcParams['font.sans-serif'] = ['DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False


_configure_chinese_font()

# 图表类型定义
CHART_TYPES = [
    ("柱状图", "bar"),
    ("水平柱状图", "barh"),
    ("折线图", "line"),
    ("面积图", "area"),
    ("饼图", "pie"),
    ("散点图", "scatter"),
]


class ChartDialog(QDialog):
    """图表对话框 - 接收DataFrame，可视化展示并支持导出"""

    def __init__(self, df: pl.DataFrame, parent=None):
        super().__init__(parent)
        self._df = df
        self._current_chart_type = "bar"
        self._setup_ui()

    # ------------------------------------------------------------------ UI
    def _setup_ui(self):
        self.setWindowTitle("生成图表")
        self.setMinimumSize(950, 620)

        main_layout = QHBoxLayout(self)

        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)

        # 左侧配置面板
        config_widget = self._build_config_panel()
        splitter.addWidget(config_widget)

        # 右侧画布
        self.figure = Figure(figsize=(7, 5), dpi=100)
        self.canvas = FigureCanvas(self.figure)
        splitter.addWidget(self.canvas)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

    def _build_config_panel(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # ---- 图表类型 ----
        type_group = QGroupBox("图表类型")
        type_layout = QVBoxLayout(type_group)
        self.chart_type_combo = QComboBox()
        for name, key in CHART_TYPES:
            self.chart_type_combo.addItem(name, key)
        self.chart_type_combo.currentIndexChanged.connect(self._on_chart_type_changed)
        type_layout.addWidget(self.chart_type_combo)
        layout.addWidget(type_group)

        # ---- 图表标题 ----
        title_group = QGroupBox("图表标题")
        title_layout = QVBoxLayout(title_group)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("请输入图表标题（可选）")
        title_layout.addWidget(self.title_edit)
        layout.addWidget(title_group)

        # ---- X 轴列 ----
        x_group = QGroupBox("X轴列")
        x_layout = QVBoxLayout(x_group)
        self.x_combo = QComboBox()
        for col in self._df.columns:
            self.x_combo.addItem(col)
        x_layout.addWidget(self.x_combo)
        layout.addWidget(x_group)

        # ---- Y 轴列（多选） ----
        y_group = QGroupBox("Y轴列")
        y_layout = QVBoxLayout(y_group)

        y_btn_layout = QHBoxLayout()
        self.y_select_all_btn = QPushButton("全选")
        self.y_select_all_btn.setObjectName("secondaryBtn")
        self.y_select_all_btn.clicked.connect(lambda: self._set_y_check_state(Qt.Checked))
        y_btn_layout.addWidget(self.y_select_all_btn)

        self.y_deselect_all_btn = QPushButton("取消全选")
        self.y_deselect_all_btn.setObjectName("secondaryBtn")
        self.y_deselect_all_btn.clicked.connect(lambda: self._set_y_check_state(Qt.Unchecked))
        y_btn_layout.addWidget(self.y_deselect_all_btn)
        y_btn_layout.addStretch()
        y_layout.addLayout(y_btn_layout)

        self.y_list = QListWidget()
        self.y_list.setSelectionMode(QAbstractItemView.NoSelection)
        for col in self._df.columns:
            item = QListWidgetItem(col)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.y_list.addItem(item)
        y_layout.addWidget(self.y_list)
        y_group.setLayout(y_layout)
        layout.addWidget(y_group)

        # ---- 操作按钮 ----
        btn_layout = QVBoxLayout()

        self.draw_btn = QPushButton("绘制图表")
        self.draw_btn.clicked.connect(self._draw_chart)
        btn_layout.addWidget(self.draw_btn)

        self.export_btn = QPushButton("导出为Excel")
        self.export_btn.setObjectName("secondaryBtn")
        self.export_btn.clicked.connect(self._export_excel)
        self.export_btn.setEnabled(False)
        btn_layout.addWidget(self.export_btn)

        layout.addLayout(btn_layout)
        layout.addStretch()
        return widget

    # ------------------------------------------------------------------ 槽
    def _on_chart_type_changed(self, index):
        key = self.chart_type_combo.currentData()
        self._current_chart_type = key

    def _set_y_check_state(self, state):
        for i in range(self.y_list.count()):
            self.y_list.item(i).setCheckState(state)

    def _get_selected_y_columns(self) -> list:
        result = []
        for i in range(self.y_list.count()):
            item = self.y_list.item(i)
            if item.checkState() == Qt.Checked:
                result.append(item.text())
        return result

    # ------------------------------------------------------------------ 绘图
    def _draw_chart(self):
        x_col = self.x_combo.currentText()
        y_cols = self._get_selected_y_columns()
        chart_type = self._current_chart_type
        title = self.title_edit.text().strip()

        if not y_cols:
            QMessageBox.warning(self, "提示", "请至少选择一个Y轴列")
            return

        # 饼图只允许1个Y轴列
        if chart_type == "pie" and len(y_cols) > 1:
            y_cols = [y_cols[0]]

        try:
            self.figure.clear()
            ax = self.figure.add_subplot(111)

            x_data = self._df[x_col].to_list()
            # 将None替换为空字符串方便显示
            x_labels = [str(v) if v is not None else "" for v in x_data]

            if chart_type == "bar":
                self._draw_bar(ax, x_labels, y_cols, title)
            elif chart_type == "barh":
                self._draw_barh(ax, x_labels, y_cols, title)
            elif chart_type == "line":
                self._draw_line(ax, x_labels, y_cols, title)
            elif chart_type == "area":
                self._draw_area(ax, x_labels, y_cols, title)
            elif chart_type == "pie":
                self._draw_pie(ax, x_labels, y_cols[0], title)
            elif chart_type == "scatter":
                self._draw_scatter(ax, x_labels, y_cols, title)

            self.figure.tight_layout()
            self.canvas.draw()
            self.export_btn.setEnabled(True)
        except Exception as e:
            QMessageBox.critical(self, "绘图错误", str(e))

    # ---- 各图表类型 ----
    def _draw_bar(self, ax, x_labels, y_cols, title):
        import numpy as np
        x_pos = np.arange(len(x_labels))
        n = len(y_cols)
        width = 0.7 / max(n, 1)

        for i, col in enumerate(y_cols):
            y_data = self._df[col].to_list()
            y_data = [v if v is not None else 0 for v in y_data]
            offset = (i - (n - 1) / 2) * width
            bars = ax.bar(x_pos + offset, y_data, width, label=col)
            # 数值标签
            for bar in bars:
                h = bar.get_height()
                if h != 0:
                    ax.text(bar.get_x() + bar.get_width() / 2, h,
                            f'{h:.2g}', ha='center', va='bottom', fontsize=8)

        ax.set_xticks(x_pos)
        ax.set_xticklabels(x_labels, rotation=45, ha='right', fontsize=8)
        ax.set_ylabel("数值")
        ax.grid(axis='y', alpha=0.3)
        ax.legend(fontsize=8)
        if title:
            ax.set_title(title)

    def _draw_barh(self, ax, x_labels, y_cols, title):
        import numpy as np
        y_pos = np.arange(len(x_labels))
        n = len(y_cols)
        height = 0.7 / max(n, 1)

        for i, col in enumerate(y_cols):
            x_data = self._df[col].to_list()
            x_data = [v if v is not None else 0 for v in x_data]
            offset = (i - (n - 1) / 2) * height
            bars = ax.barh(y_pos + offset, x_data, height, label=col)
            for bar in bars:
                w = bar.get_width()
                if w != 0:
                    ax.text(w, bar.get_y() + bar.get_height() / 2,
                            f'{w:.2g}', ha='left', va='center', fontsize=8)

        ax.set_yticks(y_pos)
        ax.set_yticklabels(x_labels, fontsize=8)
        ax.set_xlabel("数值")
        ax.grid(axis='x', alpha=0.3)
        ax.legend(fontsize=8)
        if title:
            ax.set_title(title)

    def _draw_line(self, ax, x_labels, y_cols, title):
        for col in y_cols:
            y_data = self._df[col].to_list()
            y_data = [v if v is not None else 0 for v in y_data]
            ax.plot(x_labels, y_data, marker='o', markersize=4, label=col)

        ax.set_xticklabels(x_labels, rotation=45, ha='right', fontsize=8)
        ax.set_ylabel("数值")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
        if title:
            ax.set_title(title)

    def _draw_area(self, ax, x_labels, y_cols, title):
        for col in y_cols:
            y_data = self._df[col].to_list()
            y_data = [v if v is not None else 0 for v in y_data]
            ax.fill_between(range(len(x_labels)), y_data, alpha=0.4, label=col)
            ax.plot(range(len(x_labels)), y_data, linewidth=1.5)

        ax.set_xticks(range(len(x_labels)))
        ax.set_xticklabels(x_labels, rotation=45, ha='right', fontsize=8)
        ax.set_ylabel("数值")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
        if title:
            ax.set_title(title)

    def _draw_pie(self, ax, x_labels, y_col, title):
        y_data = self._df[y_col].to_list()
        y_data = [abs(v) if v is not None else 0 for v in y_data]

        # 将标签和数据配对，按值降序排列
        pairs = list(zip(x_labels, y_data))
        pairs.sort(key=lambda p: p[1], reverse=True)

        top = 10
        if len(pairs) > top:
            shown = pairs[:top]
            other_sum = sum(v for _, v in pairs[top:])
            if other_sum > 0:
                shown.append(("其他", other_sum))
        else:
            shown = pairs

        labels = [p[0] for p in shown]
        values = [p[1] for p in shown]

        wedges, texts, autotexts = ax.pie(
            values, labels=labels, autopct='%1.1f%%',
            pctdistance=0.75, startangle=90, textprops={'fontsize': 9}
        )
        for at in autotexts:
            at.set_fontsize(8)
        if title:
            ax.set_title(title)

    def _draw_scatter(self, ax, x_labels, y_cols, title):
        import numpy as np
        x_pos = np.arange(len(x_labels))
        for col in y_cols:
            y_data = self._df[col].to_list()
            y_data = [v if v is not None else 0 for v in y_data]
            ax.scatter(x_pos, y_data, label=col, s=30, alpha=0.7)

        ax.set_xticks(x_pos)
        ax.set_xticklabels(x_labels, rotation=45, ha='right', fontsize=8)
        ax.set_ylabel("数值")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
        if title:
            ax.set_title(title)

    # ------------------------------------------------------------------ 导出
    def _export_excel(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出Excel", "", "Excel文件 (*.xlsx)"
        )
        if not path:
            return

        try:
            from openpyxl import Workbook
            from openpyxl.drawing.image import Image as XlImage
            from openpyxl.utils.dataframe import dataframe_to_rows

            wb = Workbook()
            # 数据表
            ws_data = wb.active
            ws_data.title = "数据"

            # 写入DataFrame数据
            pandas_df = self._df.to_pandas()
            for r_idx, row in enumerate(
                dataframe_to_rows(pandas_df, index=False, header=True), 1
            ):
                for c_idx, value in enumerate(row, 1):
                    ws_data.cell(row=r_idx, column=c_idx, value=value)

            # 图表表 - 将matplotlib图表保存为图片嵌入
            ws_chart = wb.create_sheet("图表")
            img_buf = io.BytesIO()
            self.figure.savefig(img_buf, format='png', dpi=150, bbox_inches='tight')
            img_buf.seek(0)

            # 写入临时文件后用openpyxl加载（兼容性更好）
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp.write(img_buf.getvalue())
                tmp_path = tmp.name

            img = XlImage(tmp_path)
            # 缩放到合适大小
            img.width = 800
            img.height = int(800 * (self.figure.get_size_inches()[1] / self.figure.get_size_inches()[0]))
            ws_chart.add_image(img, 'A1')

            wb.save(path)

            # 清理临时文件
            Path(tmp_path).unlink(missing_ok=True)

            QMessageBox.information(self, "导出成功", f"图表已导出到:\n{path}")
        except ImportError:
            QMessageBox.critical(self, "导出失败", "需要安装 openpyxl 库:\npip install openpyxl")
        except Exception as e:
            QMessageBox.critical(self, "导出错误", str(e))
