"""Unpublished WordCraft adapter candidate."""

from .native import NativeSession

__version__ = "0.1.0.dev0"


def __getattr__(name):
    if name == "WordCraftMcpServer":
        from .server import WordCraftMcpServer

        return WordCraftMcpServer
    raise AttributeError(name)


__all__ = ["NativeSession", "WordCraftMcpServer", "__version__"]
