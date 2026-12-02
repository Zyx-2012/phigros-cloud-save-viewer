"""Local integration patch: make the upstream package a quiet library.

Original project: wms26/Phi-CloudAction-python (GPL-3.0-or-later).
Phi Local modification: no root file handler, no global sys.excepthook,
no import-time logging. Applications own their logging configuration.
"""
import logging


def get_logger(name=None, level=logging.WARNING):
    instance = logging.getLogger(name)
    instance.setLevel(level)
    if not instance.handlers:
        instance.addHandler(logging.NullHandler())
    return instance


logger = get_logger("PCA")
