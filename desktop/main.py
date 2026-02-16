"""
Мониторинг конкурентов - Desktop приложение на PyQt6
"""
import sys
import os
import asyncio
import base64
from pathlib import Path
from datetime import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTextEdit, QLineEdit, QFrame, QScrollArea,
    QFileDialog, QStackedWidget, QSplitter, QMessageBox, QProgressBar, QSizePolicy
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt6.QtGui import QPixmap, QFont, QIcon, QDragEnterEvent, QDropEvent

# Добавляем путь к backend для импорта сервисов
sys.path.insert(0, str(Path(__file__).parent.parent))

from styles import DARK_THEME
from backend.services.openai_service import openai_service
from backend.services.parser_service import parser_service
from backend.services.history_service import history_service


class WorkerThread(QThread):
    """Поток для выполнения асинхронных операций"""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
    
    def run(self):
        try:
            # Запускаем асинхронную функцию
            result = asyncio.run(self.coro)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class DropZone(QFrame):
    """Зона для drag & drop изображений"""
    fileDropped = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.setObjectName("uploadZone")
        self.setAcceptDrops(True)
        self.setMaximumHeight(150)
        self.setMinimumHeight(100)
        
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.icon_label = QLabel("📁")
        self.icon_label.setStyleSheet("font-size: 48px;")
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.text_label = QLabel("Перетащите изображение или нажмите для выбора")
        self.text_label.setStyleSheet("color: #94a3b8; font-size: 14px;")
        self.text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.hint_label = QLabel("PNG, JPG, GIF, WEBP до 10MB")
        self.hint_label.setStyleSheet("color: #64748b; font-size: 12px;")
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.preview_label = QLabel()
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.hide()
        
        layout.addWidget(self.icon_label)
        layout.addWidget(self.text_label)
        layout.addWidget(self.hint_label)
        layout.addWidget(self.preview_label)
        
        self.selected_file = None
    
    def mousePressEvent(self, event):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите изображение",
            "",
            "Изображения (*.png *.jpg *.jpeg *.gif *.webp)"
        )
        if file_path:
            self.set_file(file_path)
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet("QFrame#uploadZone { border-color: #06b6d4; background-color: rgba(6, 182, 212, 0.1); }")
    
    def dragLeaveEvent(self, event):
        self.setStyleSheet("")
    
    def dropEvent(self, event: QDropEvent):
        self.setStyleSheet("")
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                self.set_file(file_path)
    
    def set_file(self, file_path: str):
        self.selected_file = file_path
        
        # Показываем превью
        pixmap = QPixmap(file_path)
        if not pixmap.isNull():
            pixmap = pixmap.scaled(300, 200, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.preview_label.setPixmap(pixmap)
            self.preview_label.show()
            self.icon_label.hide()
            self.text_label.setText(Path(file_path).name)
            self.hint_label.setText("Нажмите для замены")
        
        self.fileDropped.emit(file_path)
    
    def clear(self):
        self.selected_file = None
        self.preview_label.hide()
        self.icon_label.show()
        self.text_label.setText("Перетащите изображение или нажмите для выбора")
        self.hint_label.setText("PNG, JPG, GIF, WEBP до 10MB")


class ResultBlock(QFrame):
    """Блок результата анализа"""
    def __init__(self, title: str, items: list, icon: str = "→"):
        super().__init__()
        self.setObjectName("resultBlock")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        
        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        layout.addWidget(title_label)
        
        for item in items:
            item_label = QLabel(f"{icon} {item}")
            item_label.setWordWrap(True)
            item_label.setStyleSheet("color: #94a3b8; margin-left: 8px; line-height: 1.5;")
            layout.addWidget(item_label)


class MainWindow(QMainWindow):
    """Главное окно приложения"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Мониторинг конкурентов | AI Ассистент")
        self.setMinimumSize(1200, 800)
        self.resize(1400, 900)
        
        # Применяем стили
        self.setStyleSheet(DARK_THEME)
        
        # Главный виджет
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Главный layout
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Sidebar
        self.setup_sidebar(main_layout)
        
        # Content area
        self.setup_content(main_layout)
        
        # Текущий worker
        self.current_worker = None
        
        # Проверяем статус системы
        self.update_status()
    
    def setup_sidebar(self, parent_layout):
        """Создание боковой панели"""
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(280)
        
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Logo
        logo = QLabel("⚡ CompetitorAI")
        logo.setObjectName("logo")
        layout.addWidget(logo)
        
        # Navigation
        nav_widget = QWidget()
        nav_layout = QVBoxLayout(nav_widget)
        nav_layout.setContentsMargins(12, 16, 12, 16)
        nav_layout.setSpacing(4)
        
        self.nav_buttons = []
        nav_items = [
            ("📝 Анализ текста", 0),
            ("🖼️ Анализ изображений", 1),
            ("🌐 Парсинг сайта", 2),
            ("⚖️ Сравнение сайтов", 3),
            ("📋 История", 4)
        ]
        
        for text, index in nav_items:
            btn = QPushButton(text)
            btn.setObjectName("navButton")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, idx=index: self.switch_tab(idx))
            nav_layout.addWidget(btn)
            self.nav_buttons.append(btn)
        
        self.nav_buttons[0].setChecked(True)
        
        nav_layout.addStretch()
        
        # Status
        self.status_label = QLabel("● Проверка подключения...")
        self.status_label.setStyleSheet("color: #f59e0b; padding: 16px;")
        nav_layout.addWidget(self.status_label)
        
        layout.addWidget(nav_widget)
        parent_layout.addWidget(sidebar)
    
    def setup_content(self, parent_layout):
        """Создание области контента"""
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(16, 8, 16, 8)
        content_layout.setSpacing(4)
        
        # Header (компактный, минимальные отступы)
        header = QWidget()
        header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 4)
        header_layout.setSpacing(2)
        
        title = QLabel("Мониторинг конкурентов")
        title.setObjectName("title")
        
        subtitle = QLabel("AI-ассистент для анализа конкурентной среды")
        subtitle.setObjectName("subtitle")
        
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        content_layout.addWidget(header, 0)  # не растягивается
        
        # Stacked widget для вкладок (компактный, максимум 1/3 экрана)
        self.stacked_widget = QStackedWidget()
        self.stacked_widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        # Устанавливаем максимальную высоту как 1/3 от высоты окна (примерно 250-300px)
        self.stacked_widget.setMaximumHeight(300)
        
        # Добавляем вкладки
        self.stacked_widget.addWidget(self.create_text_tab())
        self.stacked_widget.addWidget(self.create_image_tab())
        self.stacked_widget.addWidget(self.create_parse_tab())
        self.stacked_widget.addWidget(self.create_compare_tab())
        self.stacked_widget.addWidget(self.create_history_tab())
        
        content_layout.addWidget(self.stacked_widget, 0)  # stretch = 0, не растягивается
        
        # Results area (растягивается, занимает все оставшееся место, всегда виден)
        self.results_scroll = QScrollArea()
        self.results_scroll.setWidgetResizable(True)
        self.results_scroll.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        
        self.results_widget = QWidget()
        self.results_layout = QVBoxLayout(self.results_widget)
        self.results_layout.setContentsMargins(0, 0, 0, 0)
        self.results_layout.setSpacing(8)
        self.results_scroll.setWidget(self.results_widget)
        
        # Показываем results_scroll всегда, даже если результатов нет
        self.results_scroll.show()
        content_layout.addWidget(self.results_scroll, 1)  # stretch = 1, растягивается
        
        # Loading indicator
        self.loading_widget = QWidget()
        loading_layout = QVBoxLayout(self.loading_widget)
        loading_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Indeterminate
        self.progress_bar.setFixedWidth(300)
        
        self.loading_label = QLabel("Анализирую данные...")
        self.loading_label.setStyleSheet("color: #94a3b8; font-size: 16px;")
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        loading_layout.addWidget(self.progress_bar, alignment=Qt.AlignmentFlag.AlignCenter)
        loading_layout.addWidget(self.loading_label)
        
        self.loading_widget.hide()
        content_layout.addWidget(self.loading_widget)
        
        parent_layout.addWidget(content_widget)
    
    def create_text_tab(self) -> QWidget:
        """Вкладка анализа текста"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Card
        card = QFrame()
        card.setObjectName("card")
        card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(8)
        
        title = QLabel("Анализ текста конкурента")
        title.setObjectName("cardTitle")
        
        desc = QLabel("Вставьте текст с сайта конкурента, из рекламы или описания продукта")
        desc.setObjectName("cardDescription")
        
        self.text_input = QTextEdit()
        self.text_input.setPlaceholderText("Вставьте текст конкурента для анализа...\n\nНапример: описание продукта, текст с лендинга, рекламное объявление...")
        self.text_input.setMaximumHeight(120)
        self.text_input.setMinimumHeight(80)
        
        self.analyze_text_btn = QPushButton("⚡ Проанализировать")
        self.analyze_text_btn.setObjectName("primaryButton")
        self.analyze_text_btn.clicked.connect(self.analyze_text)
        
        card_layout.addWidget(title)
        card_layout.addWidget(desc)
        card_layout.addWidget(self.text_input)
        card_layout.addWidget(self.analyze_text_btn)
        
        layout.addWidget(card)
        
        return widget
    
    def create_image_tab(self) -> QWidget:
        """Вкладка анализа изображений"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Card
        card = QFrame()
        card.setObjectName("card")
        card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(8)
        
        title = QLabel("Анализ изображений")
        title.setObjectName("cardTitle")
        
        desc = QLabel("Загрузите скриншот сайта, баннер или фото упаковки конкурента")
        desc.setObjectName("cardDescription")
        
        self.drop_zone = DropZone()
        self.drop_zone.setMaximumHeight(150)
        self.drop_zone.setMinimumHeight(100)
        
        self.analyze_image_btn = QPushButton("⚡ Проанализировать")
        self.analyze_image_btn.setObjectName("primaryButton")
        self.analyze_image_btn.clicked.connect(self.analyze_image)
        
        card_layout.addWidget(title)
        card_layout.addWidget(desc)
        card_layout.addWidget(self.drop_zone)
        card_layout.addWidget(self.analyze_image_btn)
        
        layout.addWidget(card)
        
        return widget
    
    def create_parse_tab(self) -> QWidget:
        """Вкладка парсинга сайта"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Card
        card = QFrame()
        card.setObjectName("card")
        card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(8)
        
        title = QLabel("Парсинг сайта конкурента")
        title.setObjectName("cardTitle")
        
        desc = QLabel("Введите URL сайта для автоматического извлечения и анализа контента")
        desc.setObjectName("cardDescription")
        
        # URL input
        url_layout = QHBoxLayout()
        
        prefix = QLabel("https://")
        prefix.setStyleSheet("background-color: #243049; padding: 8px 12px; border-radius: 8px 0 0 8px; color: #64748b;")
        
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("example.com")
        self.url_input.setStyleSheet("border-radius: 0 8px 8px 0; padding: 8px;")
        
        url_layout.addWidget(prefix)
        url_layout.addWidget(self.url_input)
        
        self.parse_btn = QPushButton("⚡ Парсить и анализировать")
        self.parse_btn.setObjectName("primaryButton")
        self.parse_btn.clicked.connect(self.parse_site)
        
        card_layout.addWidget(title)
        card_layout.addWidget(desc)
        card_layout.addLayout(url_layout)
        card_layout.addWidget(self.parse_btn)
        
        layout.addWidget(card)
        
        return widget
    
    def create_compare_tab(self) -> QWidget:
        """Вкладка сравнения сайтов"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Card
        card = QFrame()
        card.setObjectName("card")
        card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(8)
        
        title = QLabel("Сравнение сайтов")
        title.setObjectName("cardTitle")
        
        desc = QLabel("Введите два URL для сравнительного анализа")
        desc.setObjectName("cardDescription")
        
        # URL 1 input
        url1_layout = QHBoxLayout()
        prefix1 = QLabel("https://")
        prefix1.setStyleSheet("background-color: #243049; padding: 8px 12px; border-radius: 8px 0 0 8px; color: #64748b;")
        self.url1_input = QLineEdit()
        self.url1_input.setPlaceholderText("example.com")
        self.url1_input.setStyleSheet("border-radius: 0 8px 8px 0; padding: 8px;")
        url1_layout.addWidget(prefix1)
        url1_layout.addWidget(self.url1_input)
        
        # URL 2 input
        url2_layout = QHBoxLayout()
        prefix2 = QLabel("https://")
        prefix2.setStyleSheet("background-color: #243049; padding: 8px 12px; border-radius: 8px 0 0 8px; color: #64748b;")
        self.url2_input = QLineEdit()
        self.url2_input.setPlaceholderText("example.org")
        self.url2_input.setStyleSheet("border-radius: 0 8px 8px 0; padding: 8px;")
        url2_layout.addWidget(prefix2)
        url2_layout.addWidget(self.url2_input)
        
        # Load default URLs from config
        from backend.config import settings
        if settings.compare_site1_url:
            self.url1_input.setText(settings.compare_site1_url.replace('https://', '').replace('http://', ''))
        if settings.compare_site2_url:
            self.url2_input.setText(settings.compare_site2_url.replace('https://', '').replace('http://', ''))
        
        self.compare_btn = QPushButton("⚖️ Сравнить сайты")
        self.compare_btn.setObjectName("primaryButton")
        self.compare_btn.clicked.connect(self.compare_sites)
        
        card_layout.addWidget(title)
        card_layout.addWidget(desc)
        card_layout.addLayout(url1_layout)
        card_layout.addLayout(url2_layout)
        card_layout.addWidget(self.compare_btn)
        
        layout.addWidget(card)
        layout.setContentsMargins(0, 0, 0, 0)
        
        return widget
    
    def create_history_tab(self) -> QWidget:
        """Вкладка истории"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Header with clear button
        header = QHBoxLayout()
        
        title = QLabel("История запросов")
        title.setObjectName("cardTitle")
        
        self.clear_history_btn = QPushButton("🗑️ Очистить")
        self.clear_history_btn.setObjectName("secondaryButton")
        self.clear_history_btn.clicked.connect(self.clear_history)
        
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.clear_history_btn)
        
        layout.addLayout(header)
        
        # History scroll area
        self.history_scroll = QScrollArea()
        self.history_scroll.setWidgetResizable(True)
        
        self.history_widget = QWidget()
        self.history_layout = QVBoxLayout(self.history_widget)
        self.history_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self.history_scroll.setWidget(self.history_widget)
        layout.addWidget(self.history_scroll)
        
        return widget
    
    def switch_tab(self, index: int):
        """Переключение вкладок"""
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)
        
        self.stacked_widget.setCurrentIndex(index)
        # results_scroll всегда виден
        
        # Загружаем историю при переключении на вкладку
        if index == 4:
            self.load_history()
    
    def update_status(self):
        """Обновление статуса системы"""
        # Проверяем наличие API ключа
        from backend.config import settings
        if settings.proxy_api_key:
            self.status_label.setText("● Система активна")
            self.status_label.setStyleSheet("color: #10b981; padding: 16px;")
        else:
            self.status_label.setText("● API ключ не настроен")
            self.status_label.setStyleSheet("color: #f59e0b; padding: 16px;")
    
    def show_loading(self, message: str = "Анализирую данные..."):
        """Показать индикатор загрузки"""
        self.loading_label.setText(message)
        self.loading_widget.show()
        # results_scroll всегда виден
        
        # Отключаем кнопки
        self.analyze_text_btn.setEnabled(False)
        self.analyze_image_btn.setEnabled(False)
        self.parse_btn.setEnabled(False)
        if hasattr(self, 'compare_btn'):
            self.compare_btn.setEnabled(False)
    
    def hide_loading(self):
        """Скрыть индикатор загрузки"""
        self.loading_widget.hide()
        
        # Включаем кнопки
        self.analyze_text_btn.setEnabled(True)
        self.analyze_image_btn.setEnabled(True)
        self.parse_btn.setEnabled(True)
        if hasattr(self, 'compare_btn'):
            self.compare_btn.setEnabled(True)
        self.compare_btn.setEnabled(True)
    
    def show_results(self, analysis: dict, result_type: str = "text"):
        """Отображение результатов анализа"""
        # Очищаем предыдущие результаты
        while self.results_layout.count():
            child = self.results_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        
        # Заголовок
        title = QLabel("📊 Результаты анализа")
        title.setObjectName("cardTitle")
        title.setStyleSheet("font-size: 18px; margin-bottom: 16px;")
        self.results_layout.addWidget(title)
        
        if result_type == "text" or result_type == "parse":
            # Сильные стороны
            if analysis.get("strengths"):
                block = ResultBlock("✅ Сильные стороны", analysis["strengths"])
                self.results_layout.addWidget(block)
            
            # Слабые стороны
            if analysis.get("weaknesses"):
                block = ResultBlock("⚠️ Слабые стороны", analysis["weaknesses"])
                self.results_layout.addWidget(block)
            
            # Уникальные предложения
            if analysis.get("unique_offers"):
                block = ResultBlock("⭐ Уникальные предложения", analysis["unique_offers"])
                self.results_layout.addWidget(block)
            
            # Оценка удобства использования
            if "usability_score" in analysis and analysis.get("usability_score", 0) > 0:
                usability_score = analysis["usability_score"]
                usability_frame = QFrame()
                usability_frame.setObjectName("resultBlock")
                usability_layout = QVBoxLayout(usability_frame)
                
                usability_title = QLabel("🎯 Оценка удобства использования")
                usability_title.setObjectName("sectionTitle")
                
                usability_value = QLabel(f"{usability_score}/10")
                usability_value.setStyleSheet("font-size: 32px; font-weight: bold; color: #10b981;")
                
                if analysis.get("usability_analysis"):
                    usability_desc = QLabel(analysis["usability_analysis"])
                    usability_desc.setWordWrap(True)
                    usability_desc.setStyleSheet("color: #94a3b8;")
                    usability_layout.addWidget(usability_desc)
                
                usability_layout.addWidget(usability_title)
                usability_layout.addWidget(usability_value)
                self.results_layout.addWidget(usability_frame)
            
            # Предложения по улучшению удобства
            if analysis.get("usability_improvements"):
                block = ResultBlock("🔧 Предложения по улучшению удобства", analysis["usability_improvements"])
                self.results_layout.addWidget(block)
            
            # Рекомендации
            if analysis.get("recommendations"):
                block = ResultBlock("💡 Рекомендации", analysis["recommendations"])
                self.results_layout.addWidget(block)
            
            # Резюме
            if analysis.get("summary"):
                summary_frame = QFrame()
                summary_frame.setObjectName("resultBlock")
                summary_frame.setStyleSheet("QFrame#resultBlock { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(6, 182, 212, 0.1), stop:1 rgba(139, 92, 246, 0.1)); }")
                summary_layout = QVBoxLayout(summary_frame)
                
                summary_title = QLabel("📝 Резюме")
                summary_title.setObjectName("sectionTitle")
                
                summary_text = QLabel(analysis["summary"])
                summary_text.setWordWrap(True)
                summary_text.setStyleSheet("color: #f1f5f9; font-size: 15px; line-height: 1.6;")
                
                summary_layout.addWidget(summary_title)
                summary_layout.addWidget(summary_text)
                self.results_layout.addWidget(summary_frame)
        
        elif result_type == "image":
            # Описание
            if analysis.get("description"):
                desc_frame = QFrame()
                desc_frame.setObjectName("resultBlock")
                desc_layout = QVBoxLayout(desc_frame)
                
                desc_title = QLabel("🖼️ Описание изображения")
                desc_title.setObjectName("sectionTitle")
                
                desc_text = QLabel(analysis["description"])
                desc_text.setWordWrap(True)
                desc_text.setStyleSheet("color: #94a3b8;")
                
                desc_layout.addWidget(desc_title)
                desc_layout.addWidget(desc_text)
                self.results_layout.addWidget(desc_frame)
            
            # Оценка стиля
            if "visual_style_score" in analysis:
                score = analysis["visual_style_score"]
                score_frame = QFrame()
                score_frame.setObjectName("resultBlock")
                score_layout = QVBoxLayout(score_frame)
                
                score_title = QLabel("⭐ Оценка визуального стиля")
                score_title.setObjectName("sectionTitle")
                
                score_value = QLabel(f"{score}/10")
                score_value.setStyleSheet("font-size: 32px; font-weight: bold; color: #22d3ee;")
                
                if analysis.get("visual_style_analysis"):
                    score_desc = QLabel(analysis["visual_style_analysis"])
                    score_desc.setWordWrap(True)
                    score_desc.setStyleSheet("color: #94a3b8;")
                    score_layout.addWidget(score_desc)
                
                score_layout.addWidget(score_title)
                score_layout.addWidget(score_value)
                self.results_layout.addWidget(score_frame)
            
            # Оценка удобства использования
            if "usability_score" in analysis and analysis.get("usability_score", 0) > 0:
                usability_score = analysis["usability_score"]
                usability_frame = QFrame()
                usability_frame.setObjectName("resultBlock")
                usability_layout = QVBoxLayout(usability_frame)
                
                usability_title = QLabel("🎯 Оценка удобства использования")
                usability_title.setObjectName("sectionTitle")
                
                usability_value = QLabel(f"{usability_score}/10")
                usability_value.setStyleSheet("font-size: 32px; font-weight: bold; color: #10b981;")
                
                if analysis.get("usability_analysis"):
                    usability_desc = QLabel(analysis["usability_analysis"])
                    usability_desc.setWordWrap(True)
                    usability_desc.setStyleSheet("color: #94a3b8;")
                    usability_layout.addWidget(usability_desc)
                
                usability_layout.addWidget(usability_title)
                usability_layout.addWidget(usability_value)
                self.results_layout.addWidget(usability_frame)
            
            # Маркетинговые инсайты
            if analysis.get("marketing_insights"):
                block = ResultBlock("💡 Маркетинговые инсайты", analysis["marketing_insights"])
                self.results_layout.addWidget(block)
            
            # Предложения по улучшению удобства
            if analysis.get("usability_improvements"):
                block = ResultBlock("🔧 Предложения по улучшению удобства", analysis["usability_improvements"])
                self.results_layout.addWidget(block)
            
            # Рекомендации
            if analysis.get("recommendations"):
                block = ResultBlock("📋 Рекомендации", analysis["recommendations"])
                self.results_layout.addWidget(block)
        
        self.results_layout.addStretch()
        self.results_scroll.show()
    
    def _add_analysis_blocks(self, analysis: dict, result_type: str = "text"):
        """Добавление блоков анализа без очистки layout (для использования в сравнении)"""
        if result_type == "text" or result_type == "parse":
            # Сильные стороны
            if analysis.get("strengths"):
                block = ResultBlock("✅ Сильные стороны", analysis["strengths"])
                self.results_layout.addWidget(block)
            
            # Слабые стороны
            if analysis.get("weaknesses"):
                block = ResultBlock("⚠️ Слабые стороны", analysis["weaknesses"])
                self.results_layout.addWidget(block)
            
            # Уникальные предложения
            if analysis.get("unique_offers"):
                block = ResultBlock("⭐ Уникальные предложения", analysis["unique_offers"])
                self.results_layout.addWidget(block)
            
            # Оценка удобства использования
            if "usability_score" in analysis and analysis.get("usability_score", 0) > 0:
                usability_score = analysis["usability_score"]
                usability_frame = QFrame()
                usability_frame.setObjectName("resultBlock")
                usability_layout = QVBoxLayout(usability_frame)
                
                usability_title = QLabel("🎯 Оценка удобства использования")
                usability_title.setObjectName("sectionTitle")
                
                usability_value = QLabel(f"{usability_score}/10")
                usability_value.setStyleSheet("font-size: 32px; font-weight: bold; color: #10b981;")
                
                if analysis.get("usability_analysis"):
                    usability_desc = QLabel(analysis["usability_analysis"])
                    usability_desc.setWordWrap(True)
                    usability_desc.setStyleSheet("color: #94a3b8;")
                    usability_layout.addWidget(usability_desc)
                
                usability_layout.addWidget(usability_title)
                usability_layout.addWidget(usability_value)
                self.results_layout.addWidget(usability_frame)
            
            # Предложения по улучшению удобства
            if analysis.get("usability_improvements"):
                block = ResultBlock("🔧 Предложения по улучшению удобства", analysis["usability_improvements"])
                self.results_layout.addWidget(block)
            
            # Рекомендации
            if analysis.get("recommendations"):
                block = ResultBlock("💡 Рекомендации", analysis["recommendations"])
                self.results_layout.addWidget(block)
            
            # Резюме
            if analysis.get("summary"):
                summary_frame = QFrame()
                summary_frame.setObjectName("resultBlock")
                summary_frame.setStyleSheet("QFrame#resultBlock { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(6, 182, 212, 0.1), stop:1 rgba(139, 92, 246, 0.1)); }")
                summary_layout = QVBoxLayout(summary_frame)
                
                summary_title = QLabel("📝 Резюме")
                summary_title.setObjectName("sectionTitle")
                
                summary_text = QLabel(analysis["summary"])
                summary_text.setWordWrap(True)
                summary_text.setStyleSheet("color: #f1f5f9; font-size: 15px; line-height: 1.6;")
                
                summary_layout.addWidget(summary_title)
                summary_layout.addWidget(summary_text)
                self.results_layout.addWidget(summary_frame)
    
    def show_error(self, message: str):
        """Показать сообщение об ошибке"""
        QMessageBox.critical(self, "Ошибка", message)
    
    # === API методы ===
    
    async def _analyze_text_async(self, text: str):
        """Асинхронный анализ текста"""
        try:
            analysis = await openai_service.analyze_text(text)
            
            # Сохраняем в историю
            history_service.add_entry(
                request_type="text",
                request_summary=text[:100] + "..." if len(text) > 100 else text,
                response_summary=analysis.summary
            )
            
            return {
                "success": True,
                "analysis": {
                    "strengths": analysis.strengths,
                    "weaknesses": analysis.weaknesses,
                    "unique_offers": analysis.unique_offers,
                    "recommendations": analysis.recommendations,
                    "summary": analysis.summary,
                    "usability_score": analysis.usability_score,
                    "usability_analysis": analysis.usability_analysis,
                    "usability_improvements": analysis.usability_improvements
                }
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def analyze_text(self):
        """Анализ текста"""
        text = self.text_input.toPlainText().strip()
        
        if len(text) < 10:
            self.show_error("Введите текст минимум 10 символов")
            return
        
        self.show_loading("Анализирую текст...")
        
        self.current_worker = WorkerThread(self._analyze_text_async(text))
        self.current_worker.finished.connect(self.on_text_analysis_complete)
        self.current_worker.error.connect(lambda e: self.on_error(e))
        self.current_worker.start()
    
    def on_text_analysis_complete(self, result: dict):
        """Обработка результата анализа текста"""
        self.hide_loading()
        
        if result.get("success") and result.get("analysis"):
            self.show_results(result["analysis"], "text")
        else:
            self.show_error(result.get("error", "Неизвестная ошибка"))
    
    async def _analyze_image_async(self, image_path: str):
        """Асинхронный анализ изображения"""
        try:
            # Читаем и кодируем изображение
            with open(image_path, 'rb') as f:
                content = f.read()
            
            image_base64 = base64.b64encode(content).decode('utf-8')
            
            # Определяем MIME тип
            ext = Path(image_path).suffix.lower()
            mime_types = {
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.png': 'image/png',
                '.gif': 'image/gif',
                '.webp': 'image/webp'
            }
            mime_type = mime_types.get(ext, 'image/jpeg')
            
            # Анализируем
            analysis = await openai_service.analyze_image(
                image_base64=image_base64,
                mime_type=mime_type
            )
            
            # Сохраняем в историю
            history_service.add_entry(
                request_type="image",
                request_summary=f"Изображение: {Path(image_path).name}",
                response_summary=analysis.description[:200] if analysis.description else "Анализ изображения"
            )
            
            return {
                "success": True,
                "analysis": {
                    "description": analysis.description,
                    "marketing_insights": analysis.marketing_insights,
                    "visual_style_score": analysis.visual_style_score,
                    "visual_style_analysis": analysis.visual_style_analysis,
                    "recommendations": analysis.recommendations,
                    "usability_score": analysis.usability_score,
                    "usability_analysis": analysis.usability_analysis,
                    "usability_improvements": analysis.usability_improvements
                }
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def analyze_image(self):
        """Анализ изображения"""
        if not self.drop_zone.selected_file:
            self.show_error("Выберите изображение для анализа")
            return
        
        self.show_loading("Анализирую изображение...")
        
        self.current_worker = WorkerThread(self._analyze_image_async(self.drop_zone.selected_file))
        self.current_worker.finished.connect(self.on_image_analysis_complete)
        self.current_worker.error.connect(lambda e: self.on_error(e))
        self.current_worker.start()
    
    def on_image_analysis_complete(self, result: dict):
        """Обработка результата анализа изображения"""
        self.hide_loading()
        
        if result.get("success") and result.get("analysis"):
            self.show_results(result["analysis"], "image")
        else:
            self.show_error(result.get("error", "Неизвестная ошибка"))
    
    async def _parse_site_async(self, url: str):
        """Асинхронный парсинг сайта"""
        try:
            # Добавляем протокол если нужно
            if not url.startswith('http://') and not url.startswith('https://'):
                url = 'https://' + url
            
            # Парсим сайт
            title, h1, first_paragraph, screenshot_bytes, error = await parser_service.parse_url(url)
            
            if error:
                return {"success": False, "error": error}
            
            # Конвертируем скриншот в base64
            screenshot_base64 = parser_service.screenshot_to_base64(screenshot_bytes) if screenshot_bytes else None
            
            # Анализируем
            if screenshot_base64:
                analysis = await openai_service.analyze_website_screenshot(
                    screenshot_base64=screenshot_base64,
                    url=url,
                    title=title,
                    h1=h1,
                    first_paragraph=first_paragraph
                )
            else:
                analysis = await openai_service.analyze_parsed_content(
                    title=title,
                    h1=h1,
                    paragraph=first_paragraph
                )
            
            # Сохраняем в историю
            history_service.add_entry(
                request_type="parse",
                request_summary=f"URL: {url}",
                response_summary=analysis.summary[:100] if analysis.summary else f"Title: {title or 'N/A'}"
            )
            
            return {
                "success": True,
                "data": {
                    "url": url,
                    "title": title,
                    "h1": h1,
                    "first_paragraph": first_paragraph,
                    "analysis": {
                        "strengths": analysis.strengths,
                        "weaknesses": analysis.weaknesses,
                        "unique_offers": analysis.unique_offers,
                        "recommendations": analysis.recommendations,
                        "summary": analysis.summary,
                        "usability_score": analysis.usability_score,
                        "usability_analysis": analysis.usability_analysis,
                        "usability_improvements": analysis.usability_improvements
                    }
                }
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def parse_site(self):
        """Парсинг сайта"""
        url = self.url_input.text().strip()
        
        if not url:
            self.show_error("Введите URL сайта")
            return
        
        self.show_loading("Загружаю и анализирую сайт...")
        
        self.current_worker = WorkerThread(self._parse_site_async(url))
        self.current_worker.finished.connect(self.on_parse_complete)
        self.current_worker.error.connect(lambda e: self.on_error(e))
        self.current_worker.start()
    
    def on_parse_complete(self, result: dict):
        """Обработка результата парсинга"""
        self.hide_loading()
        
        if result.get("success") and result.get("data"):
            data = result["data"]
            if data.get("analysis"):
                self.show_results(data["analysis"], "parse")
            else:
                self.show_error("Не удалось проанализировать сайт")
        else:
            self.show_error(result.get("error", "Неизвестная ошибка"))
    
    async def _compare_sites_async(self, url1: str, url2: str):
        """Асинхронное сравнение сайтов"""
        try:
            # Анализируем первый сайт
            title1, h1_1, first_paragraph1, screenshot1_bytes, error1 = await parser_service.parse_url(url1)
            if error1:
                return {"success": False, "error": f"Ошибка парсинга первого сайта: {error1}"}
            
            screenshot1_base64 = parser_service.screenshot_to_base64(screenshot1_bytes) if screenshot1_bytes else None
            if screenshot1_base64:
                analysis1 = await openai_service.analyze_website_screenshot(
                    screenshot_base64=screenshot1_base64,
                    url=url1,
                    title=title1,
                    h1=h1_1,
                    first_paragraph=first_paragraph1
                )
            else:
                analysis1 = await openai_service.analyze_parsed_content(
                    title=title1,
                    h1=h1_1,
                    paragraph=first_paragraph1
                )
            
            # Анализируем второй сайт
            title2, h1_2, first_paragraph2, screenshot2_bytes, error2 = await parser_service.parse_url(url2)
            if error2:
                return {"success": False, "error": f"Ошибка парсинга второго сайта: {error2}"}
            
            screenshot2_base64 = parser_service.screenshot_to_base64(screenshot2_bytes) if screenshot2_bytes else None
            if screenshot2_base64:
                analysis2 = await openai_service.analyze_website_screenshot(
                    screenshot_base64=screenshot2_base64,
                    url=url2,
                    title=title2,
                    h1=h1_2,
                    first_paragraph=first_paragraph2
                )
            else:
                analysis2 = await openai_service.analyze_parsed_content(
                    title=title2,
                    h1=h1_2,
                    paragraph=first_paragraph2
                )
            
            # Сравниваем сайты
            comparison = await openai_service.compare_sites(
                site1_analysis=analysis1,
                site1_url=url1,
                site2_analysis=analysis2,
                site2_url=url2
            )
            
            # Сохраняем в историю
            history_service.add_entry(
                request_type="compare",
                request_summary=f"Сравнение: {url1} vs {url2}",
                response_summary=comparison.winner_reason[:100] if comparison.winner_reason else f"Победитель: {comparison.winner or 'tie'}"
            )
            
            return {
                "success": True,
                "data": {
                    "site1_url": url1,
                    "site1_analysis": {
                        "strengths": analysis1.strengths,
                        "weaknesses": analysis1.weaknesses,
                        "unique_offers": analysis1.unique_offers,
                        "recommendations": analysis1.recommendations,
                        "summary": analysis1.summary,
                        "usability_score": analysis1.usability_score,
                        "usability_analysis": analysis1.usability_analysis,
                        "usability_improvements": analysis1.usability_improvements
                    },
                    "site2_url": url2,
                    "site2_analysis": {
                        "strengths": analysis2.strengths,
                        "weaknesses": analysis2.weaknesses,
                        "unique_offers": analysis2.unique_offers,
                        "recommendations": analysis2.recommendations,
                        "summary": analysis2.summary,
                        "usability_score": analysis2.usability_score,
                        "usability_analysis": analysis2.usability_analysis,
                        "usability_improvements": analysis2.usability_improvements
                    },
                    "comparison": comparison.comparison,
                    "winner": comparison.winner,
                    "winner_reason": comparison.winner_reason,
                    "recommendations": comparison.recommendations
                }
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def compare_sites(self):
        """Сравнение сайтов"""
        url1 = self.url1_input.text().strip()
        url2 = self.url2_input.text().strip()
        
        if not url1 or not url2:
            self.show_error("Введите оба URL для сравнения")
            return
        
        # Добавляем протокол если нужно
        if not url1.startswith('http://') and not url1.startswith('https://'):
            url1 = 'https://' + url1
        if not url2.startswith('http://') and not url2.startswith('https://'):
            url2 = 'https://' + url2
        
        self.show_loading("Анализирую и сравниваю сайты...")
        
        self.current_worker = WorkerThread(self._compare_sites_async(url1, url2))
        self.current_worker.finished.connect(self.on_compare_complete)
        self.current_worker.error.connect(lambda e: self.on_error(e))
        self.current_worker.start()
    
    def on_compare_complete(self, result: dict):
        """Обработка результата сравнения"""
        self.hide_loading()
        
        if result.get("success") and result.get("data"):
            self.show_comparison_results(result["data"])
        else:
            self.show_error(result.get("error", "Неизвестная ошибка"))
    
    def show_comparison_results(self, data: dict):
        """Отображение результатов сравнения"""
        # Очищаем предыдущие результаты
        while self.results_layout.count():
            child = self.results_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        
        # Заголовок
        title = QLabel("⚖️ Результаты сравнения")
        title.setObjectName("cardTitle")
        title.setStyleSheet("font-size: 18px; margin-bottom: 16px;")
        self.results_layout.addWidget(title)
        
        # Заголовок сравнения
        header_frame = QFrame()
        header_frame.setObjectName("resultBlock")
        header_layout = QHBoxLayout(header_frame)
        
        site1_frame = QFrame()
        site1_layout = QVBoxLayout(site1_frame)
        site1_title = QLabel("Сайт 1")
        site1_title.setStyleSheet("color: #22d3ee; font-weight: bold; font-size: 16px;")
        site1_url = QLabel(data["site1_url"])
        site1_url.setStyleSheet("color: #94a3b8; font-size: 12px;")
        site1_score = QLabel(f"Удобство: {data['site1_analysis']['usability_score']}/10")
        site1_score.setStyleSheet("color: #10b981; font-size: 14px; font-weight: bold;")
        site1_layout.addWidget(site1_title)
        site1_layout.addWidget(site1_url)
        site1_layout.addWidget(site1_score)
        
        vs_label = QLabel("VS")
        vs_label.setStyleSheet("color: #64748b; font-size: 24px; font-weight: bold; padding: 0 20px;")
        vs_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        site2_frame = QFrame()
        site2_layout = QVBoxLayout(site2_frame)
        site2_title = QLabel("Сайт 2")
        site2_title.setStyleSheet("color: #22d3ee; font-weight: bold; font-size: 16px;")
        site2_url = QLabel(data["site2_url"])
        site2_url.setStyleSheet("color: #94a3b8; font-size: 12px;")
        site2_score = QLabel(f"Удобство: {data['site2_analysis']['usability_score']}/10")
        site2_score.setStyleSheet("color: #10b981; font-size: 14px; font-weight: bold;")
        site2_layout.addWidget(site2_title)
        site2_layout.addWidget(site2_url)
        site2_layout.addWidget(site2_score)
        
        header_layout.addWidget(site1_frame)
        header_layout.addWidget(vs_label)
        header_layout.addWidget(site2_frame)
        self.results_layout.addWidget(header_frame)
        
        # Победитель
        winner_text = "Победитель: Сайт 1" if data["winner"] == "site1" else \
                     "Победитель: Сайт 2" if data["winner"] == "site2" else "Ничья"
        winner_frame = QFrame()
        winner_frame.setObjectName("resultBlock")
        winner_frame.setStyleSheet("QFrame#resultBlock { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(16, 185, 129, 0.2), stop:1 rgba(34, 211, 238, 0.2)); }")
        winner_layout = QVBoxLayout(winner_frame)
        winner_title = QLabel(f"🏆 {winner_text}")
        winner_title.setObjectName("sectionTitle")
        winner_title.setStyleSheet("font-size: 18px; color: #10b981;")
        winner_reason = QLabel(data.get("winner_reason", ""))
        winner_reason.setWordWrap(True)
        winner_reason.setStyleSheet("color: #f1f5f9; font-size: 15px; line-height: 1.6;")
        winner_layout.addWidget(winner_title)
        winner_layout.addWidget(winner_reason)
        self.results_layout.addWidget(winner_frame)
        
        # Сравнительный анализ
        if data.get("comparison"):
            block = ResultBlock("📊 Сравнительный анализ", data["comparison"])
            self.results_layout.addWidget(block)
        
        # Рекомендации
        if data.get("recommendations"):
            block = ResultBlock("💡 Рекомендации на основе сравнения", data["recommendations"])
            self.results_layout.addWidget(block)
        
        # Анализ сайта 1
        if data.get("site1_analysis"):
            site1_analysis_title = QLabel("📋 Анализ сайта 1")
            site1_analysis_title.setObjectName("sectionTitle")
            site1_analysis_title.setStyleSheet("font-size: 16px; margin-top: 24px;")
            self.results_layout.addWidget(site1_analysis_title)
            self._add_analysis_blocks(data["site1_analysis"], "text")
        
        # Анализ сайта 2
        if data.get("site2_analysis"):
            site2_analysis_title = QLabel("📋 Анализ сайта 2")
            site2_analysis_title.setObjectName("sectionTitle")
            site2_analysis_title.setStyleSheet("font-size: 16px; margin-top: 24px;")
            self.results_layout.addWidget(site2_analysis_title)
            self._add_analysis_blocks(data["site2_analysis"], "text")
        
        self.results_layout.addStretch()
        self.results_scroll.show()
    
    def load_history(self):
        """Загрузка истории"""
        items = history_service.get_history()
        
        # Очищаем
        while self.history_layout.count():
            child = self.history_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        
        if items:
            for item in items:
                frame = QFrame()
                frame.setObjectName("historyItem")
                layout = QHBoxLayout(frame)
                
                # Иконка
                icons = {"text": "📝", "image": "🖼️", "parse": "🌐", "compare": "⚖️"}
                icon = QLabel(icons.get(item.request_type, "📄"))
                icon.setStyleSheet("font-size: 24px;")
                
                # Контент
                content = QWidget()
                content_layout = QVBoxLayout(content)
                content_layout.setContentsMargins(0, 0, 0, 0)
                
                type_labels = {"text": "Анализ текста", "image": "Анализ изображения", "parse": "Парсинг сайта", "compare": "Сравнение сайтов"}
                type_label = QLabel(type_labels.get(item.request_type, item.request_type))
                type_label.setStyleSheet("color: #22d3ee; font-size: 12px; font-weight: bold;")
                
                summary = QLabel(item.request_summary[:60] + "..." if len(item.request_summary) > 60 else item.request_summary)
                summary.setStyleSheet("color: #94a3b8;")
                
                content_layout.addWidget(type_label)
                content_layout.addWidget(summary)
                
                # Время
                time_str = item.timestamp.strftime("%d.%m %H:%M") if isinstance(item.timestamp, datetime) else str(item.timestamp)[:16]
                
                time_label = QLabel(time_str)
                time_label.setStyleSheet("color: #64748b; font-size: 12px;")
                
                layout.addWidget(icon)
                layout.addWidget(content, stretch=1)
                layout.addWidget(time_label)
                
                self.history_layout.addWidget(frame)
        else:
            empty_label = QLabel("📋 История пуста")
            empty_label.setStyleSheet("color: #64748b; font-size: 16px; padding: 40px;")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.history_layout.addWidget(empty_label)
        
        self.history_layout.addStretch()
    
    def clear_history(self):
        """Очистка истории"""
        reply = QMessageBox.question(
            self,
            "Подтверждение",
            "Вы уверены, что хотите очистить историю?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            history_service.clear_history()
            self.load_history()
    
    def on_error(self, error: str):
        """Обработка ошибки"""
        self.hide_loading()
        self.show_error(error)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

