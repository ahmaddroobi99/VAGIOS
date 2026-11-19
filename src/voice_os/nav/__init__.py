"""The editor's extensions and the desktop's settings, as data: the leaf modules of the NAV packs.

voice_os.editorext (VS Code and its forks: extensions by their properties, their settings, a setting changed) and
voice_os.ossettings (the XFCE desktop's settings through xfconf-query and gsettings) are the packs; these modules
read manifests and settings files as untrusted data (manifests), match spoken names (spoken), edit a strict JSON
settings file in place (jsonsettings), keep the undo record (journal) and run the desktop's setting tools
(desktopconf). None imports controls, registry, runtime, parse or a pack: the packs import them while
voice_os.packs is loading (docs/aios/GENERAL_OS_DESIGN.md §6).
"""
