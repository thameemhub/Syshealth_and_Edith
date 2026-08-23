import os

class ThemeLoader:
    @staticmethod
    def load_theme(app, tokens_dict, theme_file="master_stylesheet.qss"):
        theme_path = os.path.join(os.path.dirname(__file__), theme_file)
        if not os.path.exists(theme_path):
            print(f"Theme file not found: {theme_path}")
            return
            
        with open(theme_path, "r", encoding="utf-8") as f:
            qss = f.read()
            
        for key, value in tokens_dict.items():
            qss = qss.replace(f"{{{{{key}}}}}", value)
            
        app.setStyleSheet(qss)
