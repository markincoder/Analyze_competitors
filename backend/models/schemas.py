"""
Pydantic схемы для API
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# === Запросы ===

class TextAnalysisRequest(BaseModel):
    """Запрос на анализ текста"""
    text: str = Field(..., min_length=10, description="Текст для анализа")


class ParseDemoRequest(BaseModel):
    """Запрос на парсинг URL"""
    url: str = Field(..., description="URL для парсинга")


class CompareSitesRequest(BaseModel):
    """Запрос на сравнение двух сайтов"""
    url1: str = Field(..., description="URL первого сайта")
    url2: str = Field(..., description="URL второго сайта")


# === Ответы ===

class CompetitorAnalysis(BaseModel):
    """Структурированный анализ конкурента"""
    strengths: List[str] = Field(default_factory=list, description="Сильные стороны")
    weaknesses: List[str] = Field(default_factory=list, description="Слабые стороны")
    unique_offers: List[str] = Field(default_factory=list, description="Уникальные предложения")
    recommendations: List[str] = Field(default_factory=list, description="Рекомендации")
    summary: str = Field("", description="Общее резюме")
    usability_score: int = Field(0, ge=0, le=10, description="Оценка удобства использования (0-10)")
    usability_analysis: str = Field("", description="Анализ удобства использования")
    usability_improvements: List[str] = Field(default_factory=list, description="Предложения по улучшению удобства")


class ImageAnalysis(BaseModel):
    """Анализ изображения"""
    description: str = Field("", description="Описание изображения")
    marketing_insights: List[str] = Field(default_factory=list, description="Маркетинговые инсайты")
    visual_style_score: int = Field(0, ge=0, le=10, description="Оценка визуального стиля (0-10)")
    visual_style_analysis: str = Field("", description="Анализ визуального стиля")
    recommendations: List[str] = Field(default_factory=list, description="Рекомендации")
    usability_score: int = Field(0, ge=0, le=10, description="Оценка удобства использования (0-10)")
    usability_analysis: str = Field("", description="Анализ удобства использования")
    usability_improvements: List[str] = Field(default_factory=list, description="Предложения по улучшению удобства")


class ParsedContent(BaseModel):
    """Результат парсинга страницы"""
    url: str
    title: Optional[str] = None
    h1: Optional[str] = None
    first_paragraph: Optional[str] = None
    analysis: Optional[CompetitorAnalysis] = None
    error: Optional[str] = None


class TextAnalysisResponse(BaseModel):
    """Ответ на анализ текста"""
    success: bool
    analysis: Optional[CompetitorAnalysis] = None
    error: Optional[str] = None


class ImageAnalysisResponse(BaseModel):
    """Ответ на анализ изображения"""
    success: bool
    analysis: Optional[ImageAnalysis] = None
    error: Optional[str] = None


class ParseDemoResponse(BaseModel):
    """Ответ на парсинг"""
    success: bool
    data: Optional[ParsedContent] = None
    error: Optional[str] = None


class SiteComparison(BaseModel):
    """Сравнительный анализ двух сайтов"""
    site1_url: str
    site1_analysis: Optional[CompetitorAnalysis] = None
    site2_url: str
    site2_analysis: Optional[CompetitorAnalysis] = None
    comparison: List[str] = Field(default_factory=list, description="Сравнительный анализ")
    winner: Optional[str] = Field(None, description="Какой сайт лучше (site1/site2/tie)")
    winner_reason: str = Field("", description="Причина выбора победителя")
    recommendations: List[str] = Field(default_factory=list, description="Рекомендации на основе сравнения")


class CompareSitesResponse(BaseModel):
    """Ответ на сравнение сайтов"""
    success: bool
    data: Optional[SiteComparison] = None
    error: Optional[str] = None


# === История ===

class HistoryItem(BaseModel):
    """Элемент истории"""
    id: str
    timestamp: datetime
    request_type: str  # "text", "image", "parse"
    request_summary: str
    response_summary: str


class HistoryResponse(BaseModel):
    """Ответ со списком истории"""
    items: List[HistoryItem]
    total: int

