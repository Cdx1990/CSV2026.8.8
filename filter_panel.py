"""筛选模块 - 支持多列组合筛选、文本/数值/日期/空值筛选"""
import polars as pl
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QGroupBox, QScrollArea, QCheckBox,
    QSpinBox, QDateEdit, QDialog, QListWidget, QListWidgetItem,
    QAbstractItemView, QFrame, QSizePolicy
)
from PyQt5.QtCore import QDate


class FilterCondition:
    """筛选条件"""

    # 筛选类型
    TEXT_EXACT = "精确匹配"
    TEXT_CONTAINS = "包含"
    TEXT_STARTS = "开头是"
    TEXT_ENDS = "结尾是"
    TEXT_NOT_CONTAINS = "不包含"
    NUM_RANGE = "数值范围"
    DATE_RANGE = "日期范围"
    IS_NULL = "为空"
    IS_NOT_NULL = "不为空"
    VALUES_IN = "在列表中"

    def __init__(self, column: str, filter_type: str, value1=None, value2=None, values=None, logic="与"):
        self.column = column
        self.filter_type = filter_type
        self.value1 = value1
        self.value2 = value2
        self.values = values or []
        self.logic = logic  # "与" 或 "或"

    def is_empty(self) -> bool:
        """判断筛选条件是否为空（未输入有效值）"""
        if self.filter_type in (self.TEXT_EXACT, self.TEXT_CONTAINS,
                                self.TEXT_STARTS, self.TEXT_ENDS,
                                self.TEXT_NOT_CONTAINS):
            return not self.value1  # 空字符串视为无效
        elif self.filter_type == self.NUM_RANGE:
            return (not self.value1 or self.value1 == "") and (not self.value2 or self.value2 == "")
        elif self.filter_type == self.DATE_RANGE:
            return not self.value1 and not self.value2
        elif self.filter_type == self.VALUES_IN:
            return not self.values
        return False  # IS_NULL/IS_NOT_NULL 始终有效

    def to_polars_expr(self, df: pl.DataFrame) -> pl.Expr:
        """将筛选条件转为Polars表达式"""
        col = pl.col(self.column)
        # 判断列是否为数值类型
        col_dtype = df.schema.get(self.column)
        is_numeric_col = col_dtype is not None and col_dtype.is_numeric()

        if self.filter_type == self.TEXT_EXACT:
            if not self.value1:
                return pl.lit(True)
            if is_numeric_col:
                try:
                    return col == float(self.value1)
                except (ValueError, TypeError):
                    return col.cast(pl.Utf8) == str(self.value1)
            return col == self.value1
        elif self.filter_type == self.TEXT_CONTAINS:
            if not self.value1:
                return pl.lit(True)
            if is_numeric_col:
                return col.cast(pl.Utf8).str.contains(str(self.value1))
            return col.str.contains(self.value1)
        elif self.filter_type == self.TEXT_STARTS:
            if not self.value1:
                return pl.lit(True)
            if is_numeric_col:
                return col.cast(pl.Utf8).str.starts_with(str(self.value1))
            return col.str.starts_with(self.value1)
        elif self.filter_type == self.TEXT_ENDS:
            if not self.value1:
                return pl.lit(True)
            if is_numeric_col:
                return col.cast(pl.Utf8).str.ends_with(str(self.value1))
            return col.str.ends_with(self.value1)
        elif self.filter_type == self.TEXT_NOT_CONTAINS:
            if not self.value1:
                return pl.lit(True)
            if is_numeric_col:
                return ~col.cast(pl.Utf8).str.contains(str(self.value1))
            return ~col.str.contains(self.value1)
        elif self.filter_type == self.NUM_RANGE:
            expr = pl.lit(True)
            if self.value1 is not None and self.value1 != "":
                try:
                    expr = col >= float(self.value1)
                except (ValueError, TypeError):
                    pass
            if self.value2 is not None and self.value2 != "":
                try:
                    expr = expr & (col <= float(self.value2))
                except (ValueError, TypeError):
                    pass
            return expr
        elif self.filter_type == self.DATE_RANGE:
            expr = pl.lit(True)
            if self.value1:
                try:
                    expr = col >= self.value1
                except Exception:
                    pass
            if self.value2:
                try:
                    expr = expr & (col <= self.value2)
                except Exception:
                    pass
            return expr
        elif self.filter_type == self.IS_NULL:
            # 同时匹配null和空字符串（CSV中空字段通常为空字符串）
            if is_numeric_col:
                return col.is_null()
            return col.is_null() | (col.cast(pl.Utf8) == "")
        elif self.filter_type == self.IS_NOT_NULL:
            # 同时排除null和空字符串
            if is_numeric_col:
                return ~col.is_null()
            return ~col.is_null() & (col.cast(pl.Utf8) != "")
        elif self.filter_type == self.VALUES_IN:
            if self.values:
                if is_numeric_col:
                    try:
                        num_values = [float(v) for v in self.values]
                        return col.is_in(num_values)
                    except (ValueError, TypeError):
                        pass
                return col.is_in(self.values)
            return pl.lit(True)
        return pl.lit(True)


class FilterRow(QWidget):
    """单个筛选条件行"""
    removed = pyqtSignal(object)
    changed = pyqtSignal()

    def __init__(self, columns: list, model=None, parent=None):
        super().__init__(parent)
        self._model = model
        self._columns = columns
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)

        # 逻辑选择（与/或）
        self.logic_combo = QComboBox()
        self.logic_combo.addItems(["与", "或"])
        self.logic_combo.setFixedWidth(50)
        layout.addWidget(self.logic_combo)

        # 列选择
        self.column_combo = QComboBox()
        self.column_combo.addItems(self._columns)
        self.column_combo.setMinimumWidth(120)
        layout.addWidget(self.column_combo)

        # 筛选类型
        self.type_combo = QComboBox()
        self.type_combo.setMinimumWidth(80)
        layout.addWidget(self.type_combo)

        # 值输入区域
        self.value_container = QWidget()
        self.value_layout = QHBoxLayout(self.value_container)
        self.value_layout.setContentsMargins(0, 0, 0, 0)

        self.value1_edit = QLineEdit()
        self.value1_edit.setPlaceholderText("值")
        self.value_layout.addWidget(self.value1_edit)

        # 快速选值按钮（点击从已有值中选择）
        self.pick_value_btn = QPushButton("▽")
        self.pick_value_btn.setFixedSize(24, 24)
        self.pick_value_btn.setToolTip("从已有值中选择")
        self.pick_value_btn.setObjectName("secondaryBtn")
        self.pick_value_btn.clicked.connect(self._pick_value_for_edit)
        self.value_layout.addWidget(self.pick_value_btn)

        self.value2_edit = QLineEdit()
        self.value2_edit.setPlaceholderText("至")
        self.value2_edit.setVisible(False)
        self.value_layout.addWidget(self.value2_edit)

        self.date1_edit = QDateEdit()
        self.date1_edit.setCalendarPopup(True)
        self.date1_edit.setDate(QDate.currentDate())
        self.date1_edit.setVisible(False)
        self.value_layout.addWidget(self.date1_edit)

        self.date2_edit = QDateEdit()
        self.date2_edit.setCalendarPopup(True)
        self.date2_edit.setDate(QDate.currentDate())
        self.date2_edit.setVisible(False)
        self.value_layout.addWidget(self.date2_edit)

        layout.addWidget(self.value_container)

        # 值列表选择按钮
        self.values_btn = QPushButton("选择值...")
        self.values_btn.setVisible(False)
        self.values_btn.clicked.connect(self._show_value_selector)
        layout.addWidget(self.values_btn)

        # 删除按钮
        self.remove_btn = QPushButton("✕")
        self.remove_btn.setFixedSize(28, 28)
        self.remove_btn.setObjectName("secondaryBtn")
        self.remove_btn.clicked.connect(lambda: self.removed.emit(self))
        layout.addWidget(self.remove_btn)

        # 所有控件创建完毕后，再初始化类型和连接信号
        self._update_filter_types()
        self.column_combo.currentIndexChanged.connect(self._on_column_changed)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)

    def _on_column_changed(self, index):
        self._update_filter_types()
        self.changed.emit()

    def _update_filter_types(self):
        col_index = self.column_combo.currentIndex()

        # 暂时断开type_combo的信号，避免clear/addItems时级联触发_on_type_changed
        self.type_combo.blockSignals(True)
        self.type_combo.clear()

        if col_index < 0 or not self._columns:
            self.type_combo.blockSignals(False)
            return

        # 根据列类型提供不同筛选选项
        is_numeric = False
        is_date = False
        if self._model:
            is_numeric = self._model.is_numeric_column(col_index)
            is_date = self._model.is_date_column(col_index)

        if is_numeric:
            # 数值列优先数值范围筛选
            types = [FilterCondition.NUM_RANGE,
                     FilterCondition.TEXT_EXACT, FilterCondition.TEXT_CONTAINS,
                     FilterCondition.TEXT_STARTS, FilterCondition.TEXT_ENDS,
                     FilterCondition.TEXT_NOT_CONTAINS]
        elif is_date:
            types = [FilterCondition.DATE_RANGE,
                     FilterCondition.TEXT_EXACT, FilterCondition.TEXT_CONTAINS,
                     FilterCondition.TEXT_STARTS, FilterCondition.TEXT_ENDS,
                     FilterCondition.TEXT_NOT_CONTAINS]
        else:
            types = [FilterCondition.TEXT_EXACT, FilterCondition.TEXT_CONTAINS,
                     FilterCondition.TEXT_STARTS, FilterCondition.TEXT_ENDS,
                     FilterCondition.TEXT_NOT_CONTAINS]
        types.extend([FilterCondition.IS_NULL, FilterCondition.IS_NOT_NULL,
                      FilterCondition.VALUES_IN])

        self.type_combo.addItems(types)

        # 手动触发类型切换以更新输入控件
        self.type_combo.blockSignals(False)
        self._on_type_changed(self.type_combo.currentIndex())

    def _on_type_changed(self, index):
        filter_type = self.type_combo.currentText()
        # 根据筛选类型切换输入控件
        self.value1_edit.setVisible(False)
        self.value2_edit.setVisible(False)
        self.pick_value_btn.setVisible(False)
        self.date1_edit.setVisible(False)
        self.date2_edit.setVisible(False)
        self.values_btn.setVisible(False)

        if filter_type in (FilterCondition.TEXT_EXACT, FilterCondition.TEXT_CONTAINS,
                           FilterCondition.TEXT_STARTS, FilterCondition.TEXT_ENDS,
                           FilterCondition.TEXT_NOT_CONTAINS):
            self.value1_edit.setVisible(True)
            self.pick_value_btn.setVisible(True)
            self.value1_edit.setPlaceholderText("输入文本")
        elif filter_type == FilterCondition.NUM_RANGE:
            self.value1_edit.setVisible(True)
            self.value2_edit.setVisible(True)
            self.value1_edit.setPlaceholderText("最小值")
            self.value2_edit.setPlaceholderText("最大值")
        elif filter_type == FilterCondition.DATE_RANGE:
            self.date1_edit.setVisible(True)
            self.date2_edit.setVisible(True)
        elif filter_type == FilterCondition.VALUES_IN:
            self.values_btn.setVisible(True)
            self._selected_values = []

        self.changed.emit()

    def _show_value_selector(self):
        """显示值选择对话框"""
        col_index = self.column_combo.currentIndex()
        if self._model:
            values = self._model.get_column_unique_values(col_index, limit=5000)
        else:
            values = []

        dialog = ValueSelectorDialog(values, self._selected_values if hasattr(self, '_selected_values') else [], self)
        if dialog.exec_() == QDialog.Accepted:
            self._selected_values = dialog.get_selected_values()
            count = len(self._selected_values)
            self.values_btn.setText(f"已选 {count} 项")
            self.changed.emit()

    def _pick_value_for_edit(self):
        """快速选值：从已有值中选择一个填入输入框"""
        col_index = self.column_combo.currentIndex()
        if not self._model:
            return
        values = self._model.get_column_unique_values(col_index, limit=5000)
        if not values:
            return

        # 显示值选择对话框，单选模式
        dialog = ValueSelectorDialog(values, [], self)
        dialog.setWindowTitle("选择值")
        if dialog.exec_() == QDialog.Accepted:
            selected = dialog.get_selected_values()
            if selected:
                self.value1_edit.setText(selected[0])
                self.changed.emit()

    def get_condition(self) -> FilterCondition:
        """获取筛选条件"""
        filter_type = self.type_combo.currentText()
        col_name = self.column_combo.currentText()
        logic = self.logic_combo.currentText()

        value1 = None
        value2 = None
        values = []

        if filter_type in (FilterCondition.TEXT_EXACT, FilterCondition.TEXT_CONTAINS,
                           FilterCondition.TEXT_STARTS, FilterCondition.TEXT_ENDS,
                           FilterCondition.TEXT_NOT_CONTAINS):
            value1 = self.value1_edit.text()
        elif filter_type == FilterCondition.NUM_RANGE:
            value1 = self.value1_edit.text()
            value2 = self.value2_edit.text()
        elif filter_type == FilterCondition.DATE_RANGE:
            value1 = self.date1_edit.date().toString("yyyy-MM-dd")
            value2 = self.date2_edit.date().toString("yyyy-MM-dd")
        elif filter_type == FilterCondition.VALUES_IN:
            values = self._selected_values if hasattr(self, '_selected_values') else []

        return FilterCondition(col_name, filter_type, value1, value2, values, logic)


class ValueSelectorDialog(QDialog):
    """值选择对话框"""

    def __init__(self, all_values: list, selected_values: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("选择值")
        self.setMinimumSize(350, 450)

        layout = QVBoxLayout(self)

        # 搜索框
        search_layout = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索...")
        self.search_edit.textChanged.connect(self._filter_values)
        search_layout.addWidget(self.search_edit)
        layout.addLayout(search_layout)

        # 全选/取消
        btn_layout = QHBoxLayout()
        select_all_btn = QPushButton("全选")
        select_all_btn.setObjectName("secondaryBtn")
        select_all_btn.clicked.connect(self._select_all)
        btn_layout.addWidget(select_all_btn)

        deselect_all_btn = QPushButton("取消全选")
        deselect_all_btn.setObjectName("secondaryBtn")
        deselect_all_btn.clicked.connect(self._deselect_all)
        btn_layout.addWidget(deselect_all_btn)
        layout.addLayout(btn_layout)

        # 值列表
        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QAbstractItemView.NoSelection)
        self._all_values = all_values
        self._populate_values(all_values, selected_values)
        layout.addWidget(self.list_widget)

        # 确定/取消
        dialog_btns = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("secondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        dialog_btns.addWidget(ok_btn)
        dialog_btns.addWidget(cancel_btn)
        layout.addLayout(dialog_btns)

    def _populate_values(self, values, selected):
        self.list_widget.clear()
        for v in values:
            item = QListWidgetItem(v)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if v in selected else Qt.Unchecked)
            self.list_widget.addItem(item)

    def _filter_values(self, text):
        filtered = [v for v in self._all_values if text.lower() in v.lower()]
        selected = self.get_selected_values()
        self._populate_values(filtered, selected)

    def _select_all(self):
        for i in range(self.list_widget.count()):
            self.list_widget.item(i).setCheckState(Qt.Checked)

    def _deselect_all(self):
        for i in range(self.list_widget.count()):
            self.list_widget.item(i).setCheckState(Qt.Unchecked)

    def get_selected_values(self) -> list:
        result = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == Qt.Checked:
                result.append(item.text())
        return result


class FilterPanel(QWidget):
    """筛选面板"""

    filter_applied = pyqtSignal(object)  # 发送筛选后的DataFrame
    filter_cleared = pyqtSignal()

    def __init__(self, model=None, parent=None):
        super().__init__(parent)
        self._model = model
        self._filter_rows = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        # 标题行
        title_layout = QHBoxLayout()
        title = QLabel("筛选条件")
        title.setStyleSheet("font-weight: bold; font-size: 13px;")
        title_layout.addWidget(title)
        title_layout.addStretch()

        self.result_label = QLabel("")
        self.result_label.setStyleSheet("color: #0078d4; font-weight: bold;")
        title_layout.addWidget(self.result_label)
        layout.addLayout(title_layout)

        # 筛选条件滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.rows_container = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.addStretch()

        scroll.setWidget(self.rows_container)
        layout.addWidget(scroll, 1)

        # 按钮行
        btn_layout = QHBoxLayout()

        add_btn = QPushButton("+ 添加条件")
        add_btn.setObjectName("secondaryBtn")
        add_btn.clicked.connect(self._add_filter_row)
        btn_layout.addWidget(add_btn)

        apply_btn = QPushButton("应用筛选")
        apply_btn.clicked.connect(self._apply_filter)
        btn_layout.addWidget(apply_btn)

        clear_btn = QPushButton("清除所有")
        clear_btn.setObjectName("secondaryBtn")
        clear_btn.clicked.connect(self._clear_all)
        btn_layout.addWidget(clear_btn)

        layout.addLayout(btn_layout)

        self._add_filter_row()

    def set_model(self, model):
        """设置数据模型"""
        self._model = model

    def _add_filter_row(self):
        """添加筛选条件行"""
        if not self._model:
            return
        columns = self._model.get_display_data().columns
        row = FilterRow(columns, self._model)
        row.removed.connect(self._remove_filter_row)
        row.changed.connect(self._update_result_count)
        # 第一个条件行隐藏逻辑选择
        if len(self._filter_rows) == 0:
            row.logic_combo.setVisible(False)
        self._filter_rows.append(row)
        self.rows_layout.insertWidget(self.rows_layout.count() - 1, row)

    def _remove_filter_row(self, row):
        """移除筛选条件行"""
        if row in self._filter_rows:
            self._filter_rows.remove(row)
            row.deleteLater()
            # 如果只剩一个条件，隐藏逻辑选择
            if len(self._filter_rows) == 1:
                self._filter_rows[0].logic_combo.setVisible(False)
            self._update_result_count()

    def _apply_filter(self):
        """应用筛选条件"""
        if not self._model or not self._filter_rows:
            return

        df = self._model.get_full_data()
        if df.is_empty():
            return

        conditions = [row.get_condition() for row in self._filter_rows]
        if not conditions:
            self.filter_cleared.emit()
            return

        # 过滤掉空条件（未输入值的条件行）
        valid_conditions = [c for c in conditions if not c.is_empty()]
        if not valid_conditions:
            # 所有条件都为空，清除筛选，显示全部数据
            self.result_label.setText(f"共 {len(df):,} 条（未设置筛选条件）")
            self.filter_cleared.emit()
            return

        # 构建Polars筛选表达式
        and_exprs = []
        or_exprs = []

        for cond in valid_conditions:
            try:
                expr = cond.to_polars_expr(df)
                if cond.logic == "与":
                    and_exprs.append(expr)
                else:
                    or_exprs.append(expr)
            except Exception:
                continue

        # 组合条件：与条件之间取交集，或条件之间取并集
        combined = None
        if and_exprs:
            combined = and_exprs[0]
            for expr in and_exprs[1:]:
                combined = combined & expr

        if or_exprs:
            or_combined = or_exprs[0]
            for expr in or_exprs[1:]:
                or_combined = or_combined | expr
            if combined is not None:
                combined = combined & or_combined
            else:
                combined = or_combined

        if combined is not None:
            try:
                filtered = df.filter(combined)
                if len(filtered) == 0:
                    # 给出提示帮助用户理解为什么0条
                    hint_parts = []
                    for cond in valid_conditions:
                        col = cond.column
                        if cond.filter_type == FilterCondition.TEXT_EXACT and cond.value1:
                            # 检查该列是否有包含该值的项
                            try:
                                col_data = df[col].cast(pl.Utf8)
                                contains_count = len(df.filter(col_data.str.contains(str(cond.value1))))
                                if contains_count > 0:
                                    hint_parts.append(f"'{col}'列包含'{cond.value1}'有{contains_count}条，但无精确匹配")
                            except Exception:
                                pass
                    hint = "（" + "；".join(hint_parts) + "）" if hint_parts else "（尝试使用'包含'筛选）"
                    self.result_label.setText(f"匹配 0 条 {hint}")
                else:
                    self.result_label.setText(f"匹配 {len(filtered):,} 条")
                self.filter_applied.emit(filtered)
            except Exception as e:
                self.result_label.setText(f"筛选出错: {str(e)[:50]}")

    def _clear_all(self):
        """清除所有筛选条件"""
        for row in self._filter_rows[:]:
            row.deleteLater()
        self._filter_rows.clear()
        self.result_label.setText("")
        self._add_filter_row()
        self.filter_cleared.emit()

    def _update_result_count(self):
        """实时更新结果数量"""
        if not self._model:
            return

        df = self._model.get_full_data()
        if df.is_empty() or not self._filter_rows:
            return

        conditions = [row.get_condition() for row in self._filter_rows]

        # 过滤掉空条件
        valid_conditions = [c for c in conditions if not c.is_empty()]
        if not valid_conditions:
            self.result_label.setText(f"共 {len(df):,} 条")
            return

        and_exprs = []
        or_exprs = []

        for cond in valid_conditions:
            try:
                expr = cond.to_polars_expr(df)
                if cond.logic == "与":
                    and_exprs.append(expr)
                else:
                    or_exprs.append(expr)
            except Exception:
                continue

        combined = None
        if and_exprs:
            combined = and_exprs[0]
            for expr in and_exprs[1:]:
                combined = combined & expr

        if or_exprs:
            or_combined = or_exprs[0]
            for expr in or_exprs[1:]:
                or_combined = or_combined | expr
            if combined is not None:
                combined = combined & or_combined
            else:
                combined = or_combined

        if combined is not None:
            try:
                count = len(df.filter(combined))
                self.result_label.setText(f"匹配 {count:,} 条")
            except Exception:
                self.result_label.setText("")

    def refresh_columns(self):
        """刷新列名（数据更新后调用）"""
        if not self._model:
            return
        columns = self._model.get_display_data().columns
        for row in self._filter_rows:
            row._columns = columns
            # 暂时断开信号，避免clear/addItems时级联触发
            row.column_combo.blockSignals(True)
            row.column_combo.clear()
            row.column_combo.addItems(columns)
            row.column_combo.blockSignals(False)
            row._update_filter_types()
