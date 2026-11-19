"""The Theater: about one hour of a developer agent at a fictional company's desk, generated from a design version.

Input is STUDIO's DesignSnapshot files (``aios.design/1``, docs/aios/GENERAL_OS_DESIGN.md §4), read through
:mod:`voice_os.theater.design`; nothing here imports STUDIO. Output is an ``aios.episode/1`` timeline
(:mod:`voice_os.theater.episode`) kept as a memory (:mod:`voice_os.theater.store`) and played by the static player in
``static/``, inside the console (:mod:`voice_os.theater.web`) or as one self-contained HTML file
(:mod:`voice_os.theater.export`). Generation is deterministic from a seed; no model, no network.
"""
