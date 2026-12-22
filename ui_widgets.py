import math
import time
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class ThinkingSpinner(QWidget):
    """Smooth antialiased rotating star + sweeping arc spinner (cross-platform, QPainter-based)."""

    def __init__(self, size: int = 22, color: str = "#6366F1", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._size = size
        self._color = QColor(color)
        self._accent = QColor("#38BDF8")
        self._angle = 0.0
        self._pulse = 0.0
        self._running = False

        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.setInterval(16)  # ~60 FPS
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._running = True
        self.setVisible(True)
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        self._running = False
        self._timer.stop()
        self.setVisible(False)

    def _tick(self) -> None:
        self._angle = (self._angle + 4.2) % 360.0
        self._pulse = (self._pulse + 0.08) % (2.0 * math.pi)
        self.update()

    def paintEvent(self, event) -> None:
        if not self._running:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w = self.width()
        h = self.height()
        cx, cy = w / 2.0, h / 2.0
        radius = min(w, h) / 2.0 - 2.5

        # Subtle background track ring
        track_pen = QPen(QColor(99, 102, 241, 45), max(2.0, self._size * 0.09))
        track_pen.setCapStyle(Qt.RoundCap)
        painter.setPen(track_pen)
        rect = QRectF(cx - radius, cy - radius, radius * 2.0, radius * 2.0)
        painter.drawEllipse(rect)

        # Sweeping primary arc
        arc_pen = QPen(self._color, max(2.0, self._size * 0.1))
        arc_pen.setCapStyle(Qt.RoundCap)
        painter.setPen(arc_pen)
        start_angle_16 = int(-self._angle * 16)
        span_angle_16 = int(-115 * 16)
        painter.drawArc(rect, start_angle_16, span_angle_16)

        # Secondary counter-orbiting accent arc
        acc_pen = QPen(self._accent, max(1.6, self._size * 0.075))
        acc_pen.setCapStyle(Qt.RoundCap)
        painter.setPen(acc_pen)
        painter.drawArc(rect, int((self._angle * 1.4 + 180) * 16), int(-55 * 16))

        # Rotating 6-ray Claude-inspired spark in the center
        spark_radius = radius * (0.44 + 0.08 * math.sin(self._pulse))
        spark_alpha = int(175 + 75 * math.sin(self._pulse))
        spark_color = QColor(self._accent.red(), self._accent.green(), self._accent.blue(), spark_alpha)
        spark_pen = QPen(spark_color, max(1.4, self._size * 0.07))
        spark_pen.setCapStyle(Qt.RoundCap)
        painter.setPen(spark_pen)

        base_rad = math.radians(self._angle * 0.65)
        for i in range(6):
            theta = base_rad + i * (math.pi / 3.0)
            x1 = cx + math.cos(theta) * (spark_radius * 0.25)
            y1 = cy + math.sin(theta) * (spark_radius * 0.25)
            x2 = cx + math.cos(theta) * spark_radius
            y2 = cy + math.sin(theta) * spark_radius
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        painter.end()


class InlineThinkingIndicator(QWidget):
    """Compact inline spinner + animated label + elapsed timer for forms and toolbars."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._base_text = "Working"
        self._start_ts = 0.0
        self._dot_step = 0

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.spinner = ThinkingSpinner(size=18)
        layout.addWidget(self.spinner)

        self.label = QLabel("")
        self.label.setStyleSheet("color: #93C5FD; font-size: 12.5px; font-weight: 600;")
        layout.addWidget(self.label)
        layout.addStretch()

        self._text_timer = QTimer(self)
        self._text_timer.setInterval(300)
        self._text_timer.timeout.connect(self._update_text)

        self.setVisible(False)

    def start(self, text: str) -> None:
        self._base_text = text.rstrip(".")
        self._start_ts = time.monotonic()
        self._dot_step = 0
        self.setVisible(True)
        self.spinner.start()
        self._update_text()
        self._text_timer.start()

    def stop(self) -> None:
        self._text_timer.stop()
        self.spinner.stop()
        self.setVisible(False)

    def _update_text(self) -> None:
        self._dot_step = (self._dot_step + 1) % 4
        dots = "." * self._dot_step
        elapsed = time.monotonic() - self._start_ts
        self.label.setText(f"{self._base_text}{dots}  ({elapsed:.1f}s)")


class ThinkingBanner(QFrame):
    """Prominent animated Thinking card shown in the Decompose results area during execution."""

    def __init__(self, planner_model: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("ThinkingCard")
        self._planner_model = planner_model
        self._start_ts = time.monotonic()
        self._dot_step = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 34, 24, 34)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignCenter)

        spinner_row = QHBoxLayout()
        spinner_row.setAlignment(Qt.AlignCenter)
        self.spinner = ThinkingSpinner(size=44)
        spinner_row.addWidget(self.spinner)
        layout.addLayout(spinner_row)

        self.title_lbl = QLabel("Thinking...")
        self.title_lbl.setAlignment(Qt.AlignCenter)
        self.title_lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #F8FAFC;")
        layout.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(
            f"Analyzing your prompt with {planner_model} and routing each step to the optimal model"
        )
        self.sub_lbl.setAlignment(Qt.AlignCenter)
        self.sub_lbl.setWordWrap(True)
        self.sub_lbl.setStyleSheet("font-size: 12.5px; color: #94A3B8;")
        layout.addWidget(self.sub_lbl)

        self.elapsed_lbl = QLabel("Elapsed: 0.0s")
        self.elapsed_lbl.setAlignment(Qt.AlignCenter)
        self.elapsed_lbl.setStyleSheet(
            "font-size: 11.5px; color: #38BDF8; font-weight: 600; font-family: 'SF Mono', 'Cascadia Code', 'Consolas', monospace;"
        )
        layout.addWidget(self.elapsed_lbl)

        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._tick_text)
        self.spinner.start()
        self._timer.start()

    def _tick_text(self) -> None:
        self._dot_step = (self._dot_step + 1) % 4
        dots = "." * self._dot_step
        elapsed = time.monotonic() - self._start_ts
        self.title_lbl.setText(f"Thinking{dots}")
        self.elapsed_lbl.setText(f"Elapsed: {elapsed:.1f}s")

    def stop(self) -> None:
        self._timer.stop()
        self.spinner.stop()
