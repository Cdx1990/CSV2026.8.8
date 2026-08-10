"""统计模块 - 基础统计和分组统计"""
import polars as pl
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QTableWidget, QTableWidgetItem, QGroupBox,
    QCheckBox, QListWidget, QListWidgetItem, QAbstractItemView,
    QSplitter, QHeaderView, QTabWidget, QWidget, QApplication,
    QFileDialog
)
from PyQt5.QtCore import QThread
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment
from openpyxl.utils import get_column_letter

from .data_model import VirtualDataFrameModel
from .utils import format_number
from .chart_dialog import ChartDialog


class StatsWorker(QThread):
    """统计计算工作线程"""
    finished = pyqtSignal(object)  # 统计结果
    error = pyqtSignal(str)

    def __init__(self, df: pl.DataFrame, mode: str, params: dict):
        super().__init__()
        self._df = df
        self._mode = mode
        self._params = params

    def run(self):
        try:
            if self._mode == "basic":
                result = self._calc_basic_stats()
            else:
                result = self._calc_group_stats()
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))

    def _calc_basic_stats(self) -> list:
        """计算基础统计"""
        columns = self._params.get("columns", [])
        results = []

        for col_name in columns:
            if col_name not in self._df.columns:
                continue

            series = self._df[col_name]
            dtype = series.dtype
            stats = {"列名": col_name, "类型": str(dtype)}

            # 通用统计
            total = len(series)
            null_count = series.null_count()
            stats["总数"] = total
            stats["空值数"] = null_count
            stats["非空数"] = total - null_count
            stats["去重数"] = series.n_unique()

            # 数值型统计
            if dtype in (pl.Int8, pl.Int16, pl.Int32, pl.Int64,
                         pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
                         pl.Float32, pl.Float64):
                non_null = series.drop_nulls()
                if len(non_null) > 0:
                    stats["求和"] = non_null.sum()
                    stats["平均值"] = round(non_null.mean(), 4)
                    stats["最小值"] = non_null.min()
                    stats["最大值"] = non_null.max()
                    stats["中位数"] = non_null.median()
                    stats["标准差"] = round(non_null.std(), 4)
                else:
                    stats.update({"求和": "", "平均值": "", "最小值": "",
                                  "最大值": "", "中位数": "", "标准差": ""})
            else:
                stats.update({"求和": "-", "平均值": "-", "最小值": "-",
                              "最大值": "-", "中位数": "-", "标准差": "-"})

            results.append(stats)

        return results

    def _calc_group_stats(self) -> dict:
        """计算分组统计"""
        group_by = self._params.get("group_by", [])
        agg_columns = self._params.get("agg_columns", [])
        agg_funcs = self._params.get("agg_funcs", ["求和", "平均值", "计数"])

        if not group_by or not agg_columns:
            return {"columns": [], "data": []}

        # 构建聚合表达式
        agg_exprs = []
        result_cols = list(group_by)

        for col_name in agg_columns:
            col = pl.col(col_name)
            for func in agg_funcs:
                alias = f"{col_name}_{func}"
                result_cols.append(alias)
                if func == "求和":
                    agg_exprs.append(col.sum().alias(alias))
                elif func == "平均值":
                    agg_exprs.append(col.mean().alias(alias))
                elif func == "计数":
                    agg_exprs.append(col.count().alias(alias))
                elif func == "最大值":
                    agg_exprs.append(col.max().alias(alias))
                elif func == "最小值":
                    agg_exprs.append(col.min().alias(alias))
                elif func == "中位数":
                    agg_exprs.append(col.median().alias(alias))
                elif func == "标准差":
                    agg_exprs.append(col.std().alias(alias))
                elif func == "去重计数":
                    agg_exprs.append(col.n_unique().alias(alias))

        result_df = self._df.group_by(group_by).agg(agg_exprs)

        # 转换为可显示格式
        columns = result_df.columns
        data = []
        for row in result_df.iter_rows():
            data.append([str(v) if v is not None else "" for v in row])

        return {"columns": columns, "data": data}


class StatsDialog(QDialog):
    """统计对话框"""

    def __init__(self, model: VirtualDataFrameModel, parent=None):
        super().__init__(parent)
        self._model = model
        self._worker = None
        self._basic_results = None  # (headers, rows) 基础统计结果
        self._group_results = None  # (headers, rows) 分组统计结果
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle("数据统计")
        self.setMinimumSize(750, 550)

        layout = QVBoxLayout(self)

        # 选项卡
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # 基础统计标签页
        basic_widget = self._create_basic_stats_tab()
        self.tabs.addTab(basic_widget, "基础统计")

        # 分组统计标签页
        group_widget = self._create_group_stats_tab()
        self.tabs.addTab(group_widget, "分组统计")

        # 结果表格
        self.result_table = QTableWidget()
        self.result_table.setAlternatingRowColors(True)
        self.result_table.horizontalHeader().setStretchLastSection(True)
        self.result_table.verticalHeader().setVisible(False)
        layout.addWidget(self.result_table, 1)

        # 底部按钮
        btn_layout = QHBoxLayout()
        self.copy_btn = QPushButton("复制结果到剪贴板")
        self.copy_btn.setObjectName("secondaryBtn")
        self.copy_btn.clicked.connect(self._copy_results)
        self.copy_btn.setEnabled(False)
        self.export_excel_btn = QPushButton("导出Excel")
        self.export_excel_btn.setObjectName("secondaryBtn")
        self.export_excel_btn.clicked.connect(self._export_excel)
        self.export_excel_btn.setEnabled(False)
        self.chart_btn = QPushButton("生成图表")
        self.chart_btn.setObjectName("secondaryBtn")
        self.chart_btn.clicked.connect(self._open_chart_dialog)
        self.chart_btn.setEnabled(False)
        btn_layout.addStretch()
        btn_layout.addWidget(self.copy_btn)
        btn_layout.addWidget(self.export_excel_btn)
        btn_layout.addWidget(self.chart_btn)
        layout.addLayout(btn_layout)

    def _create_basic_stats_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 列选择
        select_layout = QHBoxLayout()
        select_layout.addWidget(QLabel("选择统计列:"))

        self.select_all_btn = QPushButton("全选")
        self.select_all_btn.setObjectName("secondaryBtn")
        self.select_all_btn.clicked.connect(self._select_all_columns)
        select_layout.addWidget(self.select_all_btn)

        self.deselect_all_btn = QPushButton("取消全选")
        self.deselect_all_btn.setObjectName("secondaryBtn")
        self.deselect_all_btn.clicked.connect(self._deselect_all_columns)
        select_layout.addWidget(self.deselect_all_btn)
        select_layout.addStretch()

        self.calc_btn = QPushButton("计算统计")
        self.calc_btn.clicked.connect(self._calc_basic)
        select_layout.addWidget(self.calc_btn)

        layout.addLayout(select_layout)

        # 列列表
        self.column_list = QListWidget()
        self.column_list.setSelectionMode(QAbstractItemView.NoSelection)
        df = self._model.get_display_data()
        for col in df.columns:
            item = QListWidgetItem(col)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if self._model.is_numeric_column(df.columns.index(col)) else Qt.Unchecked)
            self.column_list.addItem(item)
        layout.addWidget(self.column_list)

        return widget

    def _create_group_stats_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 分组列选择
        group_box = QGroupBox("分组列")
        group_layout = QHBoxLayout(group_box)
        self.group_combo = QComboBox()
        df = self._model.get_display_data()
        self.group_combo.addItems(df.columns)
        group_layout.addWidget(QLabel("按此列分组:"))
        group_layout.addWidget(self.group_combo, 1)

        # 多列分组支持
        self.group_combo2 = QComboBox()
        self.group_combo2.addItem("(无)")
        self.group_combo2.addItems(df.columns)
        group_layout.addWidget(QLabel("子分组:"))
        group_layout.addWidget(self.group_combo2, 1)
        layout.addWidget(group_box)

        # 聚合列选择
        agg_box = QGroupBox("聚合列和函数")
        agg_layout = QVBoxLayout(agg_box)

        col_layout = QHBoxLayout()
        self.agg_column_list = QListWidget()
        self.agg_column_list.setMaximumHeight(120)
        self.agg_column_list.setSelectionMode(QAbstractItemView.NoSelection)
        for col in df.columns:
            if self._model.is_numeric_column(df.columns.index(col)):
                item = QListWidgetItem(col)
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked)
                self.agg_column_list.addItem(item)
        col_layout.addWidget(self.agg_column_list)
        agg_layout.addLayout(col_layout)

        # 聚合函数选择
        func_layout = QHBoxLayout()
        func_layout.addWidget(QLabel("聚合函数:"))
        self.func_checks = {}
        for func_name in ["求和", "平均值", "计数", "最大值", "最小值", "中位数", "标准差", "去重计数"]:
            cb = QCheckBox(func_name)
            cb.setChecked(func_name in ("求和", "平均值", "计数"))
            self.func_checks[func_name] = cb
            func_layout.addWidget(cb)
        agg_layout.addLayout(func_layout)

        layout.addWidget(agg_box)

        # 计算按钮
        calc_layout = QHBoxLayout()
        calc_layout.addStretch()
        self.group_calc_btn = QPushButton("计算分组统计")
        self.group_calc_btn.clicked.connect(self._calc_group)
        calc_layout.addWidget(self.group_calc_btn)
        layout.addLayout(calc_layout)

        return widget

    def _select_all_columns(self):
        for i in range(self.column_list.count()):
            self.column_list.item(i).setCheckState(Qt.Checked)

    def _deselect_all_columns(self):
        for i in range(self.column_list.count()):
            self.column_list.item(i).setCheckState(Qt.Unchecked)

    def _get_selected_columns(self) -> list:
        result = []
        for i in range(self.column_list.count()):
            item = self.column_list.item(i)
            if item.checkState() == Qt.Checked:
                result.append(item.text())
        return result

    def _get_selected_agg_columns(self) -> list:
        result = []
        for i in range(self.agg_column_list.count()):
            item = self.agg_column_list.item(i)
            if item.checkState() == Qt.Checked:
                result.append(item.text())
        return result

    def _get_selected_funcs(self) -> list:
        return [name for name, cb in self.func_checks.items() if cb.isChecked()]

    def _calc_basic(self):
        columns = self._get_selected_columns()
        if not columns:
            return

        df = self._model.get_display_data()
        self.calc_btn.setEnabled(False)
        self.calc_btn.setText("计算中...")

        self._worker = StatsWorker(df, "basic", {"columns": columns})
        self._worker.finished.connect(self._on_basic_result)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _calc_group(self):
        group_col = self.group_combo.currentText()
        if not group_col:
            return

        group_by = [group_col]
        sub_group = self.group_combo2.currentText()
        if sub_group != "(无)":
            group_by.append(sub_group)

        agg_columns = self._get_selected_agg_columns()
        agg_funcs = self._get_selected_funcs()

        if not agg_columns or not agg_funcs:
            return

        df = self._model.get_display_data()
        self.group_calc_btn.setEnabled(False)
        self.group_calc_btn.setText("计算中...")

        self._worker = StatsWorker(df, "group", {
            "group_by": group_by,
            "agg_columns": agg_columns,
            "agg_funcs": agg_funcs
        })
        self._worker.finished.connect(self._on_group_result)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_basic_result(self, results):
        self.calc_btn.setEnabled(True)
        self.calc_btn.setText("计算统计")

        if not results:
            return

        # 获取所有统计项
        all_keys = []
        for r in results:
            for k in r.keys():
                if k not in all_keys:
                    all_keys.append(k)

        self.result_table.setRowCount(len(results))
        self.result_table.setColumnCount(len(all_keys))
        self.result_table.setHorizontalHeaderLabels(all_keys)

        rows = []
        for row, stats in enumerate(results):
            row_data = []
            for col, key in enumerate(all_keys):
                value = stats.get(key, "")
                item = QTableWidgetItem(str(value) if value != "" else "")
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                # 数值右对齐
                if isinstance(value, (int, float)):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.result_table.setItem(row, col, item)
                row_data.append(value)
            rows.append(row_data)

        self._basic_results = (all_keys, rows)
        self.result_table.resizeColumnsToContents()
        self.copy_btn.setEnabled(True)
        self.export_excel_btn.setEnabled(True)
        self.chart_btn.setEnabled(True)

    def _on_group_result(self, result):
        self.group_calc_btn.setEnabled(True)
        self.group_calc_btn.setText("计算分组统计")

        columns = result.get("columns", [])
        data = result.get("data", [])

        self.result_table.setRowCount(len(data))
        self.result_table.setColumnCount(len(columns))
        self.result_table.setHorizontalHeaderLabels(columns)

        for row_idx, row_data in enumerate(data):
            for col_idx, value in enumerate(row_data):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.result_table.setItem(row_idx, col_idx, item)

        self._group_results = (columns, data)
        self.result_table.resizeColumnsToContents()
        self.copy_btn.setEnabled(True)
        self.export_excel_btn.setEnabled(True)

    def _on_error(self, msg):
        self.calc_btn.setEnabled(True)
        self.calc_btn.setText("计算统计")
        self.group_calc_btn.setEnabled(True)
        self.group_calc_btn.setText("计算分组统计")

    def _copy_results(self):
        """复制统计结果到剪贴板"""
        if self.result_table.rowCount() == 0:
            return

        lines = []
        # 表头
        headers = []
        for col in range(self.result_table.columnCount()):
            headers.append(self.result_table.horizontalHeaderItem(col).text())
        lines.append("\t".join(headers))

        # 数据行
        for row in range(self.result_table.rowCount()):
            values = []
            for col in range(self.result_table.columnCount()):
                item = self.result_table.item(row, col)
                values.append(item.text() if item else "")
            lines.append("\t".join(values))

        clipboard = QApplication.clipboard()
        clipboard.setText("\n".join(lines))

    def _export_excel(self):
        """导出统计结果到Excel"""
        if self._basic_results is None and self._group_results is None:
            return

        from datetime import datetime
        default_name = f"统计结果_{datetime.now().strftime('%Y%m%d')}.xlsx"

        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出Excel", default_name, "Excel文件 (*.xlsx)"
        )
        if not file_path:
            return

        wb = Workbook()

        # 写入Sheet1: 基础统计
        if self._basic_results is not None:
            ws1 = wb.active
            ws1.title = "基础统计"
            headers, rows = self._basic_results
            self._write_sheet(ws1, headers, rows)

        # 写入Sheet2: 分组统计
        if self._group_results is not None:
            ws2 = wb.create_sheet(title="分组统计")
            headers, rows = self._group_results
            self._write_sheet(ws2, headers, rows)

        # 如果只有分组统计没有基础统计，删除默认的空Sheet
        if self._basic_results is None and self._group_results is not None:
            del wb["Sheet"]

        try:
            wb.save(file_path)
        except Exception as e:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(self, "导出失败", f"保存Excel文件时出错：\n{e}")

    @staticmethod
    def _write_sheet(ws, headers, rows):
        """向工作表中写入表头和数据行"""
        bold_center = Font(bold=True)
        center_align = Alignment(horizontal="center", vertical="center")
        right_align = Alignment(horizontal="right", vertical="center")

        # 写入表头
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = bold_center
            cell.alignment = center_align

        # 写入数据行
        for row_idx, row_data in enumerate(rows, 2):
            for col_idx, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                if isinstance(value, (int, float)):
                    cell.value = value
                    cell.alignment = right_align
                else:
                    cell.value = str(value) if value not in ("", None) else ""

        # 自动调整列宽
        for col_idx in range(1, len(headers) + 1):
            max_length = 0
            col_letter = get_column_letter(col_idx)
            for row in ws.iter_rows(min_col=col_idx, max_col=col_idx,
                                    min_row=1, max_row=ws.max_row):
                for cell in row:
                    if cell.value is not None:
                        cell_len = len(str(cell.value))
                        if cell_len > max_length:
                            max_length = cell_len
            ws.column_dimensions[col_letter].width = max_length + 4

    def _open_chart_dialog(self):
        """打开图表对话框，将当前统计结果DataFrame传入"""
        # 根据当前选项卡确定使用哪组数据
        current_tab = self.tabs.currentIndex()
        if current_tab == 0 and self._basic_results is not None:
            headers, rows = self._basic_results
            chart_df = pl.DataFrame(
                {headers[i]: [row[i] for row in rows] for i in range(len(headers))}
            )
        elif current_tab == 1 and self._group_results is not None:
            headers, rows = self._group_results
            chart_df = pl.DataFrame(
                {headers[i]: [row[i] for row in rows] for i in range(len(headers))}
            )
        else:
            return

        dialog = ChartDialog(chart_df, self)
        dialog.exec_()
