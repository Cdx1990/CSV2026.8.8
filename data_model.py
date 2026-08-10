"""虚拟滚动表格模型 - 仅渲染可视区域数据，支持百万行流畅滚动"""
import polars as pl
from PyQt5.QtCore import Qt, QAbstractTableModel, QModelIndex
from PyQt5.QtGui import QColor


class VirtualDataFrameModel(QAbstractTableModel):
    """基于Polars DataFrame的虚拟滚动模型"""

    SORT_ROLE = Qt.UserRole + 1

    def __init__(self, df: pl.DataFrame = None, parent=None):
        super().__init__(parent)
        self._df = df if df is not None else pl.DataFrame()
        self._display_df = self._df  # 当前显示的数据（可能经过筛选）
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        self._frozen_rows = 0  # 冻结行数
        self._column_widths = {}  # 缓存列宽

    def set_data(self, df: pl.DataFrame):
        """设置数据源"""
        self.beginResetModel()
        self._df = df
        self._display_df = df
        self._sort_column = -1
        self.endResetModel()

    def set_filtered_data(self, df: pl.DataFrame):
        """设置筛选后的数据"""
        self.beginResetModel()
        self._display_df = df
        self.endResetModel()

    def get_full_data(self) -> pl.DataFrame:
        """获取完整未筛选数据"""
        return self._df

    def get_display_data(self) -> pl.DataFrame:
        """获取当前显示数据（可能经过筛选）"""
        return self._display_df

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._display_df)

    def columnCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._display_df.columns)

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid():
            return None

        row = index.row()
        col = index.column()

        if row < 0 or row >= len(self._display_df) or col < 0 or col >= len(self._display_df.columns):
            return None

        if role == Qt.DisplayRole or role == Qt.EditRole:
            try:
                value = self._display_df.item(row, col)
                if value is None:
                    return ""
                return str(value)
            except Exception:
                return ""

        if role == self.SORT_ROLE:
            try:
                return self._display_df.item(row, col)
            except Exception:
                return None

        if role == Qt.TextAlignmentRole:
            col_name = self._display_df.columns[col]
            dtype = self._display_df[col_name].dtype
            if dtype in (pl.Int8, pl.Int16, pl.Int32, pl.Int64,
                         pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
                         pl.Float32, pl.Float64):
                return Qt.AlignRight | Qt.AlignVCenter
            return Qt.AlignLeft | Qt.AlignVCenter

        if role == Qt.BackgroundRole:
            # 冻结行背景色
            if row < self._frozen_rows:
                return QColor(230, 240, 255) if not self._is_dark_mode() else QColor(40, 50, 70)
            # 交替行背景色
            if row % 2 == 1:
                return QColor(245, 245, 245) if not self._is_dark_mode() else QColor(38, 38, 40)

        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            if orientation == Qt.Horizontal:
                if section < len(self._display_df.columns):
                    return self._display_df.columns[section]
            else:
                return str(section + 1)
        if role == Qt.TextAlignmentRole:
            if orientation == Qt.Horizontal:
                return Qt.AlignLeft | Qt.AlignVCenter
            return Qt.AlignRight | Qt.AlignVCenter
        if role == Qt.FontRole:
            from PyQt5.QtGui import QFont
            font = QFont()
            font.setBold(True)
            return font
        return None

    def sort(self, column: int, order=Qt.AscendingOrder):
        """排序"""
        if column < 0 or column >= len(self._display_df.columns):
            return

        self.layoutAboutToBeChanged.emit()
        self._sort_column = column
        self._sort_order = order

        col_name = self._display_df.columns[column]
        descending = order == Qt.DescendingOrder
        self._display_df = self._display_df.sort(col_name, descending=descending, nulls_last=True)

        self.layoutChanged.emit()

    def get_column_dtype(self, col: int) -> str:
        """获取列数据类型名称"""
        if col < 0 or col >= len(self._display_df.columns):
            return ""
        col_name = self._display_df.columns[col]
        dtype = self._display_df[col_name].dtype
        type_map = {
            pl.Int8: "整数", pl.Int16: "整数", pl.Int32: "整数", pl.Int64: "整数",
            pl.UInt8: "整数", pl.UInt16: "整数", pl.UInt32: "整数", pl.UInt64: "整数",
            pl.Float32: "浮点数", pl.Float64: "浮点数",
            pl.Utf8: "文本", pl.Categorical: "文本",
            pl.Boolean: "布尔",
            pl.Date: "日期", pl.Datetime: "日期时间",
            pl.Duration: "时长",
            pl.Null: "空值",
        }
        return type_map.get(dtype, str(dtype))

    def is_numeric_column(self, col: int) -> bool:
        """判断列是否为数值类型"""
        if col < 0 or col >= len(self._display_df.columns):
            return False
        col_name = self._display_df.columns[col]
        return self._display_df[col_name].dtype in (
            pl.Int8, pl.Int16, pl.Int32, pl.Int64,
            pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
            pl.Float32, pl.Float64,
        )

    def is_date_column(self, col: int) -> bool:
        """判断列是否为日期类型"""
        if col < 0 or col >= len(self._display_df.columns):
            return False
        col_name = self._display_df.columns[col]
        return self._display_df[col_name].dtype in (pl.Date, pl.Datetime)

    def set_frozen_rows(self, count: int):
        """设置冻结行数"""
        self._frozen_rows = count
        self.dataChanged.emit(self.index(0, 0), self.index(max(len(self._display_df) - 1, 0), max(len(self._display_df.columns) - 1, 0)))

    def _is_dark_mode(self) -> bool:
        """检测当前是否为深色模式"""
        try:
            from PyQt5.QtWidgets import QApplication
            app = QApplication.instance()
            if app:
                palette = app.palette()
                bg = palette.color(palette.Window)
                return bg.lightness() < 128
        except Exception:
            pass
        return False

    def get_column_unique_values(self, col: int, limit: int = 1000) -> list:
        """获取列的唯一值列表（限制数量）"""
        if col < 0 or col >= len(self._display_df.columns):
            return []
        col_name = self._display_df.columns[col]
        series = self._display_df[col_name].unique().sort()[:limit]
        return [str(v) if v is not None else "" for v in series.to_list()]
