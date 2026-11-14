"""
Going from  Petri net and ProcessModel metadata to a MiniZinc model
"""

from .options import GenerationError, MznOptions
from .generator import MznModel, generate

__all__ = ["GenerationError", "MznOptions", "MznModel", "generate"]

