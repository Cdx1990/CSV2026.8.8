"""CSV文件加载模块 - 支持编码检测、分块加载、Polars引擎"""
import os
from PyQt5.QtCore import QThread, pyqtSignal
import polars as pl

from .utils import detect_encoding


class CSVLoaderWorker(QThread):
    """CSV文件加载工作线程"""
    progress = pyqtSignal(int, str)  # 百分比, 状态描述
    finished = pyqtSignal(object, str, str)  # DataFrame, 编码, 文件路径
    error = pyqtSignal(str)

    def __init__(self, file_path: str, separator: str = None):
        super().__init__()
        self.file_path = file_path
        self.separator = separator
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        try:
            self.progress.emit(5, "正在检测文件编码...")
            encoding = detect_encoding(self.file_path)

            if self._is_cancelled:
                return

            # GBK/GB18030/Big5等非UTF编码需先转码
            # UTF-8系列(utf-8, utf-8-sig, utf-8-bom等)和ASCII都可以用utf8-lossy读取
            need_transcode = encoding.lower() not in (
                'utf-8', 'ascii', 'utf-8-sig', 'utf8', 'utf-8-bom'
            )
            file_to_read = self.file_path

            if need_transcode:
                self.progress.emit(10, "正在转码文件为UTF-8...")
                import tempfile
                tmp = tempfile.NamedTemporaryFile(
                    mode='w', encoding='utf-8', suffix='.csv', delete=False
                )
                try:
                    with open(self.file_path, 'r', encoding=encoding, errors='replace') as src:
                        for chunk in iter(lambda: src.read(8 * 1024 * 1024), ''):
                            tmp.write(chunk)
                    tmp.close()
                    file_to_read = tmp.name
                except Exception:
                    tmp.close()
                    file_to_read = self.file_path
                    need_transcode = False

            # Polars只接受utf8或utf8-lossy，用utf8-lossy兼容所有UTF-8变体
            polars_encoding = 'utf8-lossy'

            self.progress.emit(15, "正在读取文件...")

            # 检测分隔符
            sep = self.separator if self.separator else self._detect_separator()

            self.progress.emit(25, "正在解析CSV数据...")

            # 使用Polars流式读取大文件
            file_size = os.path.getsize(file_to_read)
            use_streaming = file_size > 100 * 1024 * 1024  # 大于100MB使用流式

            if use_streaming:
                # 流式读取并收集
                self.progress.emit(30, "正在流式加载大数据文件...")
                df = pl.scan_csv(
                    file_to_read,
                    encoding=polars_encoding,
                    separator=sep,
                    ignore_errors=True,
                    truncate_ragged_lines=True,
                    null_values=["", "NULL", "null", "NaN", "nan"],
                ).collect()

                if self._is_cancelled:
                    if need_transcode:
                        try: os.unlink(tmp.name)
                        except: pass
                    return
                self.progress.emit(85, "正在优化数据类型...")
            else:
                # 小文件直接读取
                df = pl.read_csv(
                    file_to_read,
                    encoding=polars_encoding,
                    separator=sep,
                    ignore_errors=True,
                    truncate_ragged_lines=True,
                    null_values=["", "NULL", "null", "NaN", "nan"],
                )

            # 清理临时文件
            if need_transcode:
                try: os.unlink(tmp.name)
                except: pass

            if self._is_cancelled:
                return

            self.progress.emit(90, "正在优化列数据类型...")
            # 优化数据类型，减少内存占用
            df = self._optimize_dtypes(df)

            self.progress.emit(95, "正在生成预览数据...")
            self.progress.emit(100, "加载完成")
            self.finished.emit(df, encoding, self.file_path)

        except Exception as e:
            self.error.emit(f"加载文件失败: {str(e)}")

    def _detect_separator(self) -> str:
        """自动检测分隔符"""
        try:
            with open(self.file_path, 'r', encoding='utf-8', errors='ignore') as f:
                first_line = f.readline()
        except Exception:
            return ','

        # 统计各分隔符出现次数
        separators = {'\t': 0, ';': 0, ',': 0, '|': 0}
        for sep in separators:
            separators[sep] = first_line.count(sep)

        # 选择出现次数最多的分隔符
        best_sep = max(separators, key=separators.get)
        if separators[best_sep] == 0:
            return ','
        return best_sep

    def _optimize_dtypes(self, df: pl.DataFrame) -> pl.DataFrame:
        """优化列数据类型，减少内存占用"""
        exprs = []
        for col in df.columns:
            dtype = df[col].dtype
            if dtype == pl.Float64:
                exprs.append(pl.col(col).cast(pl.Float32, strict=False))
            elif dtype == pl.Int64:
                # 尝试缩小整数范围
                col_min = df[col].min()
                col_max = df[col].max()
                if col_min is not None and col_max is not None:
                    if col_min >= 0:
                        if col_max < 256:
                            exprs.append(pl.col(col).cast(pl.UInt8, strict=False))
                        elif col_max < 65536:
                            exprs.append(pl.col(col).cast(pl.UInt16, strict=False))
                        elif col_max < 4294967296:
                            exprs.append(pl.col(col).cast(pl.UInt32, strict=False))
                        else:
                            exprs.append(pl.col(col))
                    else:
                        if col_min >= -128 and col_max < 128:
                            exprs.append(pl.col(col).cast(pl.Int8, strict=False))
                        elif col_min >= -32768 and col_max < 32768:
                            exprs.append(pl.col(col).cast(pl.Int16, strict=False))
                        elif col_min >= -2147483648 and col_max < 2147483648:
                            exprs.append(pl.col(col).cast(pl.Int32, strict=False))
                        else:
                            exprs.append(pl.col(col))
                else:
                    exprs.append(pl.col(col))
            elif dtype == pl.Utf8:
                # 不再转Categorical，避免CategoricalRemappingWarning
                # Utf8在Polars中已经足够高效
                exprs.append(pl.col(col))
            else:
                exprs.append(pl.col(col))

        if exprs:
            try:
                df = df.with_columns(exprs)
            except Exception:
                pass  # 如果优化失败，使用原始类型

        return df
