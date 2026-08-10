"""导出模块 - 支持CSV和Excel格式导出"""
import os
import tempfile
from datetime import datetime

from PyQt5.QtCore import QThread, pyqtSignal
import polars as pl

# Excel单表最大行数
EXCEL_MAX_ROWS = 1048575  # 减1留给表头


class ExportWorker(QThread):
    """导出工作线程"""
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(str)  # 导出文件路径
    error = pyqtSignal(str)

    def __init__(self, df: pl.DataFrame, file_path: str, export_format: str,
                 encoding: str = "utf-8", original_path: str = ""):
        super().__init__()
        self._df = df
        self._file_path = file_path
        self._format = export_format  # "csv" or "excel"
        self._encoding = encoding
        self._original_path = original_path
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        try:
            if self._format == "csv":
                self._export_csv()
            elif self._format == "excel":
                self._export_excel()
        except Exception as e:
            self.error.emit(f"导出失败: {str(e)}")

    def _export_csv(self):
        """导出为CSV"""
        self.progress.emit(10, "正在准备导出数据...")

        if self._is_cancelled:
            return

        self.progress.emit(30, "正在写入CSV文件...")
        self._df.write_csv(self._file_path)

        if self._is_cancelled:
            if os.path.exists(self._file_path):
                os.remove(self._file_path)
            return

        self.progress.emit(100, "导出完成")
        self.finished.emit(self._file_path)

    def _export_excel(self):
        """导出为Excel"""
        self.progress.emit(10, "正在准备导出数据...")
        total_rows = len(self._df)

        if self._is_cancelled:
            return

        # 超过Excel行数上限时，分Sheet导出
        if total_rows > EXCEL_MAX_ROWS:
            self._export_excel_multi_sheet()
            return

        # 优先用Polars原生write_excel（不走autofit，极快）
        try:
            self.progress.emit(20, "正在写入Excel文件...")
            self._df.write_excel(self._file_path)
            self.progress.emit(95, "正在完成...")
        except Exception:
            # 降级到xlsxwriter直接写入
            try:
                self._export_excel_xlsxwriter()
            except Exception:
                # 最后降级到openpyxl
                self.progress.emit(20, "正在使用openpyxl写入...")
                self._export_excel_openpyxl()

        if self._is_cancelled:
            if os.path.exists(self._file_path):
                os.remove(self._file_path)
            return

        self.progress.emit(100, "导出完成")
        self.finished.emit(self._file_path)

    def _export_excel_multi_sheet(self):
        """超过Excel行数上限时分Sheet导出"""
        total_rows = len(self._df)
        num_sheets = (total_rows + EXCEL_MAX_ROWS - 1) // EXCEL_MAX_ROWS
        columns = self._df.columns

        try:
            import xlsxwriter
        except ImportError:
            # 降级到openpyxl
            self._export_excel_openpyxl()
            return

        col_widths = self._calc_col_widths(columns)
        self.progress.emit(15, "正在写入Excel文件（分Sheet）...")

        workbook = xlsxwriter.Workbook(
            self._file_path,
            {'constant_memory': True, 'strings_to_urls': False, 'in_memory': False}
        )

        header_fmt = workbook.add_format({
            'bold': True, 'font_color': '#FFFFFF',
            'bg_color': '#0078D4', 'align': 'center', 'border': 1,
        })
        num_fmt = workbook.add_format({'num_format': '#,##0'})
        float_fmt = workbook.add_format({'num_format': '#,##0.00'})

        # 检测整数列
        int_cols = set()
        for col_idx, col_name in enumerate(columns):
            if self._df[col_name].dtype in (pl.Int8, pl.Int16, pl.Int32, pl.Int64,
                                             pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64):
                int_cols.add(col_idx)

        for sheet_idx in range(num_sheets):
            if self._is_cancelled:
                workbook.close()
                if os.path.exists(self._file_path):
                    os.remove(self._file_path)
                return

            sheet_name = f"数据_{sheet_idx + 1}" if num_sheets > 1 else "数据"
            ws = workbook.add_worksheet(sheet_name)

            for col_idx, width in enumerate(col_widths):
                ws.set_column(col_idx, col_idx, width)
            for col_idx, col_name in enumerate(columns):
                ws.write(0, col_idx, col_name, header_fmt)
            ws.freeze_panes(1, 0)

            row_start = sheet_idx * EXCEL_MAX_ROWS
            row_end = min(row_start + EXCEL_MAX_ROWS, total_rows)
            chunk_size = 50000

            for chunk_start in range(row_start, row_end, chunk_size):
                if self._is_cancelled:
                    workbook.close()
                    if os.path.exists(self._file_path):
                        os.remove(self._file_path)
                    return

                chunk_end = min(chunk_start + chunk_size, row_end)
                chunk = self._df[chunk_start:chunk_end]

                for row_offset, row in enumerate(chunk.iter_rows(named=False)):
                    excel_row = chunk_start - row_start + row_offset + 1
                    for col_idx, value in enumerate(row):
                        if value is None:
                            continue
                        if col_idx in int_cols:
                            ws.write_number(excel_row, col_idx, value, num_fmt)
                        elif isinstance(value, float):
                            ws.write_number(excel_row, col_idx, value, float_fmt)
                        else:
                            ws.write_string(excel_row, col_idx, str(value))

                progress = 20 + int(70 * chunk_end / total_rows)
                self.progress.emit(progress, f"正在写入 {chunk_end:,}/{total_rows:,}...")

        self.progress.emit(95, "正在保存文件...")
        workbook.close()

        if self._is_cancelled:
            if os.path.exists(self._file_path):
                os.remove(self._file_path)
            return

        self.progress.emit(100, "导出完成")
        self.finished.emit(self._file_path)

    def _export_excel_xlsxwriter(self):
        """使用xlsxwriter constant_memory模式导出（中等数据量降级方案）"""
        import xlsxwriter

        total_rows = len(self._df)
        columns = self._df.columns
        col_widths = self._calc_col_widths(columns)

        workbook = xlsxwriter.Workbook(
            self._file_path,
            {'constant_memory': True, 'strings_to_urls': False, 'in_memory': False}
        )

        header_fmt = workbook.add_format({
            'bold': True, 'font_color': '#FFFFFF',
            'bg_color': '#0078D4', 'align': 'center', 'border': 1,
        })
        num_fmt = workbook.add_format({'num_format': '#,##0'})
        float_fmt = workbook.add_format({'num_format': '#,##0.00'})

        int_cols = set()
        for col_idx, col_name in enumerate(columns):
            if self._df[col_name].dtype in (pl.Int8, pl.Int16, pl.Int32, pl.Int64,
                                             pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64):
                int_cols.add(col_idx)

        ws = workbook.add_worksheet("数据")
        for col_idx, width in enumerate(col_widths):
            ws.set_column(col_idx, col_idx, width)
        for col_idx, col_name in enumerate(columns):
            ws.write(0, col_idx, col_name, header_fmt)
        ws.freeze_panes(1, 0)

        chunk_size = 50000
        for chunk_start in range(0, total_rows, chunk_size):
            if self._is_cancelled:
                workbook.close()
                if os.path.exists(self._file_path):
                    os.remove(self._file_path)
                return

            chunk_end = min(chunk_start + chunk_size, total_rows)
            chunk = self._df[chunk_start:chunk_end]

            for row_offset, row in enumerate(chunk.iter_rows(named=False)):
                excel_row = chunk_start + row_offset + 1
                for col_idx, value in enumerate(row):
                    if value is None:
                        continue
                    if col_idx in int_cols:
                        ws.write_number(excel_row, col_idx, value, num_fmt)
                    elif isinstance(value, float):
                        ws.write_number(excel_row, col_idx, value, float_fmt)
                    else:
                        ws.write_string(excel_row, col_idx, str(value))

            progress = 25 + int(65 * chunk_end / total_rows)
            self.progress.emit(progress, f"正在写入 {chunk_end:,}/{total_rows:,}...")

        self.progress.emit(95, "正在保存文件...")
        workbook.close()

        self.progress.emit(100, "导出完成")
        self.finished.emit(self._file_path)

    def _calc_col_widths(self, columns: list, sample_size: int = 1000) -> list:
        """采样计算列宽"""
        total_rows = len(self._df)
        col_widths = []

        for col_name in columns:
            max_len = len(str(col_name)) * 2

            if total_rows > 0:
                sample_n = min(sample_size, total_rows)
                sample = self._df.select(pl.col(col_name).cast(pl.Utf8))[:sample_n]
                for val in sample[col_name].to_list():
                    if val is not None:
                        val_len = len(str(val))
                        cn_chars = sum(1 for c in str(val) if '\u4e00' <= c <= '\u9fff')
                        val_len += cn_chars
                        max_len = max(max_len, val_len)

            col_widths.append(min(max_len + 2, 50))

        return col_widths

    def _export_excel_openpyxl(self):
        """使用openpyxl导出Excel（最后降级方案，write_only模式）"""
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, PatternFill
        except ImportError:
            raise RuntimeError("未安装openpyxl库，无法导出Excel格式。请运行: pip install openpyxl")

        wb = Workbook(write_only=True)
        columns = self._df.columns
        total_rows = len(self._df)

        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="0078D4", end_color="0078D4", fill_type="solid")
        header_alignment = Alignment(horizontal="center")

        num_sheets = max(1, (total_rows + EXCEL_MAX_ROWS - 1) // EXCEL_MAX_ROWS)

        for sheet_idx in range(num_sheets):
            if self._is_cancelled:
                wb.close()
                return

            sheet_name = f"数据_{sheet_idx + 1}" if num_sheets > 1 else "数据"
            ws = wb.create_sheet(title=sheet_name)

            header_row = []
            for col_name in columns:
                cell = ws.cell(column=len(header_row) + 1, value=col_name)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
                header_row.append(cell)
            ws.append(header_row)

            row_start = sheet_idx * EXCEL_MAX_ROWS
            row_end = min(row_start + EXCEL_MAX_ROWS, total_rows)

            chunk_size = 50000
            for chunk_start in range(row_start, row_end, chunk_size):
                if self._is_cancelled:
                    wb.close()
                    return

                chunk_end = min(chunk_start + chunk_size, row_end)
                chunk = self._df[chunk_start:chunk_end]

                for row in chunk.iter_rows(named=False):
                    ws.append(list(row))

                progress = 30 + int(60 * chunk_end / total_rows)
                self.progress.emit(progress, f"正在写入 {chunk_end:,}/{total_rows:,}...")

        self.progress.emit(95, "正在保存文件...")
        wb.save(self._file_path)
        wb.close()

        self.progress.emit(100, "导出完成")
        self.finished.emit(self._file_path)


def generate_export_filename(original_path: str, export_format: str, suffix: str = "") -> str:
    """生成导出文件名"""
    if original_path:
        base_name = os.path.splitext(os.path.basename(original_path))[0]
        dir_name = os.path.dirname(original_path)
    else:
        base_name = "数据"
        dir_name = os.path.expanduser("~/文档")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = ".xlsx" if export_format == "excel" else ".csv"
    filename = f"{base_name}{suffix}_{timestamp}{ext}"
    return os.path.join(dir_name, filename)
