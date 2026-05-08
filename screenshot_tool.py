import sys
import os
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLabel, QFileDialog, 
                             QColorDialog, QSpinBox, QComboBox, QMessageBox, QInputDialog,
                             QSizePolicy)
from PyQt5.QtGui import QPixmap, QPainter, QPen, QColor, QFont, QImage, QCursor
from PyQt5.QtCore import Qt, QPoint, QRect, pyqtSignal
from PIL import ImageGrab, Image
import pytesseract

TESSERACT_PATH = None


class ScreenshotArea(QWidget):
    screenshot_taken = pyqtSignal(QPixmap)
    
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        
        self.start_pos = None
        self.end_pos = None
        self.is_drawing = False
        self.screen_pixmap = None
        
    def start_screenshot(self):
        self.screen_pixmap = QApplication.primaryScreen().grabWindow(QApplication.desktop().winId())
        self.setGeometry(QApplication.desktop().screenGeometry())
        self.showFullScreen()
        
    def paintEvent(self, event):
        if self.screen_pixmap is None:
            return
            
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.screen_pixmap)
        
        if self.start_pos and self.end_pos:
            rect = self.get_rect()
            
            black_pen = QPen(QColor(0, 0, 0), 3)
            painter.setPen(black_pen)
            painter.drawRect(rect)
            
            inner_rect = QRect(rect.x() + 3, rect.y() + 3, rect.width() - 6, rect.height() - 6)
            painter.fillRect(inner_rect, QColor(0, 0, 0, 100))
            
            red_pen = QPen(QColor(255, 0, 0), 2)
            painter.setPen(red_pen)
            painter.drawRect(inner_rect)
        
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.start_pos = event.pos()
            self.is_drawing = True
            
    def mouseMoveEvent(self, event):
        if self.is_drawing:
            self.end_pos = event.pos()
            self.update()
            
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.is_drawing:
            self.end_pos = event.pos()
            self.is_drawing = False
            
            rect = self.get_rect()
            if rect.width() > 10 and rect.height() > 10:
                screenshot = self.screen_pixmap.copy(rect)
                self.screenshot_taken.emit(screenshot)
                self.close()
                
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
            
    def get_rect(self):
        if not self.start_pos or not self.end_pos:
            return QRect()
        x1 = min(self.start_pos.x(), self.end_pos.x())
        y1 = min(self.start_pos.y(), self.end_pos.y())
        x2 = max(self.start_pos.x(), self.end_pos.x())
        y2 = max(self.start_pos.y(), self.end_pos.y())
        return QRect(x1, y1, x2 - x1, y2 - y1)


class ImageEditor(QWidget):
    def __init__(self):
        super().__init__()
        self.image = None
        self.original_image = None
        self.history = []
        self.current_tool = 'draw'
        self.pen_color = QColor(255, 0, 0)
        self.pen_width = 3
        self.text_color = QColor(255, 0, 0)
        self.text_size = 24
        self.is_drawing = False
        self.last_point = QPoint()
        self.start_point = QPoint()
        self.temp_image = None
        self.text_input = ''
        
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        
        tool_layout = QHBoxLayout()
        tool_layout.setSpacing(8)
        tool_layout.setContentsMargins(5, 5, 5, 5)
        
        self.draw_btn = QPushButton('画笔')
        self.draw_btn.clicked.connect(lambda: self.set_tool('draw'))
        self.draw_btn.setStyleSheet('background-color: #e0e0e0; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        self.draw_btn.setFixedSize(60, 32)
        tool_layout.addWidget(self.draw_btn)
        
        self.line_btn = QPushButton('直线')
        self.line_btn.clicked.connect(lambda: self.set_tool('line'))
        self.line_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        self.line_btn.setFixedSize(60, 32)
        tool_layout.addWidget(self.line_btn)
        
        self.rect_btn = QPushButton('矩形')
        self.rect_btn.clicked.connect(lambda: self.set_tool('rect'))
        self.rect_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        self.rect_btn.setFixedSize(60, 32)
        tool_layout.addWidget(self.rect_btn)
        
        self.arrow_btn = QPushButton('箭头')
        self.arrow_btn.clicked.connect(lambda: self.set_tool('arrow'))
        self.arrow_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        self.arrow_btn.setFixedSize(60, 32)
        tool_layout.addWidget(self.arrow_btn)
        
        self.text_btn = QPushButton('文字')
        self.text_btn.clicked.connect(lambda: self.set_tool('text'))
        self.text_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        self.text_btn.setFixedSize(60, 32)
        tool_layout.addWidget(self.text_btn)
        
        self.eraser_btn = QPushButton('橡皮擦')
        self.eraser_btn.clicked.connect(lambda: self.set_tool('eraser'))
        self.eraser_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        self.eraser_btn.setFixedSize(70, 32)
        tool_layout.addWidget(self.eraser_btn)
        
        tool_layout.addStretch()
        
        self.ocr_btn = QPushButton('文字识别')
        self.ocr_btn.clicked.connect(self.recognize_text)
        self.ocr_btn.setStyleSheet('background-color: #4CAF50; color: white; border: none; padding: 6px 12px; border-radius: 4px;')
        self.ocr_btn.setFixedSize(80, 32)
        tool_layout.addWidget(self.ocr_btn)
        
        self.version_btn = QPushButton('版本信息')
        self.version_btn.clicked.connect(self.show_version_info)
        self.version_btn.setStyleSheet('background-color: #2196F3; color: white; border: none; padding: 6px 12px; border-radius: 4px;')
        self.version_btn.setFixedSize(80, 32)
        tool_layout.addWidget(self.version_btn)
        
        tool_layout.addStretch()
        
        self.color_btn = QPushButton('选择颜色')
        self.color_btn.clicked.connect(self.choose_color)
        self.color_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        self.color_btn.setFixedSize(80, 32)
        tool_layout.addWidget(self.color_btn)
        
        tool_layout.addWidget(QLabel('线宽:'))
        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, 50)
        self.width_spin.setValue(3)
        self.width_spin.valueChanged.connect(self.set_width)
        self.width_spin.setFixedWidth(60)
        tool_layout.addWidget(self.width_spin)
        
        tool_layout.addWidget(QLabel('文字颜色:'))
        self.text_color_btn = QPushButton('')
        self.text_color_btn.clicked.connect(self.choose_text_color)
        self.text_color_btn.setStyleSheet('background-color: red; border: 1px solid #ccc; border-radius: 4px;')
        self.text_color_btn.setFixedSize(32, 32)
        tool_layout.addWidget(self.text_color_btn)
        
        tool_layout.addWidget(QLabel('字体大小:'))
        self.text_size_spin = QSpinBox()
        self.text_size_spin.setRange(8, 72)
        self.text_size_spin.setValue(24)
        self.text_size_spin.valueChanged.connect(self.set_text_size)
        self.text_size_spin.setFixedWidth(60)
        tool_layout.addWidget(self.text_size_spin)
        
        self.undo_btn = QPushButton('撤销')
        self.undo_btn.clicked.connect(self.undo)
        self.undo_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        self.undo_btn.setFixedSize(60, 32)
        tool_layout.addWidget(self.undo_btn)
        
        tool_layout.addStretch()
        
        tool_layout.addWidget(QLabel('缩放:'))
        
        self.zoom_in_btn = QPushButton('+')
        self.zoom_in_btn.clicked.connect(self.zoom_in)
        self.zoom_in_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 16px; border-radius: 4px;')
        self.zoom_in_btn.setFixedSize(36, 32)
        tool_layout.addWidget(self.zoom_in_btn)
        
        self.zoom_out_btn = QPushButton('-')
        self.zoom_out_btn.clicked.connect(self.zoom_out)
        self.zoom_out_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 16px; border-radius: 4px;')
        self.zoom_out_btn.setFixedSize(36, 32)
        tool_layout.addWidget(self.zoom_out_btn)
        
        self.zoom_reset_btn = QPushButton('100%')
        self.zoom_reset_btn.clicked.connect(self.zoom_reset)
        self.zoom_reset_btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        self.zoom_reset_btn.setFixedSize(60, 32)
        tool_layout.addWidget(self.zoom_reset_btn)
        
        self.zoom_label = QLabel('100%')
        self.zoom_label.setFixedWidth(50)
        self.zoom_label.setAlignment(Qt.AlignCenter)
        tool_layout.addWidget(self.zoom_label)
        
        layout.addLayout(tool_layout)
        
        self.canvas = QLabel()
        self.canvas.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.canvas.setMouseTracking(True)
        self.canvas.mousePressEvent = self.canvas_mouse_press
        self.canvas.mouseMoveEvent = self.canvas_mouse_move
        self.canvas.mouseReleaseEvent = self.canvas_mouse_release
        self.canvas.setStyleSheet('border: 3px solid black; background-color: #f5f5f5;')
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        self.zoom_factor = 1.0
        
        layout.addWidget(self.canvas)
        
        self.setLayout(layout)
        
    def set_image(self, pixmap):
        self.image = pixmap.copy()
        self.original_image = pixmap.copy()
        self.history = []
        self.update_canvas()
        
    def update_canvas(self):
        if self.image:
            scaled_image = self.image.scaled(
                int(self.image.width() * self.zoom_factor),
                int(self.image.height() * self.zoom_factor),
                Qt.KeepAspectRatio
            )
            self.canvas.setPixmap(scaled_image)
            
    def zoom_in(self):
        if self.zoom_factor < 4.0:
            self.zoom_factor += 0.25
            self.update_zoom_display()
            self.update_canvas()
            
    def zoom_out(self):
        if self.zoom_factor > 0.25:
            self.zoom_factor -= 0.25
            self.update_zoom_display()
            self.update_canvas()
            
    def zoom_reset(self):
        self.zoom_factor = 1.0
        self.update_zoom_display()
        self.update_canvas()
        
    def update_zoom_display(self):
        self.zoom_label.setText(f'{int(self.zoom_factor * 100)}%')
            
    def set_tool(self, tool):
        self.current_tool = tool
        for btn in [self.draw_btn, self.line_btn, self.rect_btn, self.arrow_btn, self.text_btn, self.eraser_btn]:
            btn.setStyleSheet('background-color: #ffffff; border: 1px solid #ccc; padding: 6px 12px; border-radius: 4px;')
        if tool == 'draw':
            self.draw_btn.setStyleSheet('background-color: #e0e0e0; border: 1px solid #999; padding: 6px 12px; border-radius: 4px;')
        elif tool == 'line':
            self.line_btn.setStyleSheet('background-color: #e0e0e0; border: 1px solid #999; padding: 6px 12px; border-radius: 4px;')
        elif tool == 'rect':
            self.rect_btn.setStyleSheet('background-color: #e0e0e0; border: 1px solid #999; padding: 6px 12px; border-radius: 4px;')
        elif tool == 'arrow':
            self.arrow_btn.setStyleSheet('background-color: #e0e0e0; border: 1px solid #999; padding: 6px 12px; border-radius: 4px;')
        elif tool == 'text':
            self.text_btn.setStyleSheet('background-color: #e0e0e0; border: 1px solid #999; padding: 6px 12px; border-radius: 4px;')
        elif tool == 'eraser':
            self.eraser_btn.setStyleSheet('background-color: #e0e0e0; border: 1px solid #999; padding: 6px 12px; border-radius: 4px;')
            
    def choose_color(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self.pen_color = color
            
    def choose_text_color(self):
        color = QColorDialog.getColor(self.text_color)
        if color.isValid():
            self.text_color = color
            self.text_color_btn.setStyleSheet(f'background-color: {color.name()}; border: 1px solid #ccc; border-radius: 4px;')
            
    def set_width(self, width):
        self.pen_width = width
        
    def set_text_size(self, size):
        self.text_size = size
        
    def save_history(self):
        self.history.append(self.image.copy())
        
    def undo(self):
        if self.history:
            self.image = self.history.pop()
            self.update_canvas()
            
    def canvas_mouse_press(self, event):
        if event.button() == Qt.LeftButton and self.image:
            self.save_history()
            self.is_drawing = True
            self.last_point = event.pos()
            self.start_point = event.pos()
            self.temp_image = self.image.copy()
            
    def canvas_mouse_move(self, event):
        if self.is_drawing and self.image:
            if self.current_tool in ['line', 'rect', 'arrow']:
                self.image = self.temp_image.copy()
                painter = QPainter(self.image)
                pen = QPen(self.pen_color, self.pen_width)
                painter.setPen(pen)
                
                if self.current_tool == 'line':
                    painter.drawLine(self.start_point, event.pos())
                elif self.current_tool == 'rect':
                    painter.drawRect(QRect(self.start_point, event.pos()))
                elif self.current_tool == 'arrow':
                    self.draw_arrow(painter, self.start_point, event.pos())
                    
                painter.end()
                self.update_canvas()
            elif self.current_tool == 'draw':
                painter = QPainter(self.image)
                pen = QPen(self.pen_color, self.pen_width)
                pen.setCapStyle(Qt.RoundCap)
                painter.setPen(pen)
                painter.drawLine(self.last_point, event.pos())
                self.last_point = event.pos()
                painter.end()
                self.update_canvas()
            elif self.current_tool == 'eraser':
                painter = QPainter(self.image)
                pen = QPen(QColor(255, 255, 255), self.pen_width * 3)
                pen.setCapStyle(Qt.RoundCap)
                painter.setPen(pen)
                painter.drawLine(self.last_point, event.pos())
                self.last_point = event.pos()
                painter.end()
                self.update_canvas()
                
    def canvas_mouse_release(self, event):
        if event.button() == Qt.LeftButton and self.is_drawing:
            self.is_drawing = False
            if self.current_tool == 'text':
                text, ok = QInputDialog.getText(self, '输入文字', '请输入要添加的文字:')
                if ok and text:
                    painter = QPainter(self.image)
                    pen = QPen(self.text_color, self.pen_width)
                    painter.setPen(pen)
                    font = QFont('Arial', self.text_size)
                    painter.setFont(font)
                    painter.drawText(self.start_point, text)
                    painter.end()
                    self.update_canvas()
                    
    def draw_arrow(self, painter, start, end):
        painter.drawLine(start, end)
        
        dx = end.x() - start.x()
        dy = end.y() - start.y()
        length = (dx ** 2 + dy ** 2) ** 0.5
        if length == 0:
            return
            
        arrow_len = 20
        angle = 3.14159 / 6
        
        dx /= length
        dy /= length
        
        p1 = QPoint(
            int(end.x() - dx * arrow_len - dy * arrow_len * 0.5),
            int(end.y() - dy * arrow_len + dx * arrow_len * 0.5)
        )
        p2 = QPoint(
            int(end.x() - dx * arrow_len + dy * arrow_len * 0.5),
            int(end.y() - dy * arrow_len - dx * arrow_len * 0.5)
        )
        
        painter.drawLine(end, p1)
        painter.drawLine(end, p2)
        
    def recognize_text(self):
        if not self.image:
            QMessageBox.warning(self, '提示', '请先截图或打开一张图片')
            return
            
        global TESSERACT_PATH
        
        if not TESSERACT_PATH:
            paths = [
                r'C:\Program Files\Tesseract-OCR\tesseract.exe',
                r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
                r'D:\Program Files\Tesseract-OCR\tesseract.exe',
                r'D:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
                r'E:\trae\ocr\tesseract.exe',
                r'E:\trae\ocr\Tesseract-OCR\tesseract.exe'
            ]
            
            found_path = None
            for path in paths:
                if os.path.exists(path):
                    found_path = path
                    break
            
            if not found_path:
                found_path, _ = QFileDialog.getOpenFileName(
                    self, '选择 Tesseract OCR 可执行文件', '', '可执行文件 (*.exe)'
                )
            
            if found_path and os.path.exists(found_path):
                TESSERACT_PATH = found_path
                pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH
            else:
                QMessageBox.critical(self, '错误', '未找到 Tesseract OCR 引擎。\n\n请从 https://github.com/UB-Mannheim/tesseract/wiki 下载安装。')
                return
                
        tessdata_path = os.path.join(os.path.dirname(TESSERACT_PATH), 'tessdata')
        
        available_langs = []
        if os.path.exists(os.path.join(tessdata_path, 'eng.traineddata')):
            available_langs.append({'label': '英文', 'code': 'eng'})
        if os.path.exists(os.path.join(tessdata_path, 'chi_sim.traineddata')):
            available_langs.append({'label': '中文', 'code': 'chi_sim'})
            if 'eng' in [l['code'] for l in available_langs]:
                available_langs.append({'label': '中英文混合', 'code': 'chi_sim+eng'})
        
        if not available_langs:
            QMessageBox.critical(self, '错误', '未找到任何语言包！\n\n请确保 Tesseract OCR 已正确安装并包含语言包。')
            return
            
        if len(available_langs) == 1 and available_langs[0]['code'] == 'eng':
            reply = QMessageBox.question(self, '仅英文可用', 
                '检测到仅安装了英文语言包，无法识别中文。\n\n是否继续使用英文模式识别？\n\n如需识别中文，请安装中文语言包(chi_sim.traineddata)',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if reply != QMessageBox.Yes:
                return
            
        lang_labels = [opt['label'] for opt in available_langs]
        
        selected_label, ok = QInputDialog.getItem(self, '选择语言', '请选择识别语言:', lang_labels, 0, False)
        if not ok:
            return
            
        selected_lang = next(opt['code'] for opt in available_langs if opt['label'] == selected_label)
        
        qimage = self.image.toImage()
        width = qimage.width()
        height = qimage.height()
        
        qimage = qimage.convertToFormat(QImage.Format_RGB888)
        bytes_per_line = qimage.bytesPerLine()
        ptr = qimage.bits()
        ptr.setsize(height * bytes_per_line)
        img = Image.frombytes('RGB', (width, height), ptr.asstring(height * bytes_per_line))
        
        img = img.convert('L')
        img = img.point(lambda x: 0 if x < 128 else 255, '1')
        
        custom_config = r'--oem 3 --psm 6'
        
        try:
            text = pytesseract.image_to_string(img, lang=selected_lang, config=custom_config)
            
            if text.strip():
                clipboard = QApplication.clipboard()
                clipboard.setText(text)
                
                dialog = QMessageBox()
                dialog.setWindowTitle('识别结果')
                dialog.setText('识别到的文字：\n\n已自动复制到剪贴板')
                dialog.setDetailedText(text)
                dialog.setStandardButtons(QMessageBox.Ok)
                dialog.exec_()
            else:
                QMessageBox.information(self, '提示', '未识别到文字')
        except Exception as e:
            if 'chi_sim' in str(e).lower() and selected_lang != 'eng':
                reply = QMessageBox.question(self, '语言包缺失', 
                    f'未找到中文语言包(chi_sim)，是否尝试使用英文识别？\n\n错误信息：{str(e)}',
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
                if reply == QMessageBox.Yes:
                    try:
                        text = pytesseract.image_to_string(img, lang='eng')
                        if text.strip():
                            clipboard = QApplication.clipboard()
                            clipboard.setText(text)
                            dialog = QMessageBox()
                            dialog.setWindowTitle('识别结果')
                            dialog.setText('识别到的文字（使用英文模式）：\n\n已自动复制到剪贴板')
                            dialog.setDetailedText(text)
                            dialog.setStandardButtons(QMessageBox.Ok)
                            dialog.exec_()
                        else:
                            QMessageBox.information(self, '提示', '未识别到文字')
                    except Exception as eng_e:
                        QMessageBox.critical(self, '错误', f'英文识别也失败：{str(eng_e)}')
            else:
                error_msg = f'识别失败：{str(e)}\n\n'
                error_msg += '可能原因：\n'
                error_msg += '1. 未安装对应语言包\n'
                error_msg += '2. Tesseract 路径不正确\n\n'
                error_msg += '请确保安装 Tesseract 时勾选了中文语言包(chi_sim)'
                QMessageBox.critical(self, '错误', error_msg)
        
    def show_version_info(self):
        info = "截图工具 v1.0\n\n"
        
        try:
            version = pytesseract.get_tesseract_version()
            info += f"Tesseract 版本: {version}\n"
        except Exception as e:
            info += f"Tesseract 版本: 无法获取 ({str(e)})\n"
        
        try:
            langs = pytesseract.get_languages()
            info += f"\n已安装语言包: {', '.join(langs)}"
        except Exception as e:
            info += f"\n语言包信息: 无法获取 ({str(e)})"
        
        info += "\n\n支持的语言代码:\n"
        info += "- eng: 英文\n"
        info += "- chi_sim: 中文(简体)\n"
        info += "- chi_sim+eng: 中英文混合"
        
        QMessageBox.information(self, '版本信息', info)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('截图工具')
        self.setGeometry(100, 100, 1000, 700)
        
        self.screenshot_area = ScreenshotArea()
        self.screenshot_area.screenshot_taken.connect(self.on_screenshot_taken)
        
        self.image_editor = ImageEditor()
        self.setCentralWidget(self.image_editor)
        
        self.create_menu()
        
    def create_menu(self):
        menubar = self.menuBar()
        
        file_menu = menubar.addMenu('文件')
        
        screenshot_action = file_menu.addAction('截图 (F1)')
        screenshot_action.setShortcut('F1')
        screenshot_action.triggered.connect(self.start_screenshot)
        
        save_action = file_menu.addAction('保存 PNG')
        save_action.setShortcut('Ctrl+S')
        save_action.triggered.connect(self.save_image)
        
        exit_action = file_menu.addAction('退出')
        exit_action.setShortcut('Ctrl+Q')
        exit_action.triggered.connect(self.close)
        
    def start_screenshot(self):
        self.hide()
        QApplication.processEvents()
        self.screenshot_area.start_screenshot()
        
    def on_screenshot_taken(self, pixmap):
        self.show()
        self.image_editor.set_image(pixmap)
        
    def save_image(self):
        if self.image_editor.image:
            file_path, _ = QFileDialog.getSaveFileName(
                self, '保存图片', '', 'PNG图片 (*.png)'
            )
            if file_path:
                if not file_path.endswith('.png'):
                    file_path += '.png'
                self.image_editor.image.save(file_path, 'PNG')
                QMessageBox.information(self, '成功', '图片已保存为PNG格式！')


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
