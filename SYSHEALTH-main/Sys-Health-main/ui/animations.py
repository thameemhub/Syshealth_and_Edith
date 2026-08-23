"""
SysHealth+ v4.0 -- Animations Helper Module
Provides reusable QPropertyAnimation and QVariantAnimation functions.
"""

from PyQt6.QtCore import QPropertyAnimation, QVariantAnimation, QEasingCurve, QObject

class AnimationHelper:
    """Helper to keep references to animations so they don't get garbage collected."""
    _anims = []

    @classmethod
    def animate_property(cls, target: QObject, prop_name: bytes, start_val, end_val, duration=200, easing=QEasingCurve.Type.InOutSine):
        anim = QPropertyAnimation(target, prop_name)
        anim.setDuration(duration)
        anim.setStartValue(start_val)
        anim.setEndValue(end_val)
        anim.setEasingCurve(easing)
        anim.finished.connect(lambda: cls._anims.remove(anim) if anim in cls._anims else None)
        cls._anims.append(anim)
        anim.start()
        return anim

    @classmethod
    def create_variant_animation(cls, start_val, end_val, update_callback, duration=400, easing=QEasingCurve.Type.OutCubic):
        anim = QVariantAnimation()
        anim.setDuration(duration)
        anim.setStartValue(start_val)
        anim.setEndValue(end_val)
        anim.setEasingCurve(easing)
        anim.valueChanged.connect(update_callback)
        anim.finished.connect(lambda: cls._anims.remove(anim) if anim in cls._anims else None)
        cls._anims.append(anim)
        anim.start()
        return anim
