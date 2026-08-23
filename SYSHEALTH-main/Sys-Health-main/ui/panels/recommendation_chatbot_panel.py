from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QLabel, QScrollArea
from PyQt6.QtCore import Qt
import ui.styles as S
from ui.widgets.recommendation_card import RecommendationCard
from ui.widgets.chat_bubble import ChatBubble
from ui.chat_widget import ChatWidget

class RecommendationChatbotPanel(QWidget):
    """
    Feature 2: Recommendation Engine & Chatbot
    """
    def __init__(self, chatbot=None, recommendation_engine=None, parent=None):
        super().__init__(parent)
        self.chatbot = chatbot
        self.rec_engine = recommendation_engine
        self._setup_ui()
        self.refresh_recommendations()

    def _setup_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Left side: Recommendations
        rec_widget = QWidget()
        rec_lay = QVBoxLayout(rec_widget)
        rec_lay.setContentsMargins(0,0,0,0)
        
        rec_title = QLabel("AI Recommendations")
        rec_title.setStyleSheet(S.section_title_style())
        rec_lay.addWidget(rec_title)
        
        rec_scroll = QScrollArea()
        rec_scroll.setWidgetResizable(True)
        rec_scroll.setStyleSheet("background: transparent; border: none;")
        
        self.rec_container = QWidget()
        self.rec_vlay = QVBoxLayout(self.rec_container)
        self.rec_vlay.setSpacing(S.SPACE_MD)
        self.rec_vlay.addStretch()
        
        rec_scroll.setWidget(self.rec_container)
        rec_lay.addWidget(rec_scroll)
        
        splitter.addWidget(rec_widget)
        
        # Right side: Chatbot
        self.chat_widget = ChatWidget()
        if self.chatbot:
            self.chat_widget.command_submitted.connect(self._on_chat_submit)
            self.chat_widget.mode_toggled.connect(self._on_chat_mode)
            
        splitter.addWidget(self.chat_widget)
        
        splitter.setSizes([500, 400])
        lay.addWidget(splitter)

    def refresh_recommendations(self):
        if not self.rec_engine: return
        recs = self.rec_engine.get_recommendations()
        
        import hashlib
        import json
        # Simple hash to detect changes
        current_hash = hashlib.md5(json.dumps(recs, sort_keys=True).encode()).hexdigest()
        if hasattr(self, "_last_rec_hash") and self._last_rec_hash == current_hash:
            return # No changes, skip rebuild
        self._last_rec_hash = current_hash
        
        # Clear existing
        while self.rec_vlay.count() > 1: # keep stretch
            item = self.rec_vlay.takeAt(0)
            if item.widget(): item.widget().deleteLater()
            
        for r in recs:
            card = RecommendationCard(r["title"], r["explanation"], r["priority"])
            self.rec_vlay.insertWidget(self.rec_vlay.count()-1, card)

    def _on_chat_submit(self, text):
        if self.chatbot:
            resp = self.chatbot.chat(text)
            self.chat_widget.add_system_message(resp)
            
    def _on_chat_mode(self, online):
        if self.chatbot:
            self.chatbot.online = online
