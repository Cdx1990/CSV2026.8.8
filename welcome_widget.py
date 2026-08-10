"""欢迎页组件 - 动态科技感+山水画风格"""

import math
import random

from PyQt5.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt5.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QLinearGradient,
    QPainterPath, QRadialGradient
)
from PyQt5.QtWidgets import QWidget


class Particle:
    """科技感粒子"""
    __slots__ = ('x', 'y', 'vx', 'vy', 'size', 'alpha', 'alpha_dir', 'color')

    def __init__(self, w, h):
        self.x = random.uniform(0, w)
        self.y = random.uniform(h * 0.15, h * 0.85)
        self.vx = random.uniform(-0.15, 0.15)
        self.vy = random.uniform(-0.3, -0.08)
        self.size = random.uniform(1.2, 3.0)
        self.alpha = random.uniform(0.2, 0.8)
        self.alpha_dir = random.uniform(0.005, 0.015)
        self.color = QColor(0, 212, 170)  # #00d4aa

    def update(self, w, h):
        self.x += self.vx
        self.y += self.vy
        self.alpha += self.alpha_dir
        if self.alpha > 0.9 or self.alpha < 0.1:
            self.alpha_dir = -self.alpha_dir
        # 超出边界重置
        if self.y < h * 0.05 or self.x < -10 or self.x > w + 10:
            self.x = random.uniform(0, w)
            self.y = random.uniform(h * 0.6, h * 0.9)
            self.alpha = random.uniform(0.2, 0.5)


class WelcomeWidget(QWidget):
    """动态科技感+山水画风格欢迎页"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(800, 600)
        self.setAcceptDrops(True)

        # 动画帧计数
        self._frame = 0

        # 粒子系统（减少到25个以保证性能）
        self._particles = []

        # 山脉路径缓存
        self._mountain_paths = None
        self._mountain_colors = None
        self._cache_w = 0
        self._cache_h = 0

        # 动画定时器 ~15fps，降低CPU占用
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(66)

        # 文字发光脉冲相位
        self._glow_phase = 0.0

    def stop_animation(self):
        """停止动画，释放CPU"""
        self._timer.stop()

    def start_animation(self):
        """恢复动画"""
        if not self._timer.isActive():
            self._timer.start(66)

    def _tick(self):
        self._frame += 1
        self._glow_phase += 0.04
        w, h = self.width(), self.height()

        # 初始化粒子
        if not self._particles:
            for _ in range(25):
                self._particles.append(Particle(w, h))

        # 更新粒子
        for p in self._particles:
            p.update(w, h)

        # 尺寸变化时重建山脉缓存
        if w != self._cache_w or h != self._cache_h:
            self._build_mountain_cache(w, h)

        self.update()

    def _build_mountain_cache(self, w, h):
        """构建山脉轮廓路径缓存"""
        self._cache_w = w
        self._cache_h = h
        self._mountain_paths = []
        self._mountain_colors = []

        # 三层山脉：远 -> 中 -> 近
        layers = [
            {"base_y": 0.42, "peaks": 6, "amplitude": 0.18, "color": QColor(13, 37, 53, 160)},    # 远山 #0d2535
            {"base_y": 0.52, "peaks": 5, "amplitude": 0.15, "color": QColor(15, 45, 60, 180)},    # 中山
            {"base_y": 0.62, "peaks": 4, "amplitude": 0.12, "color": QColor(26, 58, 74, 200)},    # 近山 #1a3a4a
        ]

        random.seed(42)  # 固定种子保证每次一致
        for layer in layers:
            path = QPainterPath()
            base_y = h * layer["base_y"]
            amp = h * layer["amplitude"]
            peaks = layer["peaks"]

            # 起始点
            path.moveTo(0, base_y)

            # 用贝塞尔曲线绘制山峦轮廓
            segment_w = w / peaks
            for i in range(peaks):
                x0 = i * segment_w
                x1 = (i + 0.5) * segment_w
                x2 = (i + 1) * segment_w

                peak_y = base_y - amp * (0.5 + random.uniform(0, 0.5))
                ctrl1_y = base_y - amp * random.uniform(0.1, 0.3)
                ctrl2_y = base_y - amp * random.uniform(0.1, 0.3)

                path.cubicTo(
                    QPointF(x1 - segment_w * 0.15, ctrl1_y),
                    QPointF(x1 - segment_w * 0.1, peak_y),
                    QPointF(x1, peak_y)
                )
                path.cubicTo(
                    QPointF(x1 + segment_w * 0.1, peak_y),
                    QPointF(x1 + segment_w * 0.15, ctrl2_y),
                    QPointF(x2, base_y + random.uniform(-5, 5))
                )

            # 闭合路径（填充底部）
            path.lineTo(w, h)
            path.lineTo(0, h)
            path.closeSubpath()

            self._mountain_paths.append(path)
            self._mountain_colors.append(layer["color"])

        random.seed()  # 恢复随机

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()

        # 1. 背景渐变 #0a0e1a -> #111827
        bg_grad = QLinearGradient(0, 0, 0, h)
        bg_grad.setColorAt(0.0, QColor(10, 14, 26))
        bg_grad.setColorAt(1.0, QColor(17, 24, 39))
        painter.fillRect(0, 0, w, h, bg_grad)

        # 2. 科技感网格线（在山脉后面）
        self._draw_grid(painter, w, h)

        # 3. 山脉轮廓
        self._draw_mountains(painter, w, h)

        # 4. 水面波纹
        self._draw_water(painter, w, h)

        # 5. 粒子效果
        self._draw_particles(painter)

        # 6. 中央文字
        self._draw_text(painter, w, h)

        painter.end()

    def _draw_grid(self, painter, w, h):
        """绘制极淡科技感网格"""
        pen = QPen(QColor(74, 158, 255, 15))
        pen.setWidthF(0.5)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        spacing = 60
        x = spacing
        while x < w:
            painter.drawLine(int(x), 0, int(x), int(h * 0.75))
            x += spacing
        y = spacing
        while y < h * 0.75:
            painter.drawLine(0, int(y), w, int(y))
            y += spacing

    def _draw_mountains(self, painter, w, h):
        """绘制多层山脉（带发光效果）"""
        if not self._mountain_paths:
            return

        for i, (path, color) in enumerate(zip(self._mountain_paths, self._mountain_colors)):
            # 山脉填充
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(color))
            painter.drawPath(path)

            # 山脉轮廓发光线
            glow_color = QColor(0, 212, 170, 40 + i * 15)  # 近山更亮
            pen = QPen(glow_color)
            pen.setWidthF(1.5)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)

            # 只绘制山脉上边缘（不含底部闭合线）
            # 重新构建只有轮廓的路径
            outline = QPainterPath()
            base_y = h * [0.42, 0.52, 0.62][i]
            amp = h * [0.18, 0.15, 0.12][i]
            peaks = [6, 5, 4][i]

            random.seed(42 + i)
            outline.moveTo(0, base_y)
            segment_w = w / peaks
            for j in range(peaks):
                x0 = j * segment_w
                x1 = (j + 0.5) * segment_w
                x2 = (j + 1) * segment_w
                peak_y = base_y - amp * (0.5 + random.uniform(0, 0.5))
                ctrl1_y = base_y - amp * random.uniform(0.1, 0.3)
                ctrl2_y = base_y - amp * random.uniform(0.1, 0.3)
                outline.cubicTo(
                    QPointF(x1 - segment_w * 0.15, ctrl1_y),
                    QPointF(x1 - segment_w * 0.1, peak_y),
                    QPointF(x1, peak_y)
                )
                outline.cubicTo(
                    QPointF(x1 + segment_w * 0.1, peak_y),
                    QPointF(x1 + segment_w * 0.15, ctrl2_y),
                    QPointF(x2, base_y + random.uniform(-5, 5))
                )
            random.seed()

            # 发光阴影效果
            painter.setPen(Qt.NoPen)
            from PyQt5.QtGui import QPainterPathStroker
            stroker = QPainterPathStroker()
            stroker.setWidth(6)
            stroker.setCapStyle(Qt.RoundCap)
            glow_path = stroker.createStroke(outline)
            painter.fillPath(glow_path, QBrush(QColor(0, 212, 170, 18)))

            # 实际轮廓线
            painter.setPen(pen)
            painter.drawPath(outline)

    def _draw_water(self, painter, w, h):
        """绘制底部水面波纹效果"""
        water_top = h * 0.75
        water_h = h * 0.25

        # 水面基底色
        water_grad = QLinearGradient(0, water_top, 0, h)
        water_grad.setColorAt(0.0, QColor(10, 21, 32, 180))
        water_grad.setColorAt(0.5, QColor(8, 18, 28, 220))
        water_grad.setColorAt(1.0, QColor(6, 14, 22, 250))
        painter.fillRect(QRectF(0, water_top, w, water_h), water_grad)

        # 水面波纹线
        t = self._frame * 0.05
        for row in range(6):
            y_base = water_top + 12 + row * (water_h / 7)
            alpha = max(10, 50 - row * 7)
            pen = QPen(QColor(40, 140, 220, alpha))
            pen.setWidthF(0.8)
            painter.setPen(pen)

            path = QPainterPath()
            path.moveTo(0, y_base)
            for x in range(0, w + 10, 6):
                offset = math.sin(x * 0.015 + t + row * 0.8) * 3
                offset += math.sin(x * 0.008 + t * 0.7 + row * 1.2) * 2
                path.lineTo(x, y_base + offset)
            painter.drawPath(path)

        # 水面顶部反光
        reflect_grad = QLinearGradient(0, water_top, 0, water_top + 20)
        reflect_grad.setColorAt(0.0, QColor(0, 180, 200, 25))
        reflect_grad.setColorAt(1.0, QColor(0, 180, 200, 0))
        painter.fillRect(QRectF(0, water_top, w, 20), reflect_grad)

    def _draw_particles(self, painter):
        """绘制发光粒子"""
        for p in self._particles:
            alpha = int(p.alpha * 255)
            alpha = max(0, min(255, alpha))

            # 发光光晕
            glow_radius = p.size * 4
            glow_grad = QRadialGradient(p.x, p.y, glow_radius)
            glow_grad.setColorAt(0.0, QColor(0, 212, 170, alpha // 3))
            glow_grad.setColorAt(1.0, QColor(0, 212, 170, 0))
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(glow_grad))
            painter.drawEllipse(QRectF(p.x - glow_radius, p.y - glow_radius,
                                       glow_radius * 2, glow_radius * 2))

            # 粒子核心
            core_color = QColor(0, 230, 190, alpha)
            painter.setBrush(QBrush(core_color))
            painter.drawEllipse(QRectF(p.x - p.size, p.y - p.size,
                                       p.size * 2, p.size * 2))

    def _draw_text(self, painter, w, h):
        """绘制中央文字"""
        cx = w / 2
        cy = h * 0.32

        # 应用名称 - 大号字体带发光脉冲
        glow_intensity = 0.5 + 0.5 * math.sin(self._glow_phase)
        title_alpha = int(200 + 55 * glow_intensity)

        # 标题发光背景
        glow_size = 80 + 10 * glow_intensity
        title_glow = QRadialGradient(cx, cy, glow_size)
        title_glow.setColorAt(0.0, QColor(0, 212, 170, int(25 * glow_intensity)))
        title_glow.setColorAt(1.0, QColor(0, 212, 170, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(title_glow))
        painter.drawEllipse(QRectF(cx - glow_size, cy - glow_size,
                                   glow_size * 2, glow_size * 2))

        # 标题文字
        title_font = QFont("Noto Sans CJK SC", 32, QFont.Bold)
        title_font.setStyleStrategy(QFont.PreferAntialias)
        painter.setFont(title_font)

        # 文字发光效果
        from PyQt5.QtGui import QTextOption
        painter.setPen(QPen(QColor(0, 212, 170, int(60 * glow_intensity))))
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            painter.drawText(QRectF(dx * 1.5, cy - 30 + dy * 1.5, w, 60),
                             Qt.AlignHCenter | Qt.AlignVCenter,
                             "CSV高效处理应用")

        # 主文字
        painter.setPen(QColor(232, 232, 240, title_alpha))
        painter.drawText(QRectF(0, cy - 30, w, 60),
                         Qt.AlignHCenter | Qt.AlignVCenter,
                         "CSV高效处理应用")

        # 副标题
        sub_font = QFont("Noto Sans CJK SC", 11)
        painter.setFont(sub_font)
        sub_alpha = int(140 + 40 * glow_intensity)
        painter.setPen(QColor(200, 200, 215, sub_alpha))
        painter.drawText(QRectF(0, cy + 35, w, 30),
                         Qt.AlignHCenter | Qt.AlignVCenter,
                         "拖拽CSV文件到此处打开 | 点击 文件>打开 选择文件")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 尺寸变化时清除缓存，下次paint时重建
        self._cache_w = 0
        self._cache_h = 0

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        # 转发给父窗口处理
        parent = self.parent()
        while parent:
            if hasattr(parent, 'dropEvent'):
                parent.dropEvent(event)
                return
            parent = parent.parent()
